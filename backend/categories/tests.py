from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from categories.models import Category
from products.models import Product


class CategoryApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.cat = Category.objects.create(name='Indoor', slug='indoor', is_active=True)
        seller = User.objects.create_user(
            username='seller_cat', email='seller_cat@test.com', password='Pass12345!',
            role=User.Role.SELLER, is_active=True, is_email_verified=True,
        )
        Product.objects.create(
            name='P1', slug='p1', description='d', category=self.cat, seller=seller,
            price=Decimal('10.00'), sku='C1', stock_quantity=1, is_active=True,
            approval_status=Product.ApprovalStatus.APPROVED,
        )
        Product.objects.create(
            name='P2', slug='p2', description='d', category=self.cat, seller=seller,
            price=Decimal('10.00'), sku='C2', stock_quantity=1, is_active=True,
            approval_status=Product.ApprovalStatus.PENDING,
        )

    def tearDown(self):
        cache.clear()

    def test_category_detail_product_count_matches_public_products_only(self):
        res = self.client.get(reverse('category-detail', kwargs={'slug': 'indoor'}))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['product_count'], 1)
