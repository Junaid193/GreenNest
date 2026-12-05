from decimal import Decimal
import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from addresses.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from products.models import Product
from sellers.models import SellerProfile
from .models import Order, Payment, SellerSubOrder


@override_settings(
    ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'],
    RAZORPAY_KEY_ID='rzp_test_key123',
    RAZORPAY_KEY_SECRET='rzp_test_secret456',
    RAZORPAY_WEBHOOK_SECRET='rzp_webhook_secret789',
)
class MultiSellerOrdersRazorpayReviewsTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Indoor', slug='indoor', is_active=True)

        self.customer = User.objects.create_user(
            username='buyer_one',
            email='buyer@greennest.test',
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
            full_name='Buyer One',
            phone_number='+919876543210',
            house_number='Apt 12',
            road_name='MG Road',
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

    def test_multi_seller_cod_checkout_stock_deduction_idempotency_and_cancellation(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        # Checkout preview verifies server-calculated totals (500 + 300 = 800 < 999 -> 79 delivery = 879)
        preview = self.client.get(reverse('checkout-preview'))
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        self.assertEqual(preview.data['subtotal'], '800.00')
        self.assertEqual(preview.data['delivery_charge'], '79.00')
        self.assertEqual(preview.data['total_amount'], '879.00')
        self.assertEqual(len(preview.data['vendors']), 2)

        # Place COD order with idempotency key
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

        # Duplicate checkout with same idempotency_key returns existing order without double-deducting stock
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
        self.assertEqual(Order.objects.count(), 1)

        self.product_a.refresh_from_db()
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 4)
        self.assertEqual(self.product_b.stock_quantity, 3)
        self.assertEqual(self.cart.items.count(), 0)

        # Seller isolation: Seller A only sees Seller A's suborder and cannot modify Seller B's
        self._auth_as('seller_alpha', 'SellerPassword123!')
        s_orders = self.client.get(reverse('seller-order-list'))
        self.assertEqual(s_orders.status_code, status.HTTP_200_OK)
        self.assertEqual(s_orders.data['count'], 1)
        sub_a_id = s_orders.data['results'][0]['id']
        sub_b = SellerSubOrder.objects.get(seller=self.seller_b)
        self.assertEqual(
            self.client.patch(
                reverse('seller-order-status', args=[sub_b.id]),
                {'fulfillment_status': 'PACKED'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Customer cancels order -> stock is restored
        self._auth_as('buyer_one', 'BuyerPassword123!')
        cancel_res = self.client.post(
            reverse('order-cancel', args=[order_number]),
            {'reason': 'Changed mind'},
            format='json',
        )
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_res.data['order_status'], 'CANCELLED')

        self.product_a.refresh_from_db()
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 5)
        self.assertEqual(self.product_b.stock_quantity, 4)

    def test_razorpay_order_signature_verification_idempotency_and_webhook(self):
        self._auth_as('buyer_one', 'BuyerPassword123!')

        mock_client = MagicMock()
        mock_client.order.create.return_value = {
            'id': 'order_rzp_12345',
            'amount': 87900,
            'currency': 'INR',
        }

        with patch('orders.services.razorpay.Client', return_value=mock_client):
            res = self.client.post(
                reverse('checkout-create'),
                {
                    'address_id': self.address.id,
                    'payment_method': 'RAZORPAY',
                    'idempotency_key': 'idem-rzp-1',
                },
                format='json',
            )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['razorpay']['razorpay_order_id'], 'order_rzp_12345')
        # Stock not deducted until payment verified
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 5)

        # Invalid signature rejected
        bad_verify = self.client.post(
            reverse('razorpay-verify'),
            {
                'razorpay_order_id': 'order_rzp_12345',
                'razorpay_payment_id': 'pay_rzp_999',
                'razorpay_signature': 'invalid_sig',
            },
            format='json',
        )
        self.assertEqual(bad_verify.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid signature confirms payment, deducts stock, and clears cart
        valid_sig = hmac.new(
            b'rzp_test_secret456',
            b'order_rzp_12345|pay_rzp_999',
            hashlib.sha256,
        ).hexdigest()

        ok_verify = self.client.post(
            reverse('razorpay-verify'),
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

        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 4)

        # Duplicate webhook callback for same payment is idempotent (no double stock deduction)
        webhook_body = json.dumps({
            'event': 'payment.captured',
            'payload': {'payment': {'entity': {'id': 'pay_rzp_999', 'order_id': 'order_rzp_12345'}}},
        }).encode('utf-8')
        webhook_sig = hmac.new(b'rzp_webhook_secret789', webhook_body, hashlib.sha256).hexdigest()

        self.client.credentials()
        wh_res = self.client.post(
            reverse('razorpay-webhook'),
            data=webhook_body,
            content_type='application/json',
            HTTP_X_RAZORPAY_SIGNATURE=webhook_sig,
        )
        self.assertEqual(wh_res.status_code, status.HTTP_200_OK)
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.stock_quantity, 4)

    def test_verified_purchase_reviews_and_stock_validation(self):
        # Non-buyer cannot review product
        self._auth_as('non_buyer', 'BuyerPassword123!')
        no_review = self.client.post(
            reverse('product-reviews', args=[self.product_a.id]),
            {'rating': 5, 'comment': 'Fake review'},
            format='json',
        )
        self.assertEqual(no_review.status_code, status.HTTP_403_FORBIDDEN)

        # Buyer places COD order
        self._auth_as('buyer_one', 'BuyerPassword123!')
        self.client.post(
            reverse('checkout-create'),
            {'address_id': self.address.id, 'payment_method': 'COD'},
            format='json',
        )

        # Verified buyer can review product & store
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

        # Public product detail includes average_rating & review_count
        self.client.credentials()
        detail_res = self.client.get(reverse('product-detail', args=[self.product_a.slug]))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data['average_rating'], 5.0)
        self.assertEqual(detail_res.data['review_count'], 1)
