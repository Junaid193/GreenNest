from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


@override_settings(
    AUTH_REFRESH_COOKIE_SECURE=False,
    AUTH_REFRESH_COOKIE_SAMESITE="Lax",
    CSRF_COOKIE_SECURE=False,
    CSRF_COOKIE_SAMESITE="Lax",
)
class JwtCookieAuthTests(APITestCase):
    def setUp(self):
        cache.clear()
        from rest_framework.test import APIClient
        self.client = APIClient(enforce_csrf_checks=True)
        self.login_url = reverse("token_obtain_pair")
        self.refresh_url = reverse("token_refresh")
        self.logout_url = reverse("logout")
        self.csrf_url = reverse("auth-csrf")
        self.profile_url = reverse("profile")
        self.password = "StrongPassword123!"
        self.user = User.objects.create_user(
            username="cookie_user",
            email="cookie_user@greennest.test",
            password=self.password,
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )

    def _login(self, username=None, password=None):
        return self.client.post(
            self.login_url,
            {"username": username or self.user.username, "password": password or self.password},
            format="json",
        )

    def _set_csrf(self):
        res = self.client.get(self.csrf_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        token = res.data.get("csrfToken") or self.client.cookies.get("csrftoken")
        if hasattr(token, "value"):
            token = token.value
        self.client.credentials(HTTP_X_CSRFTOKEN=str(token))
        return token

    def test_login_sets_httponly_refresh_cookie_and_no_refresh_in_body(self):
        res = self._login()
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertNotIn("refresh", res.data)
        cookie = res.cookies[settings.AUTH_REFRESH_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["path"], settings.AUTH_REFRESH_COOKIE_PATH)
        self.assertEqual(cookie["samesite"], settings.AUTH_REFRESH_COOKIE_SAMESITE)
        # In this test override secure is False (local dev mode).
        self.assertFalse(cookie["secure"])

    def test_refresh_uses_cookie_rotates_and_returns_new_access(self):
        login_res = self._login()
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        old_cookie = login_res.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value
        self.assertTrue(old_cookie)

        self._set_csrf()
        refresh_res = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_res.data)
        self.assertNotIn("refresh", refresh_res.data)
        new_cookie = refresh_res.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value
        self.assertTrue(new_cookie)
        self.assertNotEqual(new_cookie, old_cookie)

    def test_old_refresh_token_rejected_after_rotation(self):
        login_res = self._login()
        old_refresh = login_res.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value

        # rotate once
        self._set_csrf()
        first = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        rotated = first.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value
        self.assertNotEqual(rotated, old_refresh)

        # attempt to reuse old refresh token via cookie
        self.client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = old_refresh
        self._set_csrf()
        second = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(second.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_requires_csrf(self):
        self._login()
        # no CSRF header
        res = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_refresh_missing_cookie_rejected(self):
        self._set_csrf()
        res = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_revokes_refresh_cookie_token(self):
        login_res = self._login()
        access = login_res.data["access"]
        refresh_cookie = login_res.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self._set_csrf()

        res = self.client.post(self.logout_url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # The revoked refresh token cannot be used anymore.
        self.client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = refresh_cookie
        self._set_csrf()
        refresh_res = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(refresh_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_requires_csrf(self):
        login_res = self._login()
        access = login_res.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        # no CSRF
        res = self.client.post(self.logout_url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_user_cannot_refresh(self):
        login_res = self._login()
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        self._set_csrf()
        res = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_blacklisted_token_rejected(self):
        login_res = self._login()
        refresh_value = login_res.cookies[settings.AUTH_REFRESH_COOKIE_NAME].value
        token = RefreshToken(refresh_value)
        token.blacklist()

        self.client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = refresh_value
        self._set_csrf()
        res = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_csrf_endpoint_sets_cookie(self):
        res = self.client.get(self.csrf_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("csrftoken", res.cookies)
        self.assertIn("csrfToken", res.data)


@override_settings(
    AUTH_REFRESH_COOKIE_SECURE=True,
    AUTH_REFRESH_COOKIE_SAMESITE="None",
    CSRF_COOKIE_SECURE=True,
    CSRF_COOKIE_SAMESITE="None",
)
class JwtCookieSecureSettingsTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="secure_user",
            email="secure_user@greennest.test",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )

    def tearDown(self):
        cache.clear()

    def test_login_cookie_attributes_secure_samesite_none(self):
        res = self.client.post(
            reverse("token_obtain_pair"),
            {"username": self.user.username, "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        cookie = res.cookies[settings.AUTH_REFRESH_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertTrue(cookie["secure"])
        self.assertEqual(cookie["samesite"], "None")
