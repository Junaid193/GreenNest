from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from cart.models import Cart, CartItem
from categories.models import Category
from products.models import Product, ProductImage


class CartPerformanceTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username='buyer', email='buyer@test.com', password='Pass12345!',
            role=User.Role.CUSTOMER, is_active=True, is_email_verified=True,
        )
        self.category = Category.objects.create(name='Indoor', slug='indoor', is_active=True)
        self.seller = User.objects.create_user(
            username='seller_cart', email='seller_cart@test.com', password='Pass12345!',
            role=User.Role.SELLER, is_active=True, is_email_verified=True,
        )
        cart = Cart.objects.create(user=self.user)
        for i in range(5):
            p = Product.objects.create(
                name=f'Plant {i}', slug=f'plant-c-{i}', description='d', category=self.category,
                seller=self.seller, price=Decimal('50.00'), sku=f'CC-{i}', stock_quantity=10,
                is_active=True, approval_status=Product.ApprovalStatus.APPROVED,
            )
            ProductImage.objects.create(product=p, image_url=f'https://example.com/{i}.jpg', is_primary=True)
            CartItem.objects.create(cart=cart, product=p, quantity=1)

    def tearDown(self):
        cache.clear()

    def test_cart_detail_query_count_is_bounded(self):
        self.client.force_authenticate(self.user)
        url = reverse('cart-detail')
        self.client.get(url)  # warmup
        # Bounded query shape for 5 cart items (no per-item/product N+1).
        # Count includes get_or_create + refetch/prefetches; allow small headroom.
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            res = self.client.get(url)
        # Would be much higher with per-item review/image queries (N+1). Bound tightly but not brittle.
        self.assertLessEqual(len(ctx), 6)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['total_items'], 5)
        self.assertEqual(len(res.data['items']), 5)

    def test_add_to_cart_returns_201_and_cart_payload(self):
        user = User.objects.create_user(
            username='buyer2', email='buyer2@test.com', password='Pass12345!',
            role=User.Role.CUSTOMER, is_active=True, is_email_verified=True,
        )
        product = Product.objects.create(
            name='New Plant', slug='new-plant', description='d', category=self.category,
            seller=self.seller, price=Decimal('75.00'), sku='CC-NEW', stock_quantity=3,
            is_active=True, approval_status=Product.ApprovalStatus.APPROVED,
        )
        ProductImage.objects.create(product=product, image_url='https://example.com/new.jpg', is_primary=True)

        self.client.force_authenticate(user)
        res = self.client.post(reverse('cart-add'), {'product_id': product.id, 'quantity': 2}, format='json')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('items', res.data)
        self.assertIn('total_items', res.data)
        self.assertIn('total_price', res.data)
        self.assertEqual(res.data['total_items'], 2)
        self.assertEqual(len(res.data['items']), 1)
        self.assertEqual(res.data['items'][0]['quantity'], 2)
        self.assertEqual(res.data['items'][0]['product']['id'], product.id)
