from decimal import Decimal
import hashlib
import hmac
import json
import smtplib
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.settings import api_settings
from rest_framework.test import APITestCase

from accounts.models import User
from addresses.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from products.models import Product
from sellers.models import SellerProfile
from .emails import send_admin_order_notification
from .models import Order, SellerSubOrder


@override_settings(
    ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'],
    RAZORPAY_KEY_ID='rzp_test_key123',
    RAZORPAY_KEY_SECRET='rzp_test_secret456',
    RAZORPAY_WEBHOOK_SECRET='rzp_webhook_secret789',
    ORDER_NOTIFICATION_EMAIL='',
    ADMIN_NOTIFICATION_EMAIL='owner-notify@greennest.test',
    DEFAULT_FROM_EMAIL='noreply@greennest.test',
)
class MultiSellerOrdersRazorpayReviewsTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name='Indoor', slug='indoor', is_active=True)

        self.customer = User.objects.create_user(
            username='buyer_one',
            first_name='Aarav',
            last_name='Sharma',
            email='buyer@greennest.test',
            phone_number='+919876543210',
            password='BuyerPassword123!',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )
        self.other_customer = User.objects.create_user(
            username='non_buyer',
            email='nonbuyer@greennest.test',
            password='BuyerPassword123!',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )

        self.seller_a = User.objects.create_user(
            username='seller_alpha',
            email='alpha@greennest.test',
            password='SellerPassword123!',
            role=User.Role.SELLER,
            is_active=True,
            is_email_verified=True,
        )
        self.profile_a = SellerProfile.objects.create(
            user=self.seller_a,
            seller_name='Alpha Owner',
            phone_number='+919999000011',
            business_name='Alpha Botanicals',
            business_email='alpha-store@greennest.test',
            business_address='10 Leaf Way',
            approval_status=SellerProfile.ApprovalStatus.APPROVED,
        )

        self.seller_b = User.objects.create_user(
            username='seller_beta',
            email='beta@greennest.test',
            password='SellerPassword123!',
            role=User.Role.SELLER,
            is_active=True,
            is_email_verified=True,
        )
        self.profile_b = SellerProfile.objects.create(
            user=self.seller_b,
            seller_name='Beta Owner',
            phone_number='+919999000022',
            business_name='Beta Blooms',
            business_email='beta-store@greennest.test',
            business_address='20 Petal Road',
            approval_status=SellerProfile.ApprovalStatus.APPROVED,
        )

        self.product_a = Product.objects.create(
            seller=self.seller_a,
            name='Monstera',
            slug='monstera',
            description='Tropical leaf plant',
            category=self.category,
            price=Decimal('600.00'),
            discount_price=Decimal('500.00'),
            sku='SKU-ALPHA-1',
            stock_quantity=5,
            image_url='https://cdn.example.com/monstera.jpg',
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )
        self.product_b = Product.objects.create(
            seller=self.seller_b,
            name='Peace Lily',
            slug='peace-lily',
            description='White bloom',
            category=self.category,
            price=Decimal('300.00'),
            sku='SKU-BETA-1',
            stock_quantity=4,
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )

        self.address = Address.objects.create(
            user=self.customer,
            full_name='Aarav Sharma',
            phone_number='+919876543210',
            house_number='Apt 12',
            road_name='MG Road',
            landmark='Near Cubbon Park',
            city='Bengaluru',
            state='Karnataka',
            pincode='560001',
            is_default=True,
        )

        self.cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(cart=self.cart, product=self.product_a, quantity=1)
        CartItem.objects.create(cart=self.cart, product=self.product_b, quantity=1)

    def _auth_as(self, username: str, password: str):
        res = self.client.post(
            reverse('token_obtain_pair'),
            {'username': username, 'password': password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def test_multi_seller_cod_checkout_emails_stock_deduction_idempotency_and_cancellation(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        preview = self.client.get(reverse('checkout-preview'))
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        self.assertEqual(preview.data['subtotal'], '800.00')
        self.assertEqual(preview.data['delivery_charge'], '79.00')
        self.assertEqual(preview.data['total_amount'], '879.00')
        self.assertEqual(len(preview.data['vendors']), 2)

        with self.captureOnCommitCallbacks(execute=True):
            res1 = self.client.post(
                reverse('checkout-create'),
                {
                    'address_id': self.address.id,
                    'payment_method': 'COD',
                    'idempotency_key': 'idem-cod-1',
                },
                format='json',
            )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        order_number = res1.data['order']['order_number']
        self.assertEqual(len(res1.data['order']['suborders']), 2)
        self.assertEqual(res1.data['order']['order_status'], 'CONFIRMED')

        # Emails sent: 1 admin + 1 customer confirmation + 2 isolated seller emails = 4
        self.assertEqual(len(mail.outbox), 4)
        admin_emails = [m for m in mail.outbox if m.to == ['owner-notify@greennest.test']]
        self.assertEqual(len(admin_emails), 1)
        admin_msg = admin_emails[0]
        self.assertEqual(admin_msg.subject, f'New Order Received – GreenNest | Order #{order_number}')
        self.assertIn('You have received a new order!', admin_msg.alternatives[0][0])
        self.assertIn('Aarav Sharma', admin_msg.body)
        self.assertIn('buyer@greennest.test', admin_msg.body)
        self.assertIn('Near Cubbon Park', admin_msg.body)
        self.assertIn('Monstera', admin_msg.body)
        self.assertIn('Peace Lily', admin_msg.body)
        self.assertIn('Rs. 879.00', admin_msg.body)

        buyer_emails = [m for m in mail.outbox if m.to == ['buyer@greennest.test']]
        self.assertEqual(len(buyer_emails), 1)

        alpha_emails = [m for m in mail.outbox if m.to == ['alpha-store@greennest.test']]
        beta_emails = [m for m in mail.outbox if m.to == ['beta-store@greennest.test']]
        self.assertEqual(len(alpha_emails), 1)
        self.assertEqual(len(beta_emails), 1)
        # Seller isolation in emails
        self.assertIn('Monstera', alpha_emails[0].body)
        self.assertNotIn('Peace Lily', alpha_emails[0].body)
        self.assertIn('Peace Lily', beta_emails[0].body)
        self.assertNotIn('Monstera', beta_emails[0].body)

        # Duplicate COD checkout with same idempotency_key sends 0 extra emails and deducts 0 extra stock
        with self.captureOnCommitCallbacks(execute=True):
            res2 = self.client.post(
                reverse('checkout-create'),
                {
                    'address_id': self.address.id,
                    'payment_method': 'COD',
                    'idempotency_key': 'idem-cod-1',
                },
                format='json',
            )
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res2.data['order']['order_number'], order_number)
        self.assertEqual(len(mail.outbox), 4)

        self.product_a.refresh_from_db()
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 4)
        self.assertEqual(self.product_b.stock_quantity, 3)
        self.assertEqual(self.cart.items.count(), 0)

        # Seller cannot touch another seller's suborder
        self._auth_as('seller_alpha', 'SellerPassword123!')
        sub_b = SellerSubOrder.objects.get(seller=self.seller_b)
        self.assertEqual(
            self.client.patch(
                reverse('seller-order-status', args=[sub_b.id]),
                {'fulfillment_status': 'PACKED'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Customer cancels order -> stock restored + cancellation email sent
        self._auth_as('buyer_one', 'BuyerPassword123!')
        with self.captureOnCommitCallbacks(execute=True):
            cancel_res = self.client.post(
                reverse('order-cancel', args=[order_number]),
                {'reason': 'Changed mind'},
                format='json',
            )
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_res.data['order_status'], 'CANCELLED')
        self.assertEqual(len(mail.outbox), 5)
        self.assertIn('Cancelled', mail.outbox[-1].subject)

        self.product_a.refresh_from_db()
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 5)
        self.assertEqual(self.product_b.stock_quantity, 4)

    def test_razorpay_create_verify_emails_failure_unauthorized_and_duplicate_webhook(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        mock_client = MagicMock()
        mock_client.order.create.return_value = {
            'id': 'order_rzp_12345',
            'amount': 87900,
            'currency': 'INR',
        }

        with self.captureOnCommitCallbacks(execute=True):
            with patch('orders.services.razorpay.Client', return_value=mock_client):
                res = self.client.post(
                    reverse('payment-create-order'),
                    {
                        'address_id': self.address.id,
                        'idempotency_key': 'idem-rzp-1',
                    },
                    format='json',
                )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['razorpay_order_id'], 'order_rzp_12345')
        self.assertEqual(res.data['key_id'], 'rzp_test_key123')
        # Before verification: no stock deducted, cart NOT cleared, NO emails sent
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 5)
        self.assertEqual(self.cart.items.count(), 2)
        self.assertEqual(len(mail.outbox), 0)

        # Unauthorized user cannot verify another customer's payment
        valid_sig = hmac.new(
            b'rzp_test_secret456',
            b'order_rzp_12345|pay_rzp_999',
            hashlib.sha256,
        ).hexdigest()
        self._auth_as('non_buyer', 'BuyerPassword123!')
        unauth_verify = self.client.post(
            reverse('payment-verify'),
            {
                'razorpay_order_id': 'order_rzp_12345',
                'razorpay_payment_id': 'pay_rzp_999',
                'razorpay_signature': valid_sig,
            },
            format='json',
        )
        self.assertEqual(unauth_verify.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(len(mail.outbox), 0)

        # Invalid signature rejected without sending emails
        self._auth_as('buyer_one', 'BuyerPassword123!')
        bad_verify = self.client.post(
            reverse('payment-verify'),
            {
                'razorpay_order_id': 'order_rzp_12345',
                'razorpay_payment_id': 'pay_rzp_999',
                'razorpay_signature': 'invalid_sig',
            },
            format='json',
        )
        self.assertEqual(bad_verify.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(len(mail.outbox), 0)

        # Valid signature confirms payment, deducts stock, clears cart, sends 5 emails
        # (1 admin + 1 customer order confirm + 1 customer payment confirm + 2 seller emails)
        with self.captureOnCommitCallbacks(execute=True):
            ok_verify = self.client.post(
                reverse('payment-verify'),
                {
                    'razorpay_order_id': 'order_rzp_12345',
                    'razorpay_payment_id': 'pay_rzp_999',
                    'razorpay_signature': valid_sig,
                },
                format='json',
            )
        self.assertEqual(ok_verify.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_verify.data['order']['payment_status'], 'PAID')
        self.assertEqual(ok_verify.data['order']['order_status'], 'CONFIRMED')
        self.assertEqual(self.cart.items.count(), 0)
        self.assertEqual(len(mail.outbox), 5)

        admin_msgs = [m for m in mail.outbox if m.to == ['owner-notify@greennest.test']]
        self.assertEqual(len(admin_msgs), 1)
        self.assertIn('pay_rzp_999', admin_msgs[0].body)

        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 4)

        # Duplicate verify call sends 0 extra emails and deducts 0 extra stock
        with self.captureOnCommitCallbacks(execute=True):
            dup_verify = self.client.post(
                reverse('payment-verify'),
                {
                    'razorpay_order_id': 'order_rzp_12345',
                    'razorpay_payment_id': 'pay_rzp_999',
                    'razorpay_signature': valid_sig,
                },
                format='json',
            )
        self.assertEqual(dup_verify.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 5)

        # Invalid webhook signature rejected
        self.client.credentials()
        bad_wh = self.client.post(
            reverse('payment-webhook'),
            data=b'{}',
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE='bad_webhook_sig',
        )
        self.assertEqual(bad_wh.status_code, status.HTTP_400_BAD_REQUEST)

        # Duplicate valid webhook sends 0 extra emails & 0 extra stock deduction
        webhook_body = json.dumps({
            'event': 'payment.captured',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_rzp_999',
                        'order_id': 'order_rzp_12345',
                        'amount': 87900,
                        'currency': 'INR',
                    }
                }
            },
        }).encode('utf-8')
        webhook_sig = hmac.new(b'rzp_webhook_secret789', webhook_body, hashlib.sha256).hexdigest()

        with self.captureOnCommitCallbacks(execute=True):
            wh_res = self.client.post(
                reverse('payment-webhook'),
                data=webhook_body,
                content_type='application/json',
                HTTP_X_RAZORPAY_SIGNATURE=webhook_sig,
            )
        self.assertEqual(wh_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 5)
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 4)

    def test_failed_payment_and_failed_order_send_no_admin_emails(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        # Failed order creation (invalid address) -> 0 emails
        with self.captureOnCommitCallbacks(execute=True):
            bad_order = self.client.post(
                reverse('checkout-create'),
                {'address_id': 99999, 'payment_method': 'COD'},
                format='json',
            )
        self.assertEqual(bad_order.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(len(mail.outbox), 0)

        # Razorpay payment failure -> 0 admin/payment emails
        mock_client = MagicMock()
        mock_client.order.create.return_value = {
            'id': 'order_rzp_fail1',
            'amount': 87900,
            'currency': 'INR',
        }
        with self.captureOnCommitCallbacks(execute=True):
            with patch('orders.services.razorpay.Client', return_value=mock_client):
                self.client.post(
                    reverse('payment-create-order'),
                    {'address_id': self.address.id},
                    format='json',
                )
            fail_res = self.client.post(
                reverse('payment-failure'),
                {'razorpay_order_id': 'order_rzp_fail1', 'reason': 'Card declined'},
                format='json',
            )
        self.assertEqual(fail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(fail_res.data['order']['payment_status'], 'FAILED')
        self.assertEqual(len(mail.outbox), 0)

    def test_smtp_failure_does_not_rollback_order_and_retry_command_recovers(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        with patch(
            'orders.emails.EmailMultiAlternatives.send',
            side_effect=smtplib.SMTPException('Temporary SMTP outage'),
        ):
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(
                    reverse('checkout-create'),
                    {'address_id': self.address.id, 'payment_method': 'COD'},
                    format='json',
                )

        # Order still created and stock deducted safely
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(order_number=res.data['order']['order_number'])
        self.assertEqual(order.order_status, Order.OrderStatus.CONFIRMED)
        self.assertIsNone(order.admin_notified_at)
        self.assertIn('SMTP', order.last_email_error)

        # Safe retry command sends pending emails once SMTP recovers
        call_command('retry_order_emails')
        order.refresh_from_db()
        self.assertIsNotNone(order.admin_notified_at)
        self.assertEqual(len(mail.outbox), 4)

    def test_verified_purchase_reviews_and_shipping_status_emails(self):
        self._auth_as('non_buyer', 'BuyerPassword123!')
        no_review = self.client.post(
            reverse('product-reviews', args=[self.product_a.id]),
            {'rating': 5, 'comment': 'Fake review'},
            format='json',
        )
        self.assertEqual(no_review.status_code, status.HTTP_403_FORBIDDEN)

        self._auth_as('buyer_one', 'BuyerPassword123!')
        with self.captureOnCommitCallbacks(execute=True):
            order_res = self.client.post(
                reverse('checkout-create'),
                {'address_id': self.address.id, 'payment_method': 'COD'},
                format='json',
            )
        order_number = order_res.data['order']['order_number']
        mail.outbox.clear()

        # Sellers mark both suborders SHIPPED -> triggers customer shipped email
        self._auth_as('seller_alpha', 'SellerPassword123!')
        sub_a = SellerSubOrder.objects.get(order__order_number=order_number, seller=self.seller_a)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(
                reverse('seller-order-status', args=[sub_a.id]),
                {'fulfillment_status': 'SHIPPED', 'tracking_number': 'TRK-A1'},
                format='json',
            )
        self._auth_as('seller_beta', 'SellerPassword123!')
        sub_b = SellerSubOrder.objects.get(order__order_number=order_number, seller=self.seller_b)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(
                reverse('seller-order-status', args=[sub_b.id]),
                {'fulfillment_status': 'SHIPPED', 'tracking_number': 'TRK-B1'},
                format='json',
            )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Shipped', mail.outbox[0].subject)

        # Verified buyer reviews
        self._auth_as('buyer_one', 'BuyerPassword123!')
        prod_rev = self.client.post(
            reverse('product-reviews', args=[self.product_a.id]),
            {'rating': 5, 'title': 'Lush and healthy!', 'comment': 'Arrived well packed.'},
            format='json',
        )
        self.assertEqual(prod_rev.status_code, status.HTTP_201_CREATED)

        store_rev = self.client.post(
            reverse('seller-reviews', args=[self.profile_a.business_slug]),
            {'rating': 5, 'comment': 'Great nursery!'},
            format='json',
        )
        self.assertEqual(store_rev.status_code, status.HTTP_201_CREATED)

        self.client.credentials()
        detail_res = self.client.get(reverse('product-detail', args=[self.product_a.slug]))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data['average_rating'], 5.0)
        self.assertEqual(detail_res.data['review_count'], 1)

    def test_checkout_requires_valid_mobile_number_and_updates_legacy_profile(self):
        legacy_cart = Cart.objects.create(user=self.other_customer)
        CartItem.objects.create(cart=legacy_cart, product=self.product_a, quantity=1)
        legacy_addr = Address.objects.create(
            user=self.other_customer,
            full_name='Legacy Buyer',
            phone_number='+919876543299',
            house_number='45B',
            road_name='Palm Street',
            city='Bengaluru',
            state='Karnataka',
            pincode='560002',
            is_default=True,
        )

        self._auth_as('non_buyer', 'BuyerPassword123!')

        # Checkout without profile phone or contact_phone_number fails cleanly
        missing_phone_res = self.client.post(
            reverse('checkout-create'),
            {'address_id': legacy_addr.id, 'payment_method': 'COD'},
            format='json',
        )
        self.assertEqual(missing_phone_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mobile number', missing_phone_res.data['detail'].lower())

        # Invalid contact_phone_number fails validation
        bad_phone_res = self.client.post(
            reverse('checkout-create'),
            {
                'address_id': legacy_addr.id,
                'payment_method': 'COD',
                'contact_phone_number': '123',
            },
            format='json',
        )
        self.assertEqual(bad_phone_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('contact_phone_number', bad_phone_res.data)

        # Valid contact_phone_number completes checkout and saves mobile onto profile
        with self.captureOnCommitCallbacks(execute=True):
            ok_res = self.client.post(
                reverse('checkout-create'),
                {
                    'address_id': legacy_addr.id,
                    'payment_method': 'COD',
                    'contact_phone_number': '+91 98765-43298',
                },
                format='json',
            )
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)
        self.other_customer.refresh_from_db()
        self.assertEqual(self.other_customer.phone_number, '+919876543298')

        # Customer cannot view another customer's order
        order_number = ok_res.data['order']['order_number']
        self._auth_as('buyer_one', 'BuyerPassword123!')
        self.assertEqual(
            self.client.get(reverse('order-detail', args=[order_number])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    @override_settings(
        EMAIL_BACKEND='config.email_backends.BrevoEmailBackend',
        BREVO_API_KEY='xkeysib-order-test-key',
        DEFAULT_FROM_EMAIL='jun786junaid@gmail.com',
        DEFAULT_FROM_NAME='GreenNest',
    )
    def test_brevo_sends_html_and_text_order_emails(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_response.json.return_value = {'messageId': '<order-msg@brevo.test>'}

        with patch('config.email_backends.requests.post', return_value=mock_response) as mock_post:
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(
                    reverse('checkout-create'),
                    {'address_id': self.address.id, 'payment_method': 'COD'},
                    format='json',
                )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        # 1 admin + 1 customer + 2 seller suborder notifications = 4 Brevo HTTP calls
        self.assertEqual(mock_post.call_count, 4)
        for call in mock_post.call_args_list:
            payload = call.kwargs['json']
            self.assertEqual(payload['sender'], {'email': 'jun786junaid@gmail.com', 'name': 'GreenNest'})
            self.assertTrue(payload.get('textContent'))
            self.assertTrue(payload.get('htmlContent'))

    @override_settings(
        ORDER_NOTIFICATION_EMAIL='jun786junaid@gmail.com',
        ADMIN_NOTIFICATION_EMAIL='',
    )
    def test_order_notification_email_env_var_and_complete_details(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post(
                reverse('checkout-create'),
                {'address_id': self.address.id, 'payment_method': 'COD'},
                format='json',
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(order_number=res.data['order']['order_number'])

        admin_emails = [m for m in mail.outbox if m.to == ['jun786junaid@gmail.com']]
        self.assertEqual(len(admin_emails), 1)
        msg = admin_emails[0]
        html = msg.alternatives[0][0]

        for expected in (
            f'#{order.id}',
            order.order_number,
            'Aarav Sharma',
            'buyer@greennest.test',
            '+919876543210',
            'Apt 12',
            'MG Road',
            'Near Cubbon Park',
            'Bengaluru',
            'Karnataka',
            '560001',
            'Monstera',
            'Peace Lily',
            'Rs. 500.00',
            'Rs. 300.00',
            'Rs. 800.00',
            'Rs. 100.00',
            'Rs. 79.00',
            'Rs. 879.00',
            'COD',
            'PENDING',
        ):
            self.assertIn(expected, msg.body)
            self.assertIn(expected, html)

    @override_settings(ORDER_NOTIFICATION_EMAIL='jun786junaid@gmail.com')
    def test_admin_notification_skips_failed_unpaid_razorpay_and_cancelled_orders_and_prevents_duplicates(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')
        mock_client = MagicMock()
        mock_client.order.create.return_value = {
            'id': 'order_rzp_guard_1',
            'amount': 87900,
            'currency': 'INR',
        }

        with self.captureOnCommitCallbacks(execute=True):
            with patch('orders.services.razorpay.Client', return_value=mock_client):
                res = self.client.post(
                    reverse('payment-create-order'),
                    {'address_id': self.address.id},
                    format='json',
                )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(order_number=res.data['order_number'])

        # Unpaid/pending Razorpay order must NOT send admin notification
        self.assertFalse(send_admin_order_notification(order))
        self.assertEqual(len(mail.outbox), 0)

        # Failed Razorpay order must NOT send admin notification
        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=['payment_status'])
        self.assertFalse(send_admin_order_notification(order))
        self.assertEqual(len(mail.outbox), 0)

        # Cancelled order must NOT send admin notification
        order.payment_status = Order.PaymentStatus.PENDING
        order.order_status = Order.OrderStatus.CANCELLED
        order.save(update_fields=['payment_status', 'order_status'])
        self.assertFalse(send_admin_order_notification(order))
        self.assertEqual(len(mail.outbox), 0)

        # Confirmed Razorpay payment sends exactly once and prevents duplicates
        order.order_status = Order.OrderStatus.PENDING
        order.save(update_fields=['order_status'])
        valid_sig = hmac.new(
            b'rzp_test_secret456',
            b'order_rzp_guard_1|pay_rzp_guard_1',
            hashlib.sha256,
        ).hexdigest()
        with self.captureOnCommitCallbacks(execute=True):
            verify_res = self.client.post(
                reverse('payment-verify'),
                {
                    'razorpay_order_id': 'order_rzp_guard_1',
                    'razorpay_payment_id': 'pay_rzp_guard_1',
                    'razorpay_signature': valid_sig,
                },
                format='json',
            )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len([m for m in mail.outbox if m.to == ['jun786junaid@gmail.com']]), 1)

        # Direct retry must be blocked by admin_notified_at
        order.refresh_from_db()
        self.assertIsNotNone(order.admin_notified_at)
        self.assertFalse(send_admin_order_notification(order))
        self.assertEqual(len([m for m in mail.outbox if m.to == ['jun786junaid@gmail.com']]), 1)

    @override_settings(
        EMAIL_BACKEND='config.email_backends.BrevoEmailBackend',
        BREVO_API_KEY='xkeysib-super-secret-admin-test',
        DEFAULT_FROM_EMAIL='jun786junaid@gmail.com',
        DEFAULT_FROM_NAME='GreenNest',
        ORDER_NOTIFICATION_EMAIL='jun786junaid@gmail.com',
    )
    def test_admin_notification_logs_safely_on_brevo_failure_without_exposing_secrets(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.json.return_value = {'code': 'unauthorized'}

        with self.assertLogs('orders.emails', level='ERROR') as captured_logs:
            with patch('config.email_backends.requests.post', return_value=mock_response):
                with self.captureOnCommitCallbacks(execute=True):
                    res = self.client.post(
                        reverse('checkout-create'),
                        {'address_id': self.address.id, 'payment_method': 'COD'},
                        format='json',
                    )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(order_number=res.data['order']['order_number'])
        self.assertIsNone(order.admin_notified_at)
        self.assertTrue(order.last_email_error)
        joined_logs = '\n'.join(captured_logs.output)
        self.assertNotIn('xkeysib-super-secret-admin-test', joined_logs)

class PaymentEndpointThrottlingTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.customer = User.objects.create_user(
            username='throttle_buyer',
            email='throttlebuyer@greennest.test',
            password='BuyerPassword123!',
            phone_number='+919876543210',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )

    def tearDown(self):
        cache.clear()
        api_settings.reload()

    def _auth(self):
        res = self.client.post(
            reverse('token_obtain_pair'),
            {'username': 'throttle_buyer', 'password': 'BuyerPassword123!'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def _apply_payment_throttle_rate(self):
        from rest_framework.throttling import SimpleRateThrottle
        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES
        self.addCleanup(self._restore_payment_throttle_rate)

    def _restore_payment_throttle_rate(self):
        from rest_framework.throttling import SimpleRateThrottle
        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES

    def test_payment_verify_endpoint_is_throttled(self):
        self._auth()
        rates = {**settings.REST_FRAMEWORK.get('DEFAULT_THROTTLE_RATES', {}), 'payment_sensitive': '2/min'}
        with override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, 'DEFAULT_THROTTLE_RATES': rates}):
            self._apply_payment_throttle_rate()
            for _ in range(2):
                res = self.client.post(
                    reverse('payment-verify'),
                    {
                        'razorpay_order_id': 'order_missing',
                        'razorpay_payment_id': 'pay_missing',
                        'razorpay_signature': 'sig_missing',
                    },
                    format='json',
                )
                # Normal app response (400/404 from service) ? not a throttle.
                self.assertNotEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

            blocked = self.client.post(
                reverse('payment-verify'),
                {
                    'razorpay_order_id': 'order_missing',
                    'razorpay_payment_id': 'pay_missing',
                    'razorpay_signature': 'sig_missing',
                },
                format='json',
            )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_payment_config_remains_accessible_without_sensitive_throttle(self):
        # Read-only config endpoint should remain usable for authenticated users.
        self._auth()
        res = self.client.get(reverse('payment-config'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('razorpay_enabled', res.data)
