from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from cart.models import Cart, CartItem
from categories.models import Category
from products.models import Product, ProductImage


class ProductAndCategoryPerformanceTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name='Indoor', slug='indoor', is_active=True)
        self.seller = User.objects.create_user(
            username='seller_perf',
            email='seller_perf@test.com',
            password='Pass12345!',
            role=User.Role.SELLER,
            is_active=True,
            is_email_verified=True,
        )
        from sellers.models import SellerProfile
        SellerProfile.objects.create(
            user=self.seller,
            seller_name='Seller Perf',
            phone_number='9876543210',
            business_name='Perf Nursery',
            business_address='Addr',
            business_email='seller_perf@test.com',
            approval_status=SellerProfile.ApprovalStatus.APPROVED,
        )

    def tearDown(self):
        cache.clear()

    def _make_product(self, idx, **overrides):
        defaults = {
            'name': f'Plant {idx}',
            'slug': f'plant-{idx}',
            'description': 'A nice plant',
            'category': self.category,
            'seller': self.seller,
            'price': Decimal('100.00'),
            'sku': f'SKU-{idx}',
            'stock_quantity': 10,
            'is_active': True,
            'approval_status': Product.ApprovalStatus.APPROVED,
        }
        defaults.update(overrides)
        return Product.objects.create(**defaults)

    def test_category_product_count_only_counts_active_approved_products(self):
        p1 = self._make_product(1)
        self._make_product(2, approval_status=Product.ApprovalStatus.PENDING)
        self._make_product(3, is_active=False)
        # sanity
        self.assertEqual(p1.approval_status, Product.ApprovalStatus.APPROVED)

        res = self.client.get(reverse('category-list'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        row = next(item for item in res.data['results'] if item['slug'] == 'indoor')
        self.assertEqual(row['product_count'], 1)

    def test_product_list_query_count_is_bounded(self):
        for i in range(6):
            p = self._make_product(i)
            ProductImage.objects.create(product=p, image_url=f'https://example.com/{i}.jpg', is_primary=True)

        url = reverse('product-list')
        # warmup (auth/session/app caches)
        self.client.get(url)
        from django.db import connection, reset_queries
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            res = self.client.get(url)
        # Bounded: paginator count + product list + images prefetch + reviews prefetch.
        # Must NOT scale per-row (6 products would be 1+2*6=13+ in an N+1 case).
        self.assertLessEqual(len(ctx), 6, [q['sql'][:120] for q in ctx.captured_queries])
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['results']), 6)
