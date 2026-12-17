from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from categories.models import Category
from products.models import Product, ProductImage
from wishlist.models import WishlistItem


class WishlistPerformanceTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username='buyer_w', email='buyer_w@test.com', password='Pass12345!',
            role=User.Role.CUSTOMER, is_active=True, is_email_verified=True,
        )
        self.category = Category.objects.create(name='Indoor', slug='indoor', is_active=True)
        self.seller = User.objects.create_user(
            username='seller_w', email='seller_w@test.com', password='Pass12345!',
            role=User.Role.SELLER, is_active=True, is_email_verified=True,
        )
        for i in range(5):
            p = Product.objects.create(
                name=f'Plant {i}', slug=f'plant-w-{i}', description='d', category=self.category,
                seller=self.seller, price=Decimal('50.00'), sku=f'WW-{i}', stock_quantity=10,
                is_active=True, approval_status=Product.ApprovalStatus.APPROVED,
            )
            ProductImage.objects.create(product=p, image_url=f'https://example.com/w{i}.jpg', is_primary=True)
            WishlistItem.objects.create(user=self.user, product=p)

    def tearDown(self):
        cache.clear()

    def test_wishlist_query_count_is_bounded(self):
        self.client.force_authenticate(self.user)
        url = reverse('wishlist')
        self.client.get(url)  # warmup
        # Bounded: wishlist+product join + images prefetch + reviews prefetch (no per-row queries)
        with self.assertNumQueries(3):
            res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 5)
