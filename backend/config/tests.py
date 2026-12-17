"""Regression tests for production security configuration and safe API errors."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.settings import api_settings
from rest_framework.test import APIRequestFactory, APITestCase
from rest_framework.throttling import SimpleRateThrottle

from accounts.models import User
from accounts.throttles import AuthLoginThrottle, SellerOnboardingThrottle
from config.exceptions import safe_exception_handler
from config.throttling import SharedCacheRateThrottle, ThrottleBackendUnavailable
from orders.throttles import PaymentSensitiveThrottle

BACKEND_DIR = Path(__file__).resolve().parent.parent
_ENV_SECRET = "Gn" + "aB3xY9qZ" * 8  # test-only value with sufficient entropy shape
_SECRET_MARKER = "password=hunter2 at /srv/app/secrets.py traceback"


_REDIS_PROBE_URL = "redis://127.0.0.1:6379/0"


def _settings_probe(code: str, **overrides) -> subprocess.CompletedProcess:
    """Import settings in a fresh non-test process without echoing env values."""
    env = os.environ.copy()
    for name in (
        "DJANGO_ENV",
        "ENVIRONMENT",
        "PYTEST_CURRENT_TEST",
        "REDIS_URL",
        "DRF_NUM_PROXIES",
        "RENDER_EXTERNAL_HOSTNAME",
        "DATABASE_URL",
        "SECURE_SSL_REDIRECT",
        "ALLOWED_HOSTS",
        "RAZORPAY_KEY_ID",
        "RAZORPAY_KEY_SECRET",
        "RAZORPAY_WEBHOOK_SECRET",
        "CLOUDINARY_CLOUD_NAME",
        "CLOUDINARY_API_KEY",
        "CLOUDINARY_API_SECRET",
        "X_FRAME_OPTIONS",
    ):
        env.pop(name, None)
    env["SECRET_KEY"] = _ENV_SECRET
    env["DEBUG"] = "False"
    env["REDIS_URL"] = _REDIS_PROBE_URL
    # Safe defaults: non-production unless a test opts in via DJANGO_ENV or
    # RENDER_EXTERNAL_HOSTNAME. Production-mode tests can rely on these values.
    env["DATABASE_URL"] = "postgresql://user:pass@db.example.com:5432/greennest"
    env["SECURE_SSL_REDIRECT"] = "True"
    env["ALLOWED_HOSTS"] = "localhost,127.0.0.1"
    # Prevent local backend/.env (loaded by settings via os.environ.setdefault)
    # from repopulating cleared values and making tests flaky.
    for name in (
        "DJANGO_ENV",
        "ENVIRONMENT",
        "RENDER_EXTERNAL_HOSTNAME",
        "RAZORPAY_KEY_ID",
        "RAZORPAY_KEY_SECRET",
        "RAZORPAY_WEBHOOK_SECRET",
        "CLOUDINARY_CLOUD_NAME",
        "CLOUDINARY_API_KEY",
        "CLOUDINARY_API_SECRET",
        "X_FRAME_OPTIONS",
    ):
        env[name] = ""
    for name, value in overrides.items():
        if value is None:
            # Use empty string (not pop) so backend/.env setdefault cannot
            # repopulate the value during settings import.
            env[name] = ""
        else:
            env[name] = value
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


class ProductionSettingsGuardTests(SimpleTestCase):
    def test_missing_secret_key_fails_in_production_configuration(self):
        result = _settings_probe(
            "import config.settings as s; print('KEY_PRESENT=' + str(bool(s.SECRET_KEY)))",
            SECRET_KEY="",
            DJANGO_ENV="production",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", output)
        self.assertNotIn("KEY_PRESENT=True", output)

    def test_normal_settings_ignore_test_command_in_argv(self):
        result = _settings_probe(
            (
                "import sys; sys.argv = ['manage.py', 'test']; "
                "import config.settings as s; "
                "print('KEY_PRESENT=' + str(bool(s.SECRET_KEY)))"
            ),
            SECRET_KEY="",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY environment variable is required", output)
        self.assertNotIn("KEY_PRESENT=True", output)

    def test_normal_settings_ignore_pytest_markers(self):
        result = _settings_probe(
            (
                "import sys, os; sys.argv = ['pytest', '--tb=short']; "
                "os.environ['PYTEST_CURRENT_TEST'] = 'tests::test_x'; "
                "import config.settings as s; "
                "print('KEY_PRESENT=' + str(bool(s.SECRET_KEY)))"
            ),
            SECRET_KEY="",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY environment variable is required", output)
        self.assertNotIn("KEY_PRESENT=True", output)

    def test_predictable_secret_key_is_rejected(self):
        result = _settings_probe(
            "import config.settings",
            SECRET_KEY="django-insecure-local-development-only-key",
            DJANGO_ENV="production",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", output)

    def test_short_secret_key_is_rejected(self):
        result = _settings_probe(
            "import config.settings",
            SECRET_KEY="short-but-not-a-placeholder",
            DJANGO_ENV="production",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY is not safe for deployment", output)

    def test_production_debug_true_is_rejected(self):
        result = _settings_probe(
            "import config.settings as s; print('DEBUG_VALUE=' + str(s.DEBUG))",
            DEBUG="true",
            DJANGO_ENV="production",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DEBUG must be False", output)
        self.assertNotIn("DEBUG_VALUE=True", output)

    def test_invalid_debug_value_is_rejected_without_echoing_it(self):
        result = _settings_probe(
            "import config.settings",
            DEBUG="perhaps",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DEBUG must be a boolean", output)
        self.assertNotIn("perhaps", output)

    def test_production_like_configuration_is_accepted_with_debug_false(self):
        result = _settings_probe(
            "import config.settings as s; print('DEBUG_VALUE=' + str(s.DEBUG))",
            DEBUG="false",
            DJANGO_ENV="production",
            SECURE_SSL_REDIRECT="True",
            ALLOWED_HOSTS="greennest-backend-new.onrender.com",
            RENDER_EXTERNAL_HOSTNAME="greennest-backend-new.onrender.com",
            DATABASE_URL="postgresql://user:pass@db.example.com:5432/greennest",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("DEBUG_VALUE=False", result.stdout)

    def test_missing_database_url_fails_in_production(self):
        result = _settings_probe(
            "import config.settings",
            DJANGO_ENV="production",
            DATABASE_URL=None,
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DATABASE_URL environment variable is required in production", output)
        self.assertNotIn("sqlite3", output.lower())

    def test_missing_secure_ssl_redirect_fails_in_production(self):
        result = _settings_probe(
            "import config.settings",
            DJANGO_ENV="production",
            SECURE_SSL_REDIRECT="False",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECURE_SSL_REDIRECT must be True in production", output)

    def test_wildcard_allowed_hosts_rejected_in_production(self):
        result = _settings_probe(
            "import config.settings",
            DJANGO_ENV="production",
            ALLOWED_HOSTS="*",
            RENDER_EXTERNAL_HOSTNAME=None,
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Wildcard ALLOWED_HOSTS", output)

    def test_production_requires_render_hostname_in_allowed_hosts(self):
        result = _settings_probe(
            "import config.settings as s; print(','.join(s.ALLOWED_HOSTS))",
            DJANGO_ENV="production",
            ALLOWED_HOSTS="example.com",
            RENDER_EXTERNAL_HOSTNAME="greennest-backend-new.onrender.com",
        )
        # Auto-append makes this safe; startup should succeed and include the host.
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("greennest-backend-new.onrender.com", result.stdout)

    def test_partial_razorpay_config_rejected_without_exposing_values(self):
        result = _settings_probe(
            "import config.settings",
            RAZORPAY_KEY_ID="rzp_live_partial",
            RAZORPAY_KEY_SECRET=None,
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Razorpay configuration is incomplete", output)
        self.assertNotIn("rzp_live_partial", output)

    def test_razorpay_webhook_secret_requires_api_credentials(self):
        result = _settings_probe(
            "import config.settings",
            RAZORPAY_WEBHOOK_SECRET="whsec_partial",
            RAZORPAY_KEY_ID=None,
            RAZORPAY_KEY_SECRET=None,
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RAZORPAY_WEBHOOK_SECRET is set but Razorpay API credentials are incomplete", output)
        self.assertNotIn("whsec_partial", output)

    def test_razorpay_enabled_in_production_requires_webhook_secret(self):
        result = _settings_probe(
            "import config.settings",
            DJANGO_ENV="production",
            RAZORPAY_KEY_ID="rzp_live_id",
            RAZORPAY_KEY_SECRET="rzp_live_secret",
            RAZORPAY_WEBHOOK_SECRET=None,
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RAZORPAY_WEBHOOK_SECRET is required in production when Razorpay is enabled", output)
        self.assertNotIn("rzp_live_id", output)
        self.assertNotIn("rzp_live_secret", output)

    def test_partial_cloudinary_config_rejected_without_exposing_values(self):
        result = _settings_probe(
            "import config.settings",
            CLOUDINARY_CLOUD_NAME="my-cloud",
            CLOUDINARY_API_KEY=None,
            CLOUDINARY_API_SECRET=None,
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cloudinary configuration is incomplete", output)
        self.assertNotIn("my-cloud", output)

    def test_complete_cloudinary_config_is_accepted(self):
        result = _settings_probe(
            "import config.settings as s; print('CLOUDINARY_OK=' + str(bool(s.CLOUDINARY_CLOUD_NAME)))",
            CLOUDINARY_CLOUD_NAME="cloud",
            CLOUDINARY_API_KEY="key",
            CLOUDINARY_API_SECRET="secret",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("CLOUDINARY_OK=True", result.stdout)

    def test_razorpay_can_be_disabled_when_both_api_credentials_unset(self):
        result = _settings_probe(
            "import config.settings as s; print('RZP=' + str(bool(s.RAZORPAY_KEY_ID)))",
            RAZORPAY_KEY_ID=None,
            RAZORPAY_KEY_SECRET=None,
            RAZORPAY_WEBHOOK_SECRET=None,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("RZP=False", result.stdout)

    def test_production_defaults_x_frame_options_to_deny(self):
        result = _settings_probe(
            "import config.settings as s; print('XFO=' + s.X_FRAME_OPTIONS)",
            DJANGO_ENV="production",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("XFO=DENY", result.stdout)

    def test_non_production_defaults_x_frame_options_to_sameorigin(self):
        result = _settings_probe(
            "import config.settings as s; print('XFO=' + s.X_FRAME_OPTIONS)",
            DJANGO_ENV=None,
            RENDER_EXTERNAL_HOSTNAME=None,
            DATABASE_URL=None,
            SECURE_SSL_REDIRECT="False",
            ALLOWED_HOSTS="localhost,127.0.0.1",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("XFO=SAMEORIGIN", result.stdout)

    def test_sqlite_fallback_still_allowed_for_local_development(self):
        result = _settings_probe(
            "import config.settings as s; print(s.DATABASES['default']['ENGINE'])",
            DJANGO_ENV=None,
            RENDER_EXTERNAL_HOSTNAME=None,
            DATABASE_URL=None,
            SECURE_SSL_REDIRECT="False",
            ALLOWED_HOSTS="localhost,127.0.0.1",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("django.db.backends.sqlite3", result.stdout)


class DedicatedTestSettingsTests(SimpleTestCase):
    def test_test_command_uses_dedicated_settings_module(self):
        self.assertEqual(
            os.environ.get("DJANGO_SETTINGS_MODULE"),
            "config.test_settings",
        )

    def test_test_settings_work_without_environment_secret_key(self):
        env = os.environ.copy()
        for name in ("SECRET_KEY", "DJANGO_ENV", "ENVIRONMENT", "PYTEST_CURRENT_TEST"):
            env.pop(name, None)
        env["DEBUG"] = "False"
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import config.test_settings as s; "
                    "print('KEY_PRESENT=' + str(bool(s.SECRET_KEY))); "
                    "print('DEBUG_VALUE=' + str(s.DEBUG))"
                ),
            ],
            cwd=str(BACKEND_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("KEY_PRESENT=True", output)
        self.assertIn("DEBUG_VALUE=False", output)

    def test_test_settings_only_override_test_specific_configuration(self):
        code = r'''
import config.{module} as s
for name in (
    'DEBUG','SECURE_SSL_REDIRECT','SECURE_HSTS_SECONDS',
    'SECURE_HSTS_INCLUDE_SUBDOMAINS','SECURE_HSTS_PRELOAD',
    'ALLOWED_HOSTS','X_FRAME_OPTIONS',
):
    print(name + '=' + repr(getattr(s, name)))
print('EXCEPTION_HANDLER=' + repr(s.REST_FRAMEWORK['EXCEPTION_HANDLER']))
print('KEY_PRESENT=' + str(bool(s.SECRET_KEY)))
'''
        normal = _settings_probe(code.format(module="settings"))
        test = _settings_probe(code.format(module="test_settings"))
        self.assertEqual(normal.returncode, 0, normal.stdout + normal.stderr)
        self.assertEqual(test.returncode, 0, test.stdout + test.stderr)

        def comparable(result):
            return [
                line
                for line in result.stdout.splitlines()
                if not line.startswith("KEY_PRESENT")
            ]

        self.assertEqual(comparable(normal), comparable(test))
        self.assertIn("KEY_PRESENT=True", normal.stdout)
        self.assertIn("KEY_PRESENT=True", test.stdout)

    def test_test_key_and_detection_heuristics_absent_from_normal_settings(self):
        source = (BACKEND_DIR / "config" / "settings.py").read_text(encoding="utf-8")
        for token in (
            "_TEST_ONLY_SECRET_KEY",
            "_running_automated_tests",
            "_IS_TEST_RUN",
            "PYTEST_CURRENT_TEST",
            "sys.argv",
        ):
            self.assertNotIn(token, source, f"{token} must not exist in normal settings")

        test_source = (BACKEND_DIR / "config" / "test_settings.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("TEST_ONLY_SECRET_KEY", test_source)


class _ProbeView:
    """Minimal view object used only to exercise exception-handler context."""


class SafeExceptionHandlerTests(SimpleTestCase):
    def setUp(self):
        self.context = {
            "request": APIRequestFactory().get("/api/probe"),
            "view": _ProbeView(),
        }

    def test_handler_is_configured_centrally(self):
        # DRF resolves import strings into the callable at settings load time.
        self.assertIs(api_settings.EXCEPTION_HANDLER, safe_exception_handler)

    def test_unexpected_exception_returns_generic_response(self):
        response = safe_exception_handler(RuntimeError(_SECRET_MARKER), self.context)
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.data, {"detail": "An internal server error occurred."})
        self.assertNotIn(_SECRET_MARKER, str(response.data))
        self.assertNotIn("hunter2", str(response.data))
        self.assertNotIn("secrets.py", str(response.data))

    def test_unexpected_exception_logs_metadata_only(self):
        with self.assertLogs("greennest.api.errors", level="ERROR") as captured:
            safe_exception_handler(RuntimeError(_SECRET_MARKER), self.context)
        output = "\n".join(captured.output)
        self.assertIn("RuntimeError", output)
        self.assertIn("_ProbeView", output)
        self.assertNotIn("hunter2", output)
        self.assertNotIn("secrets.py", output)
        self.assertNotIn(_SECRET_MARKER, output)

    def test_drf_client_errors_are_preserved(self):
        cases = (
            (ValidationError({"email": ["Enter a valid email address."]}), 400, "email"),
            (AuthenticationFailed("Invalid credentials."), 401, "detail"),
            (PermissionDenied("You cannot perform this action."), 403, "detail"),
            (NotFound(), 404, "detail"),
        )
        for exception, expected_status, expected_key in cases:
            with self.subTest(exception=exception.__class__.__name__):
                response = safe_exception_handler(exception, self.context)
                self.assertEqual(response.status_code, expected_status)
                self.assertIn(expected_key, response.data)


class SafeExceptionApiCompatibilityTests(APITestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_unexpected_view_exception_is_sanitized_end_to_end(self):
        marker = "DB password=s3cr3t at /srv/app/secrets.py traceback"
        with patch(
            "products.views.ProductListAPIView.get", side_effect=RuntimeError(marker)
        ):
            with self.assertLogs("greennest.api.errors", level="ERROR") as captured:
                response = self.client.get(reverse("product-list"))

        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.data, {"detail": "An internal server error occurred."})
        for needle in (marker, "s3cr3t", "secrets.py", "traceback"):
            self.assertNotIn(needle, str(response.data))
        log_output = "\n".join(captured.output)
        for needle in (marker, "s3cr3t", "secrets.py", "traceback"):
            self.assertNotIn(needle, log_output)

    def test_existing_validation_authentication_and_permission_responses(self):
        invalid_login = self.client.post(reverse("token_obtain_pair"), {}, format="json")
        self.assertEqual(invalid_login.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(invalid_login.data)

        anonymous = self.client.get(reverse("seller-dashboard"))
        self.assertIn(
            anonymous.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

        customer = User.objects.create_user(
            username="security_compat_customer",
            email="security-compat@greennest.test",
            password="CompatPassword123!",
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )
        self.client.force_authenticate(user=customer)
        forbidden = self.client.get(reverse("admin-seller-list"))
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)
        self.assertNotIn(_SECRET_MARKER, str(forbidden.data))


class RedisCacheConfigurationTests(SimpleTestCase):
    def test_local_settings_without_redis_url_use_local_cache(self):
        result = _settings_probe(
            "import config.settings as s; print('BACKEND=' + s.CACHES['default']['BACKEND'])",
            DJANGO_ENV="development",
            REDIS_URL="",
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("BACKEND=django.core.cache.backends.locmem.LocMemCache", output)

    def test_production_requires_redis_url(self):
        result = _settings_probe(
            "import config.settings",
            DJANGO_ENV="production",
            REDIS_URL="",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REDIS_URL environment variable is required", output)
        self.assertNotIn("LocMemCache", output)

    def test_production_rejects_malformed_redis_url(self):
        result = _settings_probe(
            "import config.settings",
            DJANGO_ENV="production",
            REDIS_URL="not-a-redis-url",
        )
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REDIS_URL must use", output)
        self.assertNotIn("not-a-redis-url", output)

    def test_production_uses_shared_redis_cache(self):
        result = _settings_probe(
            (
                "import config.settings as s; c=s.CACHES['default']; "
                "print('REDIS_BACKEND=' + str(c['BACKEND']=='django_redis.cache.RedisCache')); "
                "print('POOL=' + str('CONNECTION_POOL_KWARGS' in c['OPTIONS'])); "
                "print('PREFIX=' + str(c.get('KEY_PREFIX')=='greennest'))"
            ),
            DJANGO_ENV="production",
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("REDIS_BACKEND=True", output)
        self.assertIn("POOL=True", output)
        self.assertIn("PREFIX=True", output)

    def test_non_production_without_redis_url_uses_local_cache(self):
        result = _settings_probe(
            "import config.settings as s; print('BACKEND=' + s.CACHES['default']['BACKEND'])",
            REDIS_URL=None,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("LocMemCache", result.stdout)

    def test_test_settings_do_not_require_live_redis(self):
        self.assertEqual(
            settings.CACHES["default"]["BACKEND"],
            "django.core.cache.backends.locmem.LocMemCache",
        )

    def test_forwarded_proxy_count_is_configured(self):
        self.assertIsNotNone(settings.REST_FRAMEWORK.get("NUM_PROXIES"))


class SharedThrottleBehaviourTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.login_url = reverse("token_obtain_pair")
        self.seller_url = reverse("seller-register")
        self._rates_backup = dict(
            getattr(SimpleRateThrottle, "THROTTLE_RATES", {}) or {}
        )
        self.addCleanup(self._restore_rates)

    def _restore_rates(self):
        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = self._rates_backup

    def _apply_rates(self, **rates):
        base = dict(settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_RATES", {}))
        base.update(rates)
        override = override_settings(
            REST_FRAMEWORK={**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": base}
        )
        override.enable()
        self.addCleanup(override.disable)
        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES

    @staticmethod
    def _bad_login(username):
        return {"username": username, "password": "WrongPassword123!"}

    def test_existing_throttles_share_fail_closed_policy(self):
        for throttle in (AuthLoginThrottle, SellerOnboardingThrottle, PaymentSensitiveThrottle):
            self.assertTrue(issubclass(throttle, SharedCacheRateThrottle))

    def test_login_rate_limit_enforced_with_shared_cache_counter(self):
        ident = "10.20.30.40"
        with override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, "NUM_PROXIES": 0}):
            self._apply_rates(auth_login="2/min")
            for index in range(2):
                response = self.client.post(
                    self.login_url,
                    self._bad_login(f"nobody_{index}"),
                    format="json",
                    REMOTE_ADDR=ident,
                )
                self.assertNotEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

            key = AuthLoginThrottle().get_cache_key(
                APIRequestFactory().post("/", REMOTE_ADDR=ident), None
            )
            self.assertTrue(cache.get(key), "throttle counter must live in shared cache")

            blocked = self.client.post(
                self.login_url,
                self._bad_login("nobody_blocked"),
                format="json",
                REMOTE_ADDR=ident,
            )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_different_ip_counters_are_isolated(self):
        with override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, "NUM_PROXIES": 0}):
            self._apply_rates(auth_login="1/min")
            first = self.client.post(
                self.login_url, self._bad_login("ip_a_1"), format="json", REMOTE_ADDR="10.0.0.1"
            )
            second = self.client.post(
                self.login_url, self._bad_login("ip_a_2"), format="json", REMOTE_ADDR="10.0.0.1"
            )
            other = self.client.post(
                self.login_url, self._bad_login("ip_b_1"), format="json", REMOTE_ADDR="10.0.0.2"
            )
        self.assertNotEqual(first.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertNotEqual(other.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_arbitrary_forwarded_header_cannot_spoof_throttle_ident(self):
        with override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, "NUM_PROXIES": 0}):
            self._apply_rates(auth_login="1/min")
            first = self.client.post(
                self.login_url,
                self._bad_login("xff_1"),
                format="json",
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="9.9.9.9",
            )
            second = self.client.post(
                self.login_url,
                self._bad_login("xff_2"),
                format="json",
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="8.8.8.8",
            )
        self.assertNotEqual(first.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_seller_onboarding_has_its_own_rate_limit(self):
        self._apply_rates(seller_onboarding="1/min")
        payload = {
            "username": "throttled_seller",
            "seller_name": "Throttled Seller",
            "email": "throttled-seller@example.com",
            "phone_number": "+919876543210",
            "password": "StrongPassword123!",
            "business_name": "Throttled Nursery",
            "business_address": "1 Throttle Lane, Bengaluru",
        }
        first = self.client.post(
            self.seller_url, payload, format="json", REMOTE_ADDR="10.0.0.7"
        )
        second = self.client.post(
            self.seller_url, payload, format="json", REMOTE_ADDR="10.0.0.7"
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_payment_throttle_keys_are_isolated_per_user(self):
        request = APIRequestFactory().post("/", REMOTE_ADDR="10.0.0.9")
        user_a = User.objects.create_user(
            username="throttle_user_a", email="ta@example.com", password="StrongPass123!"
        )
        user_b = User.objects.create_user(
            username="throttle_user_b", email="tb@example.com", password="StrongPass123!"
        )
        request.user = user_a
        key_a = PaymentSensitiveThrottle().get_cache_key(request, None)
        request.user = user_b
        key_b = PaymentSensitiveThrottle().get_cache_key(request, None)
        self.assertNotEqual(key_a, key_b)
        self.assertIn("user:", key_a)
        self.assertIn("user:", key_b)

    def test_cache_failure_denies_request_and_logs_metadata_only(self):
        marker = "redis://user:password@cache.internal:6379/0 traceback"
        request = APIRequestFactory().post("/", REMOTE_ADDR="10.0.0.11")
        with patch("django.core.cache.cache.get", side_effect=RuntimeError(marker)):
            with self.assertLogs("greennest.throttling", level="ERROR") as captured:
                with self.assertRaises(ThrottleBackendUnavailable) as raised:
                    AuthLoginThrottle().allow_request(request, None)

        self.assertEqual(raised.exception.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn(marker, str(raised.exception.detail))
        self.assertNotIn("password", str(raised.exception.detail))
        log_output = "\n".join(captured.output)
        self.assertIn("RuntimeError", log_output)
        self.assertNotIn(marker, log_output)
        self.assertNotIn("password", log_output)

    def test_cache_failure_is_not_silently_allowed_through_api(self):
        marker = "redis://secret@cache.internal/0"
        with patch("django.core.cache.cache.get", side_effect=RuntimeError(marker)):
            response = self.client.post(
                self.login_url, self._bad_login("cache_down"), format="json"
            )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn(marker, str(response.data))

    def test_api_responses_include_strict_csp_header(self):
        response = self.client.post(self.login_url, self._bad_login("csp_user"), format="json")
        csp = response.headers.get("Content-Security-Policy", "")
        self.assertIn("default-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("base-uri 'none'", csp)
        self.assertNotIn("unsafe-eval", csp)
        self.assertNotIn("unsafe-inline", csp)
        # Policy must not expose secrets or internal URLs.
        self.assertNotIn("SECRET", csp.upper())
        self.assertNotIn("razorpay_test_secret", csp.lower())

    def test_non_api_routes_do_not_get_api_csp_forced(self):
        # Root/home is not an /api/ path; API-only CSP middleware should not force it.
        response = self.client.get("/")
        # May be 200/404 depending on template; either way no forced API deny policy.
        csp = response.headers.get("Content-Security-Policy", "")
        if csp:
            self.assertNotEqual(csp, "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
