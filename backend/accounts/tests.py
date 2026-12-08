from datetime import timedelta
import re
import smtplib
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.core import mail
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
import requests
from rest_framework import status
from rest_framework.test import APITestCase

from addresses.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from products.models import Product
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


@override_settings(ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
class MobileNumberAndAdminAccessControlTests(APITestCase):
    def setUp(self):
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
        self.assertNotIn('is_superuser', get_res.data)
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

        # Superuser with role=CUSTOMER is decoupled from storefront admin APIs and profile.is_admin
        self._auth_as('super_admin', 'SuperPassword123!')
        profile_res = self.client.get(self.profile_url)
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.assertFalse(profile_res.data['is_admin'])
        self.assertNotIn('is_staff', profile_res.data)
        self.assertNotIn('is_superuser', profile_res.data)
        self.assertEqual(self.client.get(self.admin_overview_url).status_code, status.HTTP_403_FORBIDDEN)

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
    EMAIL_BACKEND='config.email_backends.BrevoEmailBackend',
    BREVO_API_KEY='xkeysib-test-secret-never-logged',
    BREVO_API_URL='https://api.brevo.com/v3/smtp/email',
    BREVO_TIMEOUT=15,
    DEFAULT_FROM_EMAIL='jun786junaid@gmail.com',
    DEFAULT_FROM_NAME='GreenNest',
)
class BrevoEmailIntegrationTests(APITestCase):
    def setUp(self):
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
