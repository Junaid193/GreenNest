from datetime import timedelta
import re
import smtplib
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.db import connection
from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
import requests
from rest_framework import status
from rest_framework.settings import api_settings
from rest_framework.test import APITestCase

from addresses.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from products.models import Product
from .models import EmailVerificationOTP, User


# Settings probes deliberately bypass django.setup(), so normal settings and
# their unconditional SECRET_KEY validation apply. argv is no longer consulted
# by settings; these probes still pass an explicit strong value.
_PROBE_SECRET_KEY = 'test-only-probe-key-' + 'aB3xY9qZ' * 7


class ProductionSettingsSecurityTests(SimpleTestCase):
    def _run_settings_probe(self, *, env_overrides: dict[str, str | None], argv: list[str]):
        import os
        import subprocess
        import sys

        env = os.environ.copy()
        # Isolate from the developer's local .env / shell vars so the probe
        # reflects only the scenario being tested.
        for key in ('SECRET_KEY', 'DEBUG'):
            env.pop(key, None)
        for key, value in env_overrides.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value

        backend_dir = Path(settings.BASE_DIR)
        # Re-exec the settings source in a clean namespace with _load_dotenv
        # no-oped so the developer's local backend/.env does not influence the
        # production-safety assertions.
        code = r'''
import os, sys, pathlib, types
sys.argv = {argv!r}
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
backend_dir = pathlib.Path({backend_dir!r})
settings_path = backend_dir / 'config' / 'settings.py'
source = settings_path.read_text(encoding='utf-8')
# Neutralize dotenv loading so only explicit env vars are considered.
source = source.replace(
    "_load_dotenv(BASE_DIR / \".env\")",
    "def _load_dotenv(_p): return None  # no-op in probe\n_load_dotenv(BASE_DIR / \".env\")",
)
mod = types.ModuleType('_settings_probe')
mod.__file__ = str(settings_path)
mod.__package__ = 'config'
g = mod.__dict__
exec(compile(source, str(settings_path), 'exec'), g)
print('DEBUG=' + str(g['DEBUG']))
print('SECRET_KEY=' + str(g['SECRET_KEY']))
'''.format(argv=argv, backend_dir=str(backend_dir))
        return subprocess.run(
            [sys.executable, '-c', code],
            cwd=str(backend_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_missing_secret_key_fails_when_debug_false(self):
        proc = self._run_settings_probe(
            env_overrides={'DEBUG': 'False', 'SECRET_KEY': ''},
            argv=['manage.py', 'check'],
        )
        self.assertNotEqual(proc.returncode, 0)
        combined = (proc.stdout or '') + (proc.stderr or '')
        self.assertIn('SECRET_KEY environment variable is required', combined)

    def test_debug_defaults_to_false_when_unset(self):
        # Provide a strong SECRET_KEY so settings can load, but omit DEBUG.
        # DEBUG must default to False (safe production default).
        proc = self._run_settings_probe(
            env_overrides={'DEBUG': None, 'SECRET_KEY': _PROBE_SECRET_KEY},
            argv=['manage.py', 'check'],
        )
        self.assertEqual(proc.returncode, 0, msg=(proc.stdout or '') + (proc.stderr or ''))
        self.assertIn('DEBUG=False', proc.stdout)

    def test_local_dev_requires_explicit_secret_key_when_debug_true(self):
        # Predictable fallback keys are no longer available outside automated
        # tests. Local development supplies its key explicitly through .env;
        # a missing key fails with a clear configuration error even in DEBUG.
        proc = self._run_settings_probe(
            env_overrides={'DEBUG': 'True', 'SECRET_KEY': None},
            argv=['manage.py', 'check'],
        )
        self.assertNotEqual(proc.returncode, 0)
        combined = (proc.stdout or '') + (proc.stderr or '')
        self.assertIn('SECRET_KEY environment variable is required', combined)
        self.assertNotIn('django-insecure-local-development-only-key', combined)

    def test_explicit_secret_key_preserved_in_production_mode(self):
        proc = self._run_settings_probe(
            env_overrides={'DEBUG': 'False', 'SECRET_KEY': _PROBE_SECRET_KEY},
            argv=['manage.py', 'check'],
        )
        self.assertEqual(proc.returncode, 0, msg=(proc.stdout or '') + (proc.stderr or ''))
        self.assertIn('DEBUG=False', proc.stdout)
        self.assertIn('SECRET_KEY=' + _PROBE_SECRET_KEY, proc.stdout)


def extract_otp_from_email(email_message) -> str:
    match = re.search(r'\b(\d{6})\b', email_message.body)
    assert match is not None, f'No 6-digit OTP found in email body: {email_message.body}'
    return match.group(1)


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class EmailVerificationAuthTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.register_url = reverse('register')
        self.verify_url = reverse('verify-email')
        self.resend_url = reverse('resend-otp')
        self.login_url = reverse('token_obtain_pair')
        self.profile_url = reverse('profile')

        self.valid_payload = {
            'username': 'botanic_user',
            'email': 'Botanic.User@example.com',
            'password': 'StrongPassword123!',
            'phone_number': '+919876543210',
        }

    def tearDown(self):
        cache.clear()

    def test_register_validates_email_format_and_duplicates(self):
        # Invalid email format
        bad_res = self.client.post(
            self.register_url,
            {**self.valid_payload, 'email': 'not-an-email'},
            format='json',
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', bad_res.data)

        # Valid registration
        ok_res = self.client.post(self.register_url, self.valid_payload, format='json')
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)

        # Duplicate email (case-insensitive)
        dup_res = self.client.post(
            self.register_url,
            {
                **self.valid_payload,
                'username': 'another_user',
                'email': 'botanic.user@EXAMPLE.com',
            },
            format='json',
        )
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', dup_res.data)

    def test_registration_creates_inactive_user_and_sends_otp_email(self):
        res = self.client.post(self.register_url, self.valid_payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data['requires_verification'])
        self.assertEqual(res.data['email'], 'botanic.user@example.com')

        user = User.objects.get(username='botanic_user')
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_email_verified)

        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertEqual(sent_email.to, ['botanic.user@example.com'])
        otp = extract_otp_from_email(sent_email)
        self.assertEqual(len(otp), 6)

    def test_unverified_user_cannot_login(self):
        self.client.post(self.register_url, self.valid_payload, format='json')

        login_res = self.client.post(
            self.login_url,
            {
                'username': self.valid_payload['username'],
                'password': self.valid_payload['password'],
            },
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(login_res.data.get('code'), 'email_not_verified')

    def test_incorrect_otp_and_attempt_limit(self):
        self.client.post(self.register_url, self.valid_payload, format='json')
        actual_otp = extract_otp_from_email(mail.outbox[0])
        wrong_otp = '000000' if actual_otp != '000000' else '999999'

        max_attempts = getattr(settings, 'OTP_MAX_ATTEMPTS', 5)
        for idx in range(max_attempts - 1):
            res = self.client.post(
                self.verify_url,
                {'email': 'botanic.user@example.com', 'otp': wrong_otp},
                format='json',
            )
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(res.data['remaining_attempts'], max_attempts - (idx + 1))

        # Final allowed wrong attempt triggers lockout
        lock_res = self.client.post(
            self.verify_url,
            {'email': 'botanic.user@example.com', 'otp': wrong_otp},
            format='json',
        )
        self.assertEqual(lock_res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Even the real OTP is rejected once locked
        after_lock = self.client.post(
            self.verify_url,
            {'email': 'botanic.user@example.com', 'otp': actual_otp},
            format='json',
        )
        self.assertEqual(after_lock.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_expired_otp_rejected(self):
        self.client.post(self.register_url, self.valid_payload, format='json')
        otp = extract_otp_from_email(mail.outbox[0])

        record = EmailVerificationOTP.objects.get(user__username='botanic_user')
        record.expires_at = timezone.now() - timedelta(seconds=1)
        record.save(update_fields=['expires_at'])

        res = self.client.post(
            self.verify_url,
            {'email': 'botanic.user@example.com', 'otp': otp},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data.get('code'), 'otp_expired')

    def test_resend_otp_cooldown_limit_and_fresh_code(self):
        self.client.post(self.register_url, self.valid_payload, format='json')
        first_otp = extract_otp_from_email(mail.outbox[0])

        # Immediate resend blocked by 60s cooldown
        too_soon = self.client.post(
            self.resend_url,
            {'email': 'botanic.user@example.com'},
            format='json',
        )
        self.assertEqual(too_soon.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('retry_after', too_soon.data)

        # Simulate cooldown elapsed
        record = EmailVerificationOTP.objects.get(user__username='botanic_user')
        record.last_sent_at = timezone.now() - timedelta(seconds=61)
        record.save(update_fields=['last_sent_at'])

        resend_res = self.client.post(
            self.resend_url,
            {'email': 'botanic.user@example.com'},
            format='json',
        )
        self.assertEqual(resend_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)
        second_otp = extract_otp_from_email(mail.outbox[1])

        # Old OTP (if different) should no longer work; new OTP verifies cleanly
        if first_otp != second_otp:
            stale_res = self.client.post(
                self.verify_url,
                {'email': 'botanic.user@example.com', 'otp': first_otp},
                format='json',
            )
            self.assertEqual(stale_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Also check max resends per window
        record.refresh_from_db()
        record.resend_count = getattr(settings, 'OTP_MAX_RESENDS_PER_WINDOW', 5)
        record.last_sent_at = timezone.now() - timedelta(seconds=61)
        record.save(update_fields=['resend_count', 'last_sent_at'])

        max_res = self.client.post(
            self.resend_url,
            {'email': 'botanic.user@example.com'},
            format='json',
        )
        self.assertEqual(max_res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_successful_verification_activates_user_and_allows_jwt_login(self):
        self.client.post(self.register_url, self.valid_payload, format='json')
        otp = extract_otp_from_email(mail.outbox[0])

        verify_res = self.client.post(
            self.verify_url,
            {'email': 'botanic.user@example.com', 'otp': otp},
            format='json',
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)
        self.assertTrue(verify_res.data['is_email_verified'])

        user = User.objects.get(username='botanic_user')
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)
        self.assertFalse(EmailVerificationOTP.objects.filter(user=user).exists())

        login_res = self.client.post(
            self.login_url,
            {
                'username': self.valid_payload['username'],
                'password': self.valid_payload['password'],
            },
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn('access', login_res.data)
        # Refresh token is delivered as an HttpOnly cookie, not in the JSON body.
        self.assertNotIn('refresh', login_res.data)
        self.assertIn(settings.AUTH_REFRESH_COOKIE_NAME, login_res.cookies)
        refresh_cookie = login_res.cookies[settings.AUTH_REFRESH_COOKIE_NAME]
        self.assertTrue(refresh_cookie['httponly'])

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_res.data['access']}")
        profile_res = self.client.get(self.profile_url)
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.assertTrue(profile_res.data['is_email_verified'])

    def test_otp_payload_and_service_error_paths_are_covered(self):
        for payload, expected_field in (
            ({'otp': '123456'}, 'email'),
            ({'email': 'botanic.user@example.com'}, 'otp'),
            ({'email': 'not-an-email', 'otp': '123456'}, 'email'),
            ({'email': 'botanic.user@example.com', 'otp': '12345'}, 'otp'),
            ({'email': 'botanic.user@example.com', 'otp': 'abcdef'}, 'otp'),
        ):
            with self.subTest(expected_field=expected_field):
                res = self.client.post(self.verify_url, payload, format='json')
                self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(expected_field, res.data)

        for payload in ({}, {'email': 'not-an-email'}):
            with self.subTest(payload=payload):
                res = self.client.post(self.resend_url, payload, format='json')
                self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn('email', res.data)

        unknown_verify = self.client.post(
            self.verify_url,
            {'email': 'unknown@greennest.test', 'otp': '123456'},
            format='json',
        )
        self.assertEqual(unknown_verify.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn('detail', unknown_verify.data)

        unknown_resend = self.client.post(
            self.resend_url,
            {'email': 'unknown@greennest.test'},
            format='json',
        )
        self.assertEqual(unknown_resend.status_code, status.HTTP_404_NOT_FOUND)

        verified_user = User.objects.create_user(
            username='already_verified',
            email='already-verified@greennest.test',
            password='StrongPassword123!',
            phone_number='+919876543210',
            is_active=True,
            is_email_verified=True,
        )
        already_verified_verify = self.client.post(
            self.verify_url,
            {'email': verified_user.email, 'otp': '123456'},
            format='json',
        )
        self.assertEqual(already_verified_verify.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('already verified', already_verified_verify.data['detail'])

        already_verified_resend = self.client.post(
            self.resend_url,
            {'email': verified_user.email},
            format='json',
        )
        self.assertEqual(already_verified_resend.status_code, status.HTTP_400_BAD_REQUEST)

        no_code_user = User.objects.create_user(
            username='no_otp_record',
            email='no-otp-record@greennest.test',
            password='StrongPassword123!',
            phone_number='+919876543211',
            is_active=True,
            is_email_verified=False,
        )
        no_code_verify = self.client.post(
            self.verify_url,
            {'email': no_code_user.email, 'otp': '123456'},
            format='json',
        )
        self.assertEqual(no_code_verify.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('No active verification code', no_code_verify.data['detail'])

        with patch('accounts.services.send_verification_email') as send_email_mock:
            recovery_res = self.client.post(
                self.resend_url,
                {'email': no_code_user.email},
                format='json',
            )
        self.assertEqual(recovery_res.status_code, status.HTTP_200_OK)
        self.assertIn('expires_in_seconds', recovery_res.data)
        self.assertIn('resend_cooldown_seconds', recovery_res.data)
        self.assertTrue(EmailVerificationOTP.objects.filter(user=no_code_user).exists())
        send_email_mock.assert_called_once()

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
        EMAIL_HOST_USER='',
        EMAIL_HOST_PASSWORD='',
    )
    def test_register_fails_cleanly_when_smtp_credentials_missing(self):
        res = self.client.post(self.register_url, self.valid_payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('detail', res.data)
        self.assertFalse(User.objects.filter(username='botanic_user').exists())

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',
        EMAIL_HOST_USER='sender@gmail.com',
        EMAIL_HOST_PASSWORD='bad-password',
    )
    @patch('accounts.services.send_mail', side_effect=smtplib.SMTPAuthenticationError(535, b'Auth failed'))
    def test_register_rolls_back_on_smtp_auth_error(self, _mock_send):
        res = self.client.post(self.register_url, self.valid_payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('authentication failed', res.data['detail'].lower())
        self.assertFalse(User.objects.filter(username='botanic_user').exists())


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class MobileNumberAndAdminAccessControlTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.register_url = reverse('register')
        self.seller_register_url = reverse('seller-register')
        self.login_url = reverse('token_obtain_pair')
        self.profile_url = reverse('profile')
        self.admin_overview_url = reverse('admin-overview')

        self.customer_a = User.objects.create_user(
            username='cust_a',
            email='custa@greennest.test',
            password='StrongPassword123!',
            phone_number='+919876543210',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )
        self.customer_b = User.objects.create_user(
            username='cust_b',
            email='custb@greennest.test',
            password='StrongPassword123!',
            phone_number='',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )
        self.staff_user = User.objects.create_user(
            username='staff_only',
            email='staff@greennest.test',
            password='StaffPassword123!',
            phone_number='+919811111111',
            role=User.Role.CUSTOMER,
            is_staff=True,
            is_superuser=False,
            is_active=True,
            is_email_verified=True,
        )
        self.superuser = User.objects.create_superuser(
            username='super_admin',
            email='super@greennest.test',
            password='SuperPassword123!',
        )
        self.storefront_admin = User.objects.create_user(
            username='store_admin',
            email='storeadmin@greennest.test',
            password='StoreAdminPassword123!',
            phone_number='+919822222222',
            role=User.Role.ADMIN,
            is_staff=False,
            is_superuser=False,
            is_active=True,
            is_email_verified=True,
        )

    def _auth_as(self, username: str, password: str):
        res = self.client.post(
            self.login_url,
            {'username': username, 'password': password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def test_registration_requires_valid_mobile_and_cannot_escalate_privileges(self):
        # Missing mobile number
        missing_res = self.client.post(
            self.register_url,
            {
                'username': 'no_phone_user',
                'email': 'nophone@greennest.test',
                'password': 'StrongPassword123!',
            },
            format='json',
        )
        self.assertEqual(missing_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', missing_res.data)

        # Invalid mobile number
        invalid_res = self.client.post(
            self.register_url,
            {
                'username': 'bad_phone_user',
                'email': 'badphone@greennest.test',
                'password': 'StrongPassword123!',
                'phone_number': '12345',
            },
            format='json',
        )
        self.assertEqual(invalid_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', invalid_res.data)

        # Privilege escalation payload on public customer registration is ignored
        esc_res = self.client.post(
            self.register_url,
            {
                'username': 'normal_cust',
                'email': 'normalcust@greennest.test',
                'password': 'StrongPassword123!',
                'phone_number': '+91 (987) 654-3219',
                'role': 'ADMIN',
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )
        self.assertEqual(esc_res.status_code, status.HTTP_201_CREATED)
        created = User.objects.get(username='normal_cust')
        self.assertEqual(created.phone_number, '+919876543219')
        self.assertEqual(created.role, User.Role.CUSTOMER)
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)

        # Privilege escalation payload on public seller registration is ignored
        seller_esc = self.client.post(
            self.seller_register_url,
            {
                'username': 'normal_seller',
                'seller_name': 'Seller Name',
                'email': 'normalseller@greennest.test',
                'phone_number': '9876543218',
                'password': 'StrongPassword123!',
                'business_name': 'Green Nursery',
                'business_address': '123 Garden St',
                'role': 'ADMIN',
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )
        self.assertEqual(seller_esc.status_code, status.HTTP_201_CREATED)
        created_seller = User.objects.get(username='normal_seller')
        self.assertEqual(created_seller.role, User.Role.SELLER)
        self.assertFalse(created_seller.is_staff)
        self.assertFalse(created_seller.is_superuser)

    def test_profile_requires_mobile_and_hides_django_admin_flags(self):
        # Legacy user without mobile number sees requires_phone_number=True and must supply mobile on save
        self._auth_as('cust_b', 'StrongPassword123!')
        get_res = self.client.get(self.profile_url)
        self.assertEqual(get_res.status_code, status.HTTP_200_OK)
        self.assertTrue(get_res.data['requires_phone_number'])
        self.assertNotIn('is_staff', get_res.data)
        # is_superuser is exposed read-only so frontend can route superadmins safely;
        # Django admin access is still controlled by Django's own is_staff flag.
        self.assertIn('is_superuser', get_res.data)
        self.assertFalse(get_res.data['is_superuser'])
        self.assertFalse(get_res.data['is_admin'])

        # Updating email without phone number is rejected
        bad_patch = self.client.patch(
            self.profile_url,
            {'email': 'custb_new@greennest.test'},
            format='json',
        )
        self.assertEqual(bad_patch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', bad_patch.data)

        # Updating with valid mobile number succeeds and ignores role/is_staff/is_superuser
        ok_patch = self.client.patch(
            self.profile_url,
            {
                'phone_number': '9876543211',
                'role': 'ADMIN',
                'is_staff': True,
                'is_superuser': True,
            },
            format='json',
        )
        self.assertEqual(ok_patch.status_code, status.HTTP_200_OK)
        self.assertFalse(ok_patch.data['requires_phone_number'])
        self.customer_b.refresh_from_db()
        self.assertEqual(self.customer_b.phone_number, '9876543211')
        self.assertEqual(self.customer_b.role, User.Role.CUSTOMER)
        self.assertFalse(self.customer_b.is_staff)
        self.assertFalse(self.customer_b.is_superuser)

    def test_django_admin_access_and_storefront_separation(self):
        web_client = Client()

        # Anonymous user is redirected to Django Admin login
        anon_res = web_client.get('/admin/')
        self.assertEqual(anon_res.status_code, 302)
        self.assertIn('/admin/login/', anon_res.url)

        # Normal customer (is_staff=False) cannot access Django Admin
        self.assertTrue(web_client.login(username='cust_a', password='StrongPassword123!'))
        cust_admin_res = web_client.get('/admin/')
        self.assertEqual(cust_admin_res.status_code, 302)
        self.assertIn('/admin/login/', cust_admin_res.url)

        # Posting customer credentials to /admin/login/ is rejected
        login_post = web_client.post(
            '/admin/login/',
            {'username': 'cust_a', 'password': 'StrongPassword123!', 'next': '/admin/'},
        )
        self.assertEqual(login_post.status_code, 200)

        # Storefront-only ADMIN (is_staff=False) cannot access Django Admin
        web_client.logout()
        self.assertTrue(web_client.login(username='store_admin', password='StoreAdminPassword123!'))
        store_admin_res = web_client.get('/admin/')
        self.assertEqual(store_admin_res.status_code, 302)
        self.assertIn('/admin/login/', store_admin_res.url)

        # Staff user (is_staff=True, is_superuser=False) can access /admin/, gets 403 on models without permission
        web_client.logout()
        self.assertTrue(web_client.login(username='staff_only', password='StaffPassword123!'))
        staff_index = web_client.get('/admin/')
        self.assertEqual(staff_index.status_code, 200)
        staff_users_page = web_client.get('/admin/accounts/user/')
        self.assertEqual(staff_users_page.status_code, 403)

        # Superuser has full Django Admin access
        web_client.logout()
        self.assertTrue(web_client.login(username='super_admin', password='SuperPassword123!'))
        self.assertEqual(web_client.get('/admin/').status_code, 200)
        self.assertEqual(web_client.get('/admin/accounts/user/').status_code, 200)
        self.assertEqual(web_client.get('/admin/orders/order/').status_code, 200)

        # Django superuser is treated as storefront superadmin for dashboard/API access
        # (fixes superadmin misrouting when role is stale), but this does NOT grant Django /admin/
        # access unless is_staff is true (Django controls /admin/).
        self._auth_as('super_admin', 'SuperPassword123!')
        profile_res = self.client.get(self.profile_url)
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.assertTrue(profile_res.data['is_admin'])
        self.assertTrue(profile_res.data['is_superuser'])
        self.assertNotIn('is_staff', profile_res.data)
        self.assertEqual(self.client.get(self.admin_overview_url).status_code, status.HTTP_200_OK)

        # Storefront admin (role=ADMIN) cannot deactivate Django superuser via storefront API
        self._auth_as('store_admin', 'StoreAdminPassword123!')
        self.assertEqual(self.client.get(self.admin_overview_url).status_code, status.HTTP_200_OK)
        protect_res = self.client.patch(
            reverse('admin-user-status', args=[self.superuser.id]),
            {'is_active': False},
            format='json',
        )
        self.assertEqual(protect_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_dashboard_isolation(self):
        category = Category.objects.create(name='Ferns', slug='ferns', is_active=True)
        product = Product.objects.create(
            name='Boston Fern',
            slug='boston-fern-iso',
            description='Indoor fern',
            category=category,
            price='399.00',
            sku='SKU-ISO-1',
            stock_quantity=10,
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )

        addr_a = Address.objects.create(
            user=self.customer_a,
            full_name='Customer A',
            phone_number='+919876543210',
            house_number='10A',
            road_name='Green Road',
            city='Pune',
            state='Maharashtra',
            pincode='411001',
            is_default=True,
        )
        cart_a = Cart.objects.create(user=self.customer_a)
        cart_item_a = CartItem.objects.create(cart=cart_a, product=product, quantity=1)

        # Customer A can access own dashboard resources
        self._auth_as('cust_a', 'StrongPassword123!')
        self.assertEqual(self.client.get(reverse('address-list-create')).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(reverse('cart-detail')).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(reverse('order-list')).status_code, status.HTTP_200_OK)

        # Customer B cannot access or mutate Customer A's address or cart item
        self._auth_as('cust_b', 'StrongPassword123!')
        self.assertEqual(
            self.client.get(reverse('address-detail', args=[addr_a.id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(reverse('address-detail', args=[addr_a.id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(reverse('cart-update', args=[cart_item_a.id]), {'quantity': 2}, format='json').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(reverse('cart-remove', args=[cart_item_a.id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )


@override_settings(
    ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'],
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class AuthThrottlingTests(APITestCase):
    """DRF throttling returns 429 for abusive auth bursts but allows normal use."""

    def setUp(self):
        cache.clear()
        self.register_url = reverse('register')
        self.verify_url = reverse('verify-email')
        self.resend_url = reverse('resend-otp')
        self.login_url = reverse('token_obtain_pair')

    def tearDown(self):
        cache.clear()
        api_settings.reload()

    def _throttle_settings(self, **overrides):
        rates = {
            **settings.REST_FRAMEWORK.get('DEFAULT_THROTTLE_RATES', {}),
            **overrides,
        }
        return override_settings(
            REST_FRAMEWORK={**settings.REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': rates}
        )

    def _apply_throttle_rates(self):
        # DRF caches THROTTLE_RATES on the class at import time; reload() updates
        # api_settings but not the class attribute, so we sync it for tests.
        from rest_framework.throttling import SimpleRateThrottle

        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES
        self.addCleanup(self._restore_throttle_rates)

    def _restore_throttle_rates(self):
        from rest_framework.throttling import SimpleRateThrottle

        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES

    def test_login_throttled_after_limit(self):
        with self._throttle_settings(auth_login='2/min'):
            self._apply_throttle_rates()
            for i in range(2):
                res = self.client.post(
                    self.login_url,
                    {'username': f'nobody{i}', 'password': 'WrongPass123!'},
                    format='json',
                )
                self.assertNotEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

            blocked = self.client.post(
                self.login_url,
                {'username': 'nobody2', 'password': 'WrongPass123!'},
                format='json',
            )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_register_throttled_after_limit(self):
        with self._throttle_settings(auth_register='2/min'):
            self._apply_throttle_rates()
            for i in range(2):
                res = self.client.post(
                    self.register_url,
                    {
                        'username': f'throttle_reg_{i}',
                        'email': f'throttle_reg_{i}@example.com',
                        'password': 'StrongPassword123!',
                        'phone_number': '+919876543210',
                    },
                    format='json',
                )
                self.assertNotEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

            blocked = self.client.post(
                self.register_url,
                {
                    'username': 'throttle_reg_blocked',
                    'email': 'throttle_reg_blocked@example.com',
                    'password': 'StrongPassword123!',
                    'phone_number': '+919876543210',
                },
                format='json',
            )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_otp_verify_throttled_after_limit(self):
        # Pre-create a verified user so the endpoint returns a normal 400 (not 429) per call.
        User.objects.create_user(
            username='otp_throttle_user',
            email='otp_throttle@example.com',
            password='StrongPassword123!',
            phone_number='+919876543210',
            is_active=True,
            is_email_verified=True,
        )
        with self._throttle_settings(auth_otp_verify='2/min'):
            self._apply_throttle_rates()
            for _ in range(2):
                res = self.client.post(
                    self.verify_url,
                    {'email': 'otp_throttle@example.com', 'otp': '123456'},
                    format='json',
                )
                self.assertNotEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

            blocked = self.client.post(
                self.verify_url,
                {'email': 'otp_throttle@example.com', 'otp': '123456'},
                format='json',
            )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_otp_resend_throttled_after_limit(self):
        with self._throttle_settings(auth_otp_resend='2/min'):
            self._apply_throttle_rates()
            for _ in range(2):
                res = self.client.post(
                    self.resend_url,
                    {'email': 'nobody@example.com'},
                    format='json',
                )
                # 404 (unknown email) is the normal app response, not a throttle.
                self.assertNotEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

            blocked = self.client.post(
                self.resend_url,
                {'email': 'nobody@example.com'},
                format='json',
            )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_legitimate_login_still_works_with_throttling_enabled(self):
        User.objects.create_user(
            username='legit_user',
            email='legit@example.com',
            password='StrongPassword123!',
            phone_number='+919876543210',
            is_active=True,
            is_email_verified=True,
        )
        with self._throttle_settings(auth_login='10/min'):
            self._apply_throttle_rates()
            res = self.client.post(
                self.login_url,
                {'username': 'legit_user', 'password': 'StrongPassword123!'},
                format='json',
            )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)


@override_settings(
    ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'],
    EMAIL_BACKEND='config.email_backends.BrevoEmailBackend',
    BREVO_API_KEY='xkeysib-test-secret-never-logged',
    BREVO_API_URL='https://api.brevo.com/v3/smtp/email',
    BREVO_TIMEOUT=15,
    DEFAULT_FROM_EMAIL='jun786junaid@gmail.com',
    DEFAULT_FROM_NAME='GreenNest',
)
class BrevoEmailIntegrationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.register_url = reverse('register')
        self.verify_url = reverse('verify-email')
        self.resend_url = reverse('resend-otp')
        self.valid_payload = {
            'username': 'brevo_user',
            'email': 'brevo.customer@example.com',
            'password': 'StrongPassword123!',
            'phone_number': '+919876543210',
        }

    def test_registration_and_verification_via_brevo_https_api(self):
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_response.json.return_value = {'messageId': '<msg-123@brevo.test>'}

        with patch('config.email_backends.requests.post', return_value=mock_response) as mock_post:
            reg_res = self.client.post(self.register_url, self.valid_payload, format='json')

        self.assertEqual(reg_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(reg_res.data['requires_verification'])
        mock_post.assert_called_once()

        call_kwargs = mock_post.call_args.kwargs
        self.assertEqual(mock_post.call_args.args[0], 'https://api.brevo.com/v3/smtp/email')
        self.assertEqual(call_kwargs['timeout'], 15)
        self.assertEqual(call_kwargs['headers']['api-key'], 'xkeysib-test-secret-never-logged')

        payload = call_kwargs['json']
        self.assertEqual(payload['sender'], {'email': 'jun786junaid@gmail.com', 'name': 'GreenNest'})
        self.assertEqual(payload['to'], [{'email': 'brevo.customer@example.com'}])
        self.assertEqual(payload['subject'], 'Verify your GreenNest account')
        otp_match = re.search(r'\b(\d{6})\b', payload['textContent'])
        self.assertIsNotNone(otp_match)

        verify_res = self.client.post(
            self.verify_url,
            {'email': 'brevo.customer@example.com', 'otp': otp_match.group(1)},
            format='json',
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)
        user = User.objects.get(username='brevo_user')
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)

    @override_settings(DEFAULT_FROM_EMAIL='GreenNest Nursery <jun786junaid@gmail.com>', DEFAULT_FROM_NAME='')
    def test_brevo_parses_display_name_from_default_from_email(self):
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_response.json.return_value = {'messageId': '<msg-456@brevo.test>'}

        with patch('config.email_backends.requests.post', return_value=mock_response) as mock_post:
            reg_res = self.client.post(self.register_url, self.valid_payload, format='json')

        self.assertEqual(reg_res.status_code, status.HTTP_201_CREATED)
        sender = mock_post.call_args.kwargs['json']['sender']
        self.assertEqual(sender, {'email': 'jun786junaid@gmail.com', 'name': 'GreenNest Nursery'})

    @override_settings(BREVO_API_KEY='')
    def test_registration_rolls_back_when_brevo_api_key_missing(self):
        res = self.client.post(self.register_url, self.valid_payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('not configured', res.data['detail'].lower())
        self.assertFalse(User.objects.filter(username='brevo_user').exists())

    def test_registration_rolls_back_on_brevo_timeout_and_never_logs_api_key(self):
        with self.assertLogs('config.email_backends', level='ERROR') as captured:
            with patch(
                'config.email_backends.requests.post',
                side_effect=requests.exceptions.Timeout('timed out'),
            ):
                res = self.client.post(self.register_url, self.valid_payload, format='json')

        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(User.objects.filter(username='brevo_user').exists())
        joined_logs = '\n'.join(captured.output)
        self.assertNotIn('xkeysib-test-secret-never-logged', joined_logs)

    def test_registration_rolls_back_on_brevo_auth_error(self):
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.json.return_value = {'code': 'unauthorized', 'message': 'Key not found'}

        with self.assertLogs('config.email_backends', level='ERROR') as captured:
            with patch('config.email_backends.requests.post', return_value=mock_response):
                res = self.client.post(self.register_url, self.valid_payload, format='json')

        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('authentication failed', res.data['detail'].lower())
        self.assertFalse(User.objects.filter(username='brevo_user').exists())
        joined_logs = '\n'.join(captured.output)
        self.assertNotIn('xkeysib-test-secret-never-logged', joined_logs)

    def test_registration_rolls_back_on_brevo_server_error(self):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.json.return_value = {'code': 'internal_error'}

        with patch('config.email_backends.requests.post', return_value=mock_response):
            res = self.client.post(self.register_url, self.valid_payload, format='json')

        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(User.objects.filter(username='brevo_user').exists())
class HealthCheckEndpointTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse('health-check')

    def tearDown(self):
        cache.clear()

    def test_health_endpoint_returns_200_and_expected_json(self):
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, {'status': 'ok', 'database': 'ok'})

    def test_health_endpoint_does_not_require_authentication(self):
        # No credentials set; endpoint must still be publicly reachable.
        self.client.credentials()
        res = self.client.get(self.url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_health_endpoint_returns_503_when_database_unavailable(self):
        with patch('accounts.views.connection.cursor', side_effect=Exception('db down')):
            res = self.client.get(self.url)
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(res.data, {'status': 'unhealthy', 'database': 'unavailable'})
        # Must not leak internal exception details.
        self.assertNotIn('db down', str(res.data))


class SecurityHeadersSettingsTests(SimpleTestCase):
    def _probe_settings(self, *, debug: str, extra_env: dict[str, str | None] | None = None):
        import os
        import subprocess
        import sys

        env = os.environ.copy()
        for key in (
            'SECRET_KEY', 'DEBUG', 'SECURE_SSL_REDIRECT',
            'SECURE_HSTS_SECONDS', 'SECURE_HSTS_INCLUDE_SUBDOMAINS', 'SECURE_HSTS_PRELOAD',
        ):
            env.pop(key, None)
        env['DEBUG'] = debug
        env['SECRET_KEY'] = _PROBE_SECRET_KEY
        for k, v in (extra_env or {}).items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v

        backend_dir = Path(settings.BASE_DIR)
        code = r'''
import os, sys, pathlib, types
sys.argv = ['manage.py', 'check']
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
backend_dir = pathlib.Path({backend_dir!r})
settings_path = backend_dir / 'config' / 'settings.py'
source = settings_path.read_text(encoding='utf-8')
source = source.replace(
    "_load_dotenv(BASE_DIR / \".env\")",
    "def _load_dotenv(_p): return None\n_load_dotenv(BASE_DIR / \".env\")",
)
mod = types.ModuleType('_settings_probe')
mod.__file__ = str(settings_path)
mod.__package__ = 'config'
g = mod.__dict__
exec(compile(source, str(settings_path), 'exec'), g)
for name in (
    'DEBUG','SECURE_SSL_REDIRECT','SECURE_PROXY_SSL_HEADER',
    'SECURE_HSTS_SECONDS','SECURE_HSTS_INCLUDE_SUBDOMAINS','SECURE_HSTS_PRELOAD',
):
    print(name + '=' + repr(g.get(name)))
'''.format(backend_dir=str(backend_dir))
        proc = subprocess.run([sys.executable, '-c', code], cwd=str(backend_dir), env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, msg=(proc.stdout or '') + (proc.stderr or ''))
        values = {}
        for line in proc.stdout.splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                values[k.strip()] = v.strip()
        return values

    def test_hsts_disabled_when_debug_true(self):
        vals = self._probe_settings(debug='True', extra_env={'SECURE_HSTS_SECONDS': '31536000', 'SECURE_HSTS_INCLUDE_SUBDOMAINS': 'True', 'SECURE_HSTS_PRELOAD': 'True'})
        self.assertEqual(vals['DEBUG'], 'True')
        self.assertEqual(vals['SECURE_HSTS_SECONDS'], '0')
        self.assertEqual(vals['SECURE_HSTS_INCLUDE_SUBDOMAINS'], 'False')
        self.assertEqual(vals['SECURE_HSTS_PRELOAD'], 'False')

    def test_hsts_conservative_default_in_production(self):
        vals = self._probe_settings(debug='False')
        self.assertEqual(vals['DEBUG'], 'False')
        # Conservative rollout default (5 minutes) unless explicitly configured.
        self.assertEqual(vals['SECURE_HSTS_SECONDS'], '300')
        self.assertEqual(vals['SECURE_HSTS_INCLUDE_SUBDOMAINS'], 'False')
        self.assertEqual(vals['SECURE_HSTS_PRELOAD'], 'False')

    def test_hsts_respects_explicit_production_values(self):
        vals = self._probe_settings(debug='False', extra_env={'SECURE_HSTS_SECONDS': '3600', 'SECURE_HSTS_INCLUDE_SUBDOMAINS': 'False', 'SECURE_HSTS_PRELOAD': 'False'})
        self.assertEqual(vals['SECURE_HSTS_SECONDS'], '3600')
        self.assertEqual(vals['SECURE_HSTS_INCLUDE_SUBDOMAINS'], 'False')
        self.assertEqual(vals['SECURE_HSTS_PRELOAD'], 'False')

    def test_secure_ssl_redirect_forced_off_in_debug(self):
        vals = self._probe_settings(debug='True', extra_env={'SECURE_SSL_REDIRECT': 'True'})
        self.assertEqual(vals['DEBUG'], 'True')
        self.assertEqual(vals['SECURE_SSL_REDIRECT'], 'False')

    def test_secure_ssl_redirect_enabled_in_production_when_configured(self):
        vals = self._probe_settings(debug='False', extra_env={'SECURE_SSL_REDIRECT': 'True'})
        self.assertEqual(vals['DEBUG'], 'False')
        self.assertEqual(vals['SECURE_SSL_REDIRECT'], 'True')

    def test_secure_proxy_ssl_header_preserved_for_render(self):
        vals = self._probe_settings(debug='False')
        self.assertEqual(vals['SECURE_PROXY_SSL_HEADER'], "('HTTP_X_FORWARDED_PROTO', 'https')")


class SecurityHeadersRuntimeTests(APITestCase):
    def test_hsts_header_present_when_enabled(self):
        with override_settings(
            DEBUG=False,
            SECURE_HSTS_SECONDS=300,
            SECURE_HSTS_INCLUDE_SUBDOMAINS=False,
            SECURE_HSTS_PRELOAD=False,
            SECURE_SSL_REDIRECT=False,
            SECURE_SSL_HOST=None,
            ALLOWED_HOSTS=['testserver', 'localhost'],
        ):
            client = Client()
            resp = client.get('/api/health/', secure=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get('Strict-Transport-Security'), 'max-age=300')

    def test_hsts_header_absent_when_debug_true(self):
        with override_settings(
            DEBUG=True,
            SECURE_HSTS_SECONDS=0,
            SECURE_HSTS_INCLUDE_SUBDOMAINS=False,
            SECURE_HSTS_PRELOAD=False,
            SECURE_SSL_REDIRECT=False,
            ALLOWED_HOSTS=['testserver', 'localhost'],
        ):
            client = Client()
            resp = client.get('/api/health/', secure=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.get('Strict-Transport-Security'))

    def test_https_redirect_when_enabled(self):
        with override_settings(
            DEBUG=False,
            SECURE_SSL_REDIRECT=True,
            SECURE_SSL_HOST=None,
            SECURE_HSTS_SECONDS=0,
            SECURE_HSTS_INCLUDE_SUBDOMAINS=False,
            SECURE_HSTS_PRELOAD=False,
            ALLOWED_HOSTS=['testserver', 'localhost'],
        ):
            client = Client()
            resp = client.get('/api/health/', secure=False)
        self.assertEqual(resp.status_code, 301)
        self.assertTrue(resp['Location'].startswith('https://'))

    def test_no_https_redirect_when_disabled(self):
        with override_settings(
            DEBUG=False,
            SECURE_SSL_REDIRECT=False,
            SECURE_HSTS_SECONDS=0,
            SECURE_HSTS_INCLUDE_SUBDOMAINS=False,
            SECURE_HSTS_PRELOAD=False,
            ALLOWED_HOSTS=['testserver', 'localhost'],
        ):
            client = Client()
            resp = client.get('/api/health/', secure=False)
        self.assertEqual(resp.status_code, 200)

@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class UsernameOrEmailLoginTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.login_url = reverse('token_obtain_pair')
        self.password = 'StrongPassword123!'
        self.user = User.objects.create_user(
            username='login_customer',
            email='login_customer@greennest.test',
            password=self.password,
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )

    def test_login_succeeds_with_username(self):
        res = self.client.post(
            self.login_url,
            {'username': self.user.username, 'password': self.password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)
        self.assertNotIn('refresh', res.data)
        self.assertIn(settings.AUTH_REFRESH_COOKIE_NAME, res.cookies)

    def test_login_succeeds_with_email(self):
        res = self.client.post(
            self.login_url,
            {'username': self.user.email, 'password': self.password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)
        self.assertNotIn('refresh', res.data)
        self.assertIn(settings.AUTH_REFRESH_COOKIE_NAME, res.cookies)

    def test_login_with_email_is_case_insensitive(self):
        res = self.client.post(
            self.login_url,
            {'username': 'LOGIN_CUSTOMER@GREENNEST.TEST', 'password': self.password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertSetEqual(set(res.data.keys()), {'access'})
        self.assertIn(settings.AUTH_REFRESH_COOKIE_NAME, res.cookies)

    def test_login_rejects_incorrect_password_for_username(self):
        res = self.client.post(
            self.login_url,
            {'username': self.user.username, 'password': 'WrongPassword999!'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', res.data)

    def test_login_rejects_incorrect_password_for_email(self):
        res = self.client.post(
            self.login_url,
            {'username': self.user.email, 'password': 'WrongPassword999!'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', res.data)

    def test_login_rejects_unknown_email(self):
        res = self.client.post(
            self.login_url,
            {'username': 'nobody@greennest.test', 'password': self.password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', res.data)

    def test_inactive_verified_user_cannot_login(self):
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])

        res = self.client.post(
            self.login_url,
            {'username': self.user.username, 'password': self.password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', res.data)
        self.assertNotIn('refresh', res.data)
