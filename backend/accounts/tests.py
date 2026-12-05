from datetime import timedelta
import re
import smtplib
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import EmailVerificationOTP, User


def extract_otp_from_email(email_message) -> str:
    match = re.search(r'\b(\d{6})\b', email_message.body)
    assert match is not None, f'No 6-digit OTP found in email body: {email_message.body}'
    return match.group(1)


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class EmailVerificationAuthTests(APITestCase):
    def setUp(self):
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
        self.assertIn('refresh', login_res.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_res.data['access']}")
        profile_res = self.client.get(self.profile_url)
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.assertTrue(profile_res.data['is_email_verified'])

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
