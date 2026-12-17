import re
from unittest.mock import patch

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from accounts.services import EmailDeliveryError
from categories.models import Category
from orders.models import Order, OrderItem, SellerSubOrder
from products.models import Product, ProductImage
from .models import SellerNotice, SellerProfile

VALID_PNG_BYTES = (
    b'\x89PNG\r\n\x1a\n'
    b'\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
    b'\x00\x00\x00\x0cIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82'
)


def _extract_otp(message) -> str:
    match = re.search(r'\b(\d{6})\b', message.body)
    assert match is not None
    return match.group(1)


@override_settings(
    ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'],
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    CLOUDINARY_CLOUD_NAME='demo-cloud',
    CLOUDINARY_API_KEY='demo-key',
    CLOUDINARY_API_SECRET='demo-secret',
)
class MultiVendorSellerAndAdminTests(APITestCase):
    def setUp(self):
        from django.core.cache import cache
        from rest_framework.settings import api_settings
        from rest_framework.throttling import SimpleRateThrottle
        cache.clear()
        # Functional tests exercise auth endpoints many times; keep Batch A
        # throttling enabled but use generous limits and a clean cache so tests
        # remain isolated and deterministic.
        self._throttle_rates_backup = dict(getattr(SimpleRateThrottle, 'THROTTLE_RATES', {}) or {})
        drf = dict(getattr(settings, 'REST_FRAMEWORK', {}) or {})
        drf['DEFAULT_THROTTLE_RATES'] = {
            **(drf.get('DEFAULT_THROTTLE_RATES') or {}),
            'auth_login': '1000/min',
            'auth_register': '1000/min',
            'auth_otp_verify': '1000/min',
            'auth_otp_resend': '1000/min',
            'seller_onboarding': '1000/min',
            'payment_sensitive': '1000/min',
        }
        self._drf_override = override_settings(REST_FRAMEWORK=drf)
        self._drf_override.enable()
        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES

        self.category = Category.objects.create(
            name='Indoor Plants',
            slug='indoor-plants',
            is_active=True,
        )
        self.admin = User.objects.create_user(
            username='admin_user',
            email='admin@greennest.test',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
            is_active=True,
            is_email_verified=True,
            is_staff=True,
        )
        self.customer = User.objects.create_user(
            username='customer_user',
            email='customer@greennest.test',
            password='CustomerPassword123!',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=True,
        )

        self.seller_register_url = reverse('seller-register')
        self.verify_email_url = reverse('verify-email')
        self.login_url = reverse('token_obtain_pair')
        self.seller_dashboard_url = reverse('seller-dashboard')
        self.seller_products_url = reverse('seller-product-list')
        self.admin_sellers_url = reverse('admin-seller-list')
        self.admin_products_url = reverse('admin-product-list')
        self.public_products_url = reverse('product-list')

    def tearDown(self):
        from rest_framework.settings import api_settings
        from rest_framework.throttling import SimpleRateThrottle
        self._drf_override.disable()
        api_settings.reload()
        SimpleRateThrottle.THROTTLE_RATES = self._throttle_rates_backup

    def _auth_as(self, username: str, password: str):
        res = self.client.post(
            self.login_url,
            {'username': username, 'password': password},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return res.data

    def _register_and_verify_seller(self, suffix: str = '1'):
        # Ensure legacy unauthenticated seller registration flow (creates a new
        # seller account) regardless of any prior auth state in the test.
        self.client.credentials()
        digit_suffix = ''.join(str(ord(ch) % 10) for ch in suffix).ljust(2, '0')[:4]
        payload = {
            'username': f'nursery_seller_{suffix}',
            'seller_name': f'Seller {suffix}',
            'email': f'seller{suffix}@greennest.test',
            'phone_number': f'+91987650{digit_suffix}'.ljust(13, '0')[:13],
            'password': 'SellerPassword123!',
            'business_name': f'Verdant Nursery {suffix}',
            'business_description': 'Healthy organic houseplants.',
            'business_address': '42 Garden Lane, Bengaluru',
        }
        reg_res = self.client.post(self.seller_register_url, payload, format='json')
        self.assertEqual(reg_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reg_res.data['approval_status'], 'PENDING')

        # Unverified seller cannot log in
        unverified_login = self.client.post(
            self.login_url,
            {'username': payload['username'], 'password': payload['password']},
            format='json',
        )
        self.assertEqual(unverified_login.status_code, status.HTTP_401_UNAUTHORIZED)

        otp = _extract_otp(mail.outbox[-1])
        verify_res = self.client.post(
            self.verify_email_url,
            {'email': payload['email'], 'otp': otp},
            format='json',
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)

        user = User.objects.get(username=payload['username'])
        self.assertEqual(user.role, User.Role.SELLER)
        self.assertTrue(user.is_active)
        return user, payload['password']

    def _create_direct_seller(
        self,
        username,
        business_name,
        approval_status=SellerProfile.ApprovalStatus.APPROVED,
    ):
        password = 'SellerPassword123!'
        user = User.objects.create_user(
            username=username,
            email=f'{username}@greennest.test',
            password=password,
            role=User.Role.SELLER,
            is_active=True,
            is_email_verified=True,
        )
        profile = SellerProfile.objects.create(
            user=user,
            seller_name=f'{username} Owner',
            phone_number='+919876543210',
            business_name=business_name,
            business_address='12 Garden Road, Bengaluru',
            business_email=f'{username}@greennest.test',
            approval_status=approval_status,
        )
        return user, profile, password

    def test_permissions_block_customers_and_unapproved_sellers(self):
        seller_user, seller_pw = self._register_and_verify_seller('1')

        # Customer cannot access seller or admin endpoints
        self._auth_as('customer_user', 'CustomerPassword123!')
        self.assertEqual(self.client.get(self.seller_dashboard_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.admin_sellers_url).status_code, status.HTTP_403_FORBIDDEN)

        # Pending seller can view dashboard & profile, cannot access admin or create products
        self._auth_as(seller_user.username, seller_pw)
        dash_res = self.client.get(self.seller_dashboard_url)
        self.assertEqual(dash_res.status_code, status.HTTP_200_OK)
        self.assertEqual(dash_res.data['profile']['approval_status'], 'PENDING')
        self.assertEqual(self.client.get(self.admin_sellers_url).status_code, status.HTTP_403_FORBIDDEN)

        create_res = self.client.post(
            self.seller_products_url,
            {
                'name': 'Monstera Deliciosa',
                'description': 'Lush split-leaf indoor plant.',
                'category': self.category.id,
                'price': '799.00',
                'sku': 'SKU-MON-01',
                'stock_quantity': 10,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_full_seller_approval_product_lifecycle_and_ownership_isolation(self):
        seller_a, pw_a = self._register_and_verify_seller('a')
        seller_b, pw_b = self._register_and_verify_seller('b')

        # Admin approves Seller A and Seller B (and rejects then approves Seller A check)
        self._auth_as('admin_user', 'AdminPassword123!')
        profile_a = SellerProfile.objects.get(user=seller_a)
        profile_b = SellerProfile.objects.get(user=seller_b)

        reject_res = self.client.patch(
            reverse('admin-seller-status', args=[profile_a.id]),
            {'approval_status': 'REJECTED', 'rejection_reason': 'Incomplete address'},
            format='json',
        )
        self.assertEqual(reject_res.status_code, status.HTTP_200_OK)
        self.assertEqual(reject_res.data['approval_status'], 'REJECTED')

        for prof in (profile_a, profile_b):
            approve_res = self.client.patch(
                reverse('admin-seller-status', args=[prof.id]),
                {'approval_status': 'APPROVED'},
                format='json',
            )
            self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
            self.assertEqual(approve_res.data['approval_status'], 'APPROVED')

        # Seller A creates a product -> starts PENDING and hidden from public storefront
        self._auth_as(seller_a.username, pw_a)
        prod_res = self.client.post(
            self.seller_products_url,
            {
                'name': 'Peace Lily',
                'scientific_name': 'Spathiphyllum',
                'description': 'Air-purifying white bloom indoor plant.',
                'category': self.category.id,
                'price': '650.00',
                'discount_price': '549.00',
                'sku': 'SKU-LILY-101',
                'stock_quantity': 15,
                'sunlight': 'INDIRECT',
                'watering_frequency': 'Twice a week',
                'height': '35 cm',
                'pot_size': '6 inch',
                'suitability': 'INDOOR',
                'pet_safe': False,
            },
            format='json',
        )
        self.assertEqual(prod_res.status_code, status.HTTP_201_CREATED)
        product_id = prod_res.data['id']
        self.assertEqual(prod_res.data['approval_status'], 'PENDING')

        # Public catalog hides PENDING product
        self.client.credentials()
        public_res = self.client.get(self.public_products_url)
        self.assertEqual(public_res.status_code, status.HTTP_200_OK)
        self.assertEqual(public_res.data['count'], 0)

        # Seller B cannot access or edit Seller A's product
        self._auth_as(seller_b.username, pw_b)
        detail_url = reverse('seller-product-detail', args=[product_id])
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(detail_url, {'stock_quantity': 99}, format='json').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_404_NOT_FOUND)

        # Seller A updates inventory and edits own product
        self._auth_as(seller_a.username, pw_a)
        patch_res = self.client.patch(detail_url, {'stock_quantity': 22}, format='json')
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data['stock_quantity'], 22)

        # Admin approves product -> visible on public storefront
        self._auth_as('admin_user', 'AdminPassword123!')
        approve_prod = self.client.patch(
            reverse('admin-product-status', args=[product_id]),
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(approve_prod.status_code, status.HTTP_200_OK)

        self.client.credentials()
        public_after = self.client.get(self.public_products_url)
        self.assertEqual(public_after.data['count'], 1)
        self.assertEqual(public_after.data['results'][0]['name'], 'Peace Lily')

        # Admin suspends Seller A -> product automatically hidden from public storefront
        self._auth_as('admin_user', 'AdminPassword123!')
        self.client.patch(
            reverse('admin-seller-status', args=[profile_a.id]),
            {'approval_status': 'SUSPENDED', 'rejection_reason': 'Policy review'},
            format='json',
        )
        self.client.credentials()
        public_suspended = self.client.get(self.public_products_url)
        self.assertEqual(public_suspended.data['count'], 0)

    def test_cloudinary_multi_image_upload_validation_primary_and_delete(self):
        seller_user, seller_pw = self._register_and_verify_seller('img')
        profile = SellerProfile.objects.get(user=seller_user)
        profile.approval_status = SellerProfile.ApprovalStatus.APPROVED
        profile.save(update_fields=['approval_status'])

        product = Product.objects.create(
            seller=seller_user,
            name='Boston Fern',
            slug='boston-fern',
            description='Feathery green fronds.',
            category=self.category,
            price='499.00',
            sku='SKU-FERN-1',
            stock_quantity=8,
            approval_status=Product.ApprovalStatus.APPROVED,
        )

        self._auth_as(seller_user.username, seller_pw)
        upload_url = reverse('seller-product-image-upload', args=[product.id])

        # Reject invalid/spoofed file extension or content
        bad_file = SimpleUploadedFile('malware.txt', b'not an image', content_type='text/plain')
        bad_res = self.client.post(upload_url, {'images': [bad_file]}, format='multipart')
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        spoofed_png = SimpleUploadedFile('fake.png', b'plain-text-not-png', content_type='image/png')
        spoof_res = self.client.post(upload_url, {'images': [spoofed_png]}, format='multipart')
        self.assertEqual(spoof_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid multi-image upload via mocked Cloudinary SDK
        img1 = SimpleUploadedFile('fern1.png', VALID_PNG_BYTES, content_type='image/png')
        img2 = SimpleUploadedFile('fern2.png', VALID_PNG_BYTES, content_type='image/png')

        mock_responses = [
            {
                'secure_url': 'https://res.cloudinary.com/demo-cloud/image/upload/v1/fern1.png',
                'public_id': 'greennest/products/fern1',
                'width': 800,
                'height': 800,
                'format': 'png',
                'bytes': 12345,
            },
            {
                'secure_url': 'https://res.cloudinary.com/demo-cloud/image/upload/v1/fern2.png',
                'public_id': 'greennest/products/fern2',
                'width': 800,
                'height': 800,
                'format': 'png',
                'bytes': 23456,
            },
        ]

        with patch('sellers.cloudinary_service.cloudinary.uploader.upload', side_effect=mock_responses):
            up_res = self.client.post(
                upload_url,
                {'images': [img1, img2]},
                format='multipart',
            )

        self.assertEqual(up_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(up_res.data['images']), 2)
        self.assertEqual(
            up_res.data['primary_image_url'],
            'https://res.cloudinary.com/demo-cloud/image/upload/v1/fern1.png',
        )

        # Switch primary image to the second uploaded image
        second_img_id = up_res.data['images'][1]['id']
        primary_url = reverse('seller-product-image-primary', args=[product.id, second_img_id])
        prim_res = self.client.patch(primary_url)
        self.assertEqual(prim_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            prim_res.data['primary_image_url'],
            'https://res.cloudinary.com/demo-cloud/image/upload/v1/fern2.png',
        )

        # Delete second image -> primary promotes remaining image & calls Cloudinary destroy
        del_url = reverse('seller-product-image-delete', args=[product.id, second_img_id])
        with patch('sellers.cloudinary_service.cloudinary.uploader.destroy') as mock_destroy:
            del_res = self.client.delete(del_url)
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        mock_destroy.assert_called_once_with('greennest/products/fern2', resource_type='image')
        self.assertEqual(ProductImage.objects.filter(product=product).count(), 1)
        product.refresh_from_db()
        self.assertEqual(
            product.image_url,
            'https://res.cloudinary.com/demo-cloud/image/upload/v1/fern1.png',
        )

    def test_draft_duplicate_reorder_logo_store_and_admin_user_status(self):
        seller_user, seller_pw = self._register_and_verify_seller('pro')
        profile = SellerProfile.objects.get(user=seller_user)
        profile.approval_status = SellerProfile.ApprovalStatus.APPROVED
        profile.city = 'Bengaluru'
        profile.state = 'Karnataka'
        profile.save()

        self._auth_as(seller_user.username, seller_pw)

        # Upload store logo
        logo_file = SimpleUploadedFile('logo.png', VALID_PNG_BYTES, content_type='image/png')
        with patch(
            'sellers.cloudinary_service.cloudinary.uploader.upload',
            return_value={
                'secure_url': 'https://res.cloudinary.com/demo-cloud/image/upload/v1/logo.png',
                'public_id': 'greennest/stores/logo',
                'width': 200,
                'height': 200,
                'format': 'png',
                'bytes': 5000,
            },
        ):
            logo_res = self.client.post(
                reverse('seller-logo-upload'),
                {'logo': logo_file},
                format='multipart',
            )
        self.assertEqual(logo_res.status_code, status.HTTP_200_OK)
        self.assertIn('logo.png', logo_res.data['logo_url'])

        # Create product as DRAFT with seller-only cost_price
        draft_res = self.client.post(
            self.seller_products_url,
            {
                'name': 'Fiddle Leaf Fig',
                'short_description': 'Statement indoor tree.',
                'description': 'Tall glossy leaves for bright rooms.',
                'category': self.category.id,
                'price': '1200.00',
                'discount_price': '900.00',
                'cost_price': '450.00',
                'sku': 'SKU-FIG-1',
                'stock_quantity': 4,
                'low_stock_threshold': 5,
                'plant_type': 'Ficus lyrata',
                'difficulty_level': 'MODERATE',
                'weight_grams': 1800,
                'submit_for_approval': False,
            },
            format='json',
        )
        self.assertEqual(draft_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(draft_res.data['approval_status'], 'DRAFT')
        self.assertEqual(draft_res.data['discount_percentage'], 25)
        self.assertEqual(draft_res.data['stock_status'], 'LOW_STOCK')
        product_id = draft_res.data['id']

        # Duplicate product creates DRAFT copy
        dup_res = self.client.post(reverse('seller-product-duplicate', args=[product_id]))
        self.assertEqual(dup_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(dup_res.data['approval_status'], 'DRAFT')
        self.assertNotEqual(dup_res.data['sku'], 'SKU-FIG-1')

        # Submit original draft for admin approval
        sub_res = self.client.patch(reverse('seller-product-submit', args=[product_id]))
        self.assertEqual(sub_res.status_code, status.HTTP_200_OK)
        self.assertEqual(sub_res.data['approval_status'], 'PENDING')

        # Upload 2 images, update alt_text, and reorder
        img1 = SimpleUploadedFile('fig1.png', VALID_PNG_BYTES, content_type='image/png')
        img2 = SimpleUploadedFile('fig2.png', VALID_PNG_BYTES, content_type='image/png')
        with patch(
            'sellers.cloudinary_service.cloudinary.uploader.upload',
            side_effect=[
                {'secure_url': 'https://res.cloudinary.com/demo/1.png', 'public_id': 'p1'},
                {'secure_url': 'https://res.cloudinary.com/demo/2.png', 'public_id': 'p2'},
            ],
        ):
            up_res = self.client.post(
                reverse('seller-product-image-upload', args=[product_id]),
                {'images': [img1, img2]},
                format='multipart',
            )
        self.assertEqual(up_res.status_code, status.HTTP_201_CREATED)
        id1, id2 = up_res.data['images'][0]['id'], up_res.data['images'][1]['id']

        alt_res = self.client.patch(
            reverse('seller-product-image-delete', args=[product_id, id1]),
            {'alt_text': 'Front foliage view'},
            format='json',
        )
        self.assertEqual(alt_res.status_code, status.HTTP_200_OK)
        self.assertEqual(alt_res.data['images'][0]['alt_text'], 'Front foliage view')

        reorder_res = self.client.patch(
            reverse('seller-product-image-reorder', args=[product_id]),
            {'image_ids': [id2, id1]},
            format='json',
        )
        self.assertEqual(reorder_res.status_code, status.HTTP_200_OK)
        self.assertEqual([img['id'] for img in reorder_res.data['images']], [id2, id1])

        # Admin approves product and checks customer deactivation endpoint
        self._auth_as('admin_user', 'AdminPassword123!')
        self.client.patch(
            reverse('admin-product-status', args=[product_id]),
            {'approval_status': 'APPROVED'},
            format='json',
        )

        deact_res = self.client.patch(
            reverse('admin-user-status', args=[self.customer.id]),
            {'is_active': False},
            format='json',
        )
        self.assertEqual(deact_res.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_res.data['is_active'])

        # Public store page shows store + approved product WITHOUT exposing cost_price
        self.client.credentials()
        store_res = self.client.get(reverse('public-seller-store', args=[profile.business_slug]))
        self.assertEqual(store_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(store_res.data['products']), 1)
        self.assertNotIn('cost_price', store_res.data['products'][0])

    def test_non_admin_cannot_review_sellers_or_moderate_products(self):
        seller_user, seller_pw = self._register_and_verify_seller('perm')
        profile = SellerProfile.objects.get(user=seller_user)
        product = Product.objects.create(
            seller=seller_user,
            name='Snake Plant',
            slug='snake-plant',
            description='Architectural upright leaves.',
            category=self.category,
            price='399.00',
            sku='SKU-SNAKE-1',
            stock_quantity=5,
            approval_status=Product.ApprovalStatus.PENDING,
        )
        seller_status_url = reverse('admin-seller-status', args=[profile.id])
        product_status_url = reverse('admin-product-status', args=[product.id])

        # Customers cannot moderate sellers or product listings.
        self._auth_as('customer_user', 'CustomerPassword123!')
        self.assertEqual(
            self.client.patch(
                seller_status_url,
                {'approval_status': 'APPROVED'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                product_status_url,
                {'approval_status': 'APPROVED'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Pending sellers cannot promote themselves or approve their own products.
        self._auth_as(seller_user.username, seller_pw)
        self.assertEqual(
            self.client.patch(
                seller_status_url,
                {'approval_status': 'APPROVED'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                product_status_url,
                {'approval_status': 'APPROVED'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        profile.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.PENDING)
        self.assertEqual(product.approval_status, Product.ApprovalStatus.PENDING)

    def test_rejection_metadata_blocks_seller_and_approval_clears_reason(self):
        seller_user, seller_pw = self._register_and_verify_seller('review')
        profile = SellerProfile.objects.get(user=seller_user)

        self._auth_as('admin_user', 'AdminPassword123!')
        reject_res = self.client.patch(
            reverse('admin-seller-status', args=[profile.id]),
            {'approval_status': 'REJECTED', 'rejection_reason': 'Address proof missing'},
            format='json',
        )
        self.assertEqual(reject_res.status_code, status.HTTP_200_OK)
        self.assertEqual(reject_res.data['approval_status'], 'REJECTED')
        self.assertEqual(reject_res.data['rejection_reason'], 'Address proof missing')
        profile.refresh_from_db()
        self.assertEqual(profile.reviewed_by_id, self.admin.id)
        self.assertIsNotNone(profile.reviewed_at)

        # A rejected seller can read the dashboard status but cannot publish or self-approve.
        self._auth_as(seller_user.username, seller_pw)
        dash_res = self.client.get(self.seller_dashboard_url)
        self.assertEqual(dash_res.status_code, status.HTTP_200_OK)
        self.assertEqual(dash_res.data['profile']['approval_status'], 'REJECTED')
        self.assertEqual(dash_res.data['profile']['rejection_reason'], 'Address proof missing')

        self_approve_res = self.client.patch(
            reverse('seller-profile'),
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(self_approve_res.status_code, status.HTTP_403_FORBIDDEN)
        profile.refresh_from_db()
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.REJECTED)

        blocked_create = self.client.post(
            self.seller_products_url,
            {
                'name': 'Areca Palm',
                'description': 'Feathery indoor palm.',
                'category': self.category.id,
                'price': '450.00',
                'sku': 'SKU-ARECA-1',
                'stock_quantity': 3,
            },
            format='json',
        )
        self.assertEqual(blocked_create.status_code, status.HTTP_403_FORBIDDEN)

        # Approval clears the rejection note and unlocks publishing.
        self._auth_as('admin_user', 'AdminPassword123!')
        approve_res = self.client.patch(
            reverse('admin-seller-status', args=[profile.id]),
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_res.data['approval_status'], 'APPROVED')
        self.assertEqual(approve_res.data['rejection_reason'], '')

        self._auth_as(seller_user.username, seller_pw)
        allowed_create = self.client.post(
            self.seller_products_url,
            {
                'name': 'Areca Palm',
                'description': 'Feathery indoor palm.',
                'category': self.category.id,
                'price': '450.00',
                'sku': 'SKU-ARECA-1',
                'stock_quantity': 3,
            },
            format='json',
        )
        self.assertEqual(allowed_create.status_code, status.HTTP_201_CREATED)

    def test_role_and_moderation_fields_are_read_only_in_payloads(self):
        # A customer cannot self-assign the ADMIN role or Django staff flags.
        self._auth_as('customer_user', 'CustomerPassword123!')
        profile_res = self.client.patch(
            reverse('profile'),
            {
                'phone_number': '+919876543210',
                'role': 'ADMIN',
                'is_admin': True,
                'is_email_verified': True,
            },
            format='json',
        )
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.CUSTOMER)
        self.assertFalse(self.customer.is_staff)
        self.assertFalse(self.customer.is_superuser)
        self.assertEqual(profile_res.data['role'], User.Role.CUSTOMER)
        self.assertFalse(profile_res.data['is_admin'])

        # An approved seller cannot force approval, featured status, or ownership via product input.
        seller_user, seller_pw = self._register_and_verify_seller('flags')
        profile = SellerProfile.objects.get(user=seller_user)
        profile.approval_status = SellerProfile.ApprovalStatus.APPROVED
        profile.save(update_fields=['approval_status'])

        self._auth_as(seller_user.username, seller_pw)
        product_res = self.client.post(
            self.seller_products_url,
            {
                'name': 'Calathea Orbifolia',
                'description': 'Patterned prayer plant.',
                'category': self.category.id,
                'price': '520.00',
                'sku': 'SKU-CAL-1',
                'stock_quantity': 6,
                'approval_status': 'APPROVED',
                'is_featured': True,
                'seller': self.customer.id,
                'submit_for_approval': True,
            },
            format='json',
        )
        self.assertEqual(product_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(product_res.data['approval_status'], 'PENDING')
        self.assertFalse(product_res.data['is_featured'])
        product = Product.objects.get(pk=product_res.data['id'])
        self.assertEqual(product.seller_id, seller_user.id)

    def test_seller_order_isolation_and_admin_order_management(self):
        seller_a, pw_a = self._register_and_verify_seller('ordera')
        seller_b, pw_b = self._register_and_verify_seller('orderb')
        for seller_user in (seller_a, seller_b):
            profile = SellerProfile.objects.get(user=seller_user)
            profile.approval_status = SellerProfile.ApprovalStatus.APPROVED
            profile.save(update_fields=['approval_status'])

        product_a = Product.objects.create(
            seller=seller_a,
            name='Rubber Plant',
            slug='rubber-plant',
            description='Glossy dark leaves.',
            category=self.category,
            price='500.00',
            sku='SKU-RUBBER-1',
            stock_quantity=10,
            approval_status=Product.ApprovalStatus.APPROVED,
        )
        Product.objects.create(
            seller=seller_b,
            name='ZZ Plant',
            slug='zz-plant',
            description='Hardy low-light plant.',
            category=self.category,
            price='500.00',
            sku='SKU-ZZ-1',
            stock_quantity=10,
            approval_status=Product.ApprovalStatus.APPROVED,
        )

        order = Order.objects.create(
            user=self.customer,
            order_number='ORD-ISO-0001',
            shipping_full_name='Customer User',
            shipping_phone_number='+919876543210',
            shipping_house_number='12',
            shipping_road_name='Green Lane',
            shipping_city='Bengaluru',
            shipping_state='Karnataka',
            shipping_pincode='560001',
            subtotal='500.00',
            total_amount='500.00',
            payment_method=Order.PaymentMethod.COD,
            payment_status=Order.PaymentStatus.PENDING,
            order_status=Order.OrderStatus.CONFIRMED,
        )
        suborder_a = SellerSubOrder.objects.create(
            order=order,
            seller=seller_a,
            seller_store_name='Verdant Nursery ordera',
            suborder_number='SUB-ISO-0001',
            subtotal='500.00',
            total_amount='500.00',
        )
        OrderItem.objects.create(
            order=order,
            suborder=suborder_a,
            product=product_a,
            seller=seller_a,
            product_name=product_a.name,
            product_sku=product_a.sku,
            unit_price='500.00',
            quantity=1,
            line_total='500.00',
        )

        # Seller B sees no orders and cannot mutate Seller A's suborder.
        self._auth_as(seller_b.username, pw_b)
        list_b = self.client.get(reverse('seller-order-list'))
        self.assertEqual(list_b.status_code, status.HTTP_200_OK)
        self.assertEqual(list_b.data['count'], 0)
        self.assertEqual(
            self.client.patch(
                reverse('seller-order-status', args=[suborder_a.id]),
                {'fulfillment_status': 'PACKED'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Seller A sees and updates only its own suborder.
        self._auth_as(seller_a.username, pw_a)
        list_a = self.client.get(reverse('seller-order-list'))
        self.assertEqual(list_a.status_code, status.HTTP_200_OK)
        self.assertEqual(list_a.data['count'], 1)
        self.assertEqual(list_a.data['results'][0]['suborder_number'], 'SUB-ISO-0001')
        patch_a = self.client.patch(
            reverse('seller-order-status', args=[suborder_a.id]),
            {'fulfillment_status': 'PACKED'},
            format='json',
        )
        self.assertEqual(patch_a.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_a.data['fulfillment_status'], 'PACKED')

        # A customer cannot read seller suborders.
        self._auth_as('customer_user', 'CustomerPassword123!')
        self.assertEqual(
            self.client.get(reverse('seller-order-list')).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Superadmin can list and manage every marketplace order.
        self._auth_as('admin_user', 'AdminPassword123!')
        admin_orders = self.client.get(reverse('admin-order-list'))
        self.assertEqual(admin_orders.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_orders.data['count'], 1)
        admin_patch = self.client.patch(
            reverse('admin-order-status', args=[order.id]),
            {'order_status': 'PROCESSING'},
            format='json',
        )
        self.assertEqual(admin_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_patch.data['order_status'], 'PROCESSING')
        overview_res = self.client.get(reverse('admin-overview'))
        self.assertEqual(overview_res.status_code, status.HTTP_200_OK)
        self.assertEqual(overview_res.data['orders_count'], 1)

    def test_authenticated_customer_can_apply_as_seller_using_existing_account(self):
        self._auth_as('customer_user', 'CustomerPassword123!')
        payload = {
            'seller_name': 'Customer Turned Seller',
            'phone_number': '+919876543210',
            'business_name': 'Customer Nursery',
            'business_description': 'Plants from a customer account.',
            'business_address': '10 Garden Road',
            'city': 'Pune',
            'state': 'MH',
            'pincode': '411001',
            # Attempt to spoof identity/email - backend must ignore.
            'email': 'attacker@evil.test',
            'username': 'hijacked',
            'password': 'ShouldNotBeUsed123!',
        }
        res = self.client.post(self.seller_register_url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertFalse(res.data.get('requires_verification'))
        self.assertEqual(res.data['approval_status'], 'PENDING')

        # No duplicate/new user created; existing account reused.
        self.assertEqual(User.objects.filter(email__iexact='customer@greennest.test').count(), 1)
        self.assertFalse(User.objects.filter(username='hijacked').exists())
        customer = User.objects.get(username='customer_user')
        self.assertEqual(customer.email, 'customer@greennest.test')
        self.assertTrue(customer.is_active)
        self.assertTrue(customer.is_email_verified)
        self.assertEqual(customer.role, User.Role.SELLER)
        self.assertTrue(hasattr(customer, 'seller_profile'))
        self.assertEqual(customer.seller_profile.business_name, 'Customer Nursery')
        self.assertEqual(customer.seller_profile.approval_status, SellerProfile.ApprovalStatus.PENDING)

    def test_duplicate_seller_application_prevented_for_same_user(self):
        self._auth_as('customer_user', 'CustomerPassword123!')
        payload = {
            'seller_name': 'Customer Turned Seller',
            'phone_number': '+919876543210',
            'business_name': 'Customer Nursery',
            'business_address': '10 Garden Road',
        }
        first = self.client.post(self.seller_register_url, payload, format='json')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        second = self.client.post(self.seller_register_url, {**payload, 'business_name': 'Another'}, format='json')
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(SellerProfile.objects.filter(user__username='customer_user').count(), 1)

    def test_existing_customer_seller_application_requires_verified_email_and_cannot_spoof_other_user(self):
        # Unverified logged-in customer cannot apply.
        unverified = User.objects.create_user(
            username='unverified_customer',
            email='unverified@greennest.test',
            password='CustomerPassword123!',
            role=User.Role.CUSTOMER,
            is_active=True,
            is_email_verified=False,
        )
        self._auth_as('unverified_customer', 'CustomerPassword123!')
        res = self.client.post(
            self.seller_register_url,
            {
                'seller_name': 'Name',
                'phone_number': '+919876543210',
                'business_name': 'Biz',
                'business_address': 'Addr',
                'email': 'someoneelse@greennest.test',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        unverified.refresh_from_db()
        self.assertFalse(hasattr(unverified, 'seller_profile'))
        self.assertEqual(unverified.role, User.Role.CUSTOMER)

    def test_admin_approval_grants_seller_access_for_existing_customer_application(self):
        # Existing verified customer applies.
        self._auth_as('customer_user', 'CustomerPassword123!')
        apply_res = self.client.post(
            self.seller_register_url,
            {
                'seller_name': 'Customer Turned Seller',
                'phone_number': '+919876543210',
                'business_name': 'Customer Nursery',
                'business_address': '10 Garden Road',
            },
            format='json',
        )
        self.assertEqual(apply_res.status_code, status.HTTP_201_CREATED)

        customer = User.objects.get(username='customer_user')
        profile = customer.seller_profile
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.PENDING)

        # Admin approves the same account.
        self._auth_as('admin_user', 'AdminPassword123!')
        approve_res = self.client.patch(
            reverse('admin-seller-status', args=[profile.id]),
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)

        customer.refresh_from_db()
        profile.refresh_from_db()
        self.assertEqual(customer.role, User.Role.SELLER)
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.APPROVED)

        # Same user can now use seller dashboard.
        self._auth_as('customer_user', 'CustomerPassword123!')
        dash = self.client.get(self.seller_dashboard_url)
        self.assertEqual(dash.status_code, status.HTTP_200_OK)

    def test_superadmin_product_crud_platform_seller_products_and_images(self):
        seller_user, _ = self._register_and_verify_seller('adminprod')
        profile = SellerProfile.objects.get(user=seller_user)
        profile.approval_status = SellerProfile.ApprovalStatus.APPROVED
        profile.save(update_fields=['approval_status'])

        self._auth_as('admin_user', 'AdminPassword123!')

        create_payload = {
            'name': 'Admin Monstera Deliciosa',
            'description': 'A lush, easy-care statement plant.',
            'short_description': 'Lush premium monstera.',
            'scientific_name': 'Monstera deliciosa',
            'category': self.category.id,
            'price': '899.00',
            'discount_price': '799.00',
            'cost_price': '350.00',
            'tax_rate': '5.00',
            'sku': 'ADMIN-MONSTERA-001',
            'stock_quantity': 12,
            'sunlight': 'INDIRECT',
            'suitability': 'INDOOR',
            'difficulty_level': 'EASY',
            'is_active': True,
            'is_featured': False,
        }
        create_res = self.client.post(
            reverse('admin-product-list'),
            create_payload,
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        product = Product.objects.get(sku='ADMIN-MONSTERA-001')
        self.assertIsNone(product.seller)
        self.assertEqual(product.slug, 'admin-monstera-deliciosa')
        self.assertEqual(product.approval_status, Product.ApprovalStatus.APPROVED)
        self.assertEqual(create_res.data['seller_store_name'], 'GreenNest Nursery')

        detail_url = reverse('admin-product-detail', args=[product.id])
        detail_res = self.client.get(detail_url)
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data['id'], product.id)
        self.assertEqual(detail_res.data['images'], [])

        update_res = self.client.patch(
            detail_url,
            {'price': '849.00', 'stock_quantity': 20, 'is_featured': True},
            format='json',
        )
        self.assertEqual(update_res.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(str(product.price), '849.00')
        self.assertEqual(product.stock_quantity, 20)
        self.assertTrue(product.is_featured)

        deactivate_res = self.client.patch(
            reverse('admin-product-status', args=[product.id]),
            {'is_active': False},
            format='json',
        )
        self.assertEqual(deactivate_res.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

        # Admin can assign an approved seller without duplicating/altering roles.
        seller_payload = dict(create_payload)
        seller_payload.update({
            'name': 'Seller Owned Pothos',
            'sku': 'ADMIN-POTHOS-001',
            'seller': seller_user.id,
        })
        seller_product_res = self.client.post(
            reverse('admin-product-list'),
            seller_payload,
            format='json',
        )
        self.assertEqual(seller_product_res.status_code, status.HTTP_201_CREATED)
        seller_product = Product.objects.get(sku='ADMIN-POTHOS-001')
        self.assertEqual(seller_product.seller_id, seller_user.id)
        self.assertEqual(seller_user.role, User.Role.SELLER)

        invalid_seller_payload = dict(create_payload)
        invalid_seller_payload.update({
            'name': 'Invalid Owner Plant',
            'sku': 'ADMIN-INVALID-001',
            'seller': self.customer.id,
        })
        invalid_res = self.client.post(
            reverse('admin-product-list'),
            invalid_seller_payload,
            format='json',
        )
        self.assertEqual(invalid_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('seller', invalid_res.data)

        # Multiple images use the existing Cloudinary/ProductImage workflow.
        img1 = SimpleUploadedFile('admin1.png', VALID_PNG_BYTES, content_type='image/png')
        img2 = SimpleUploadedFile('admin2.png', VALID_PNG_BYTES, content_type='image/png')
        mock_responses = [
            {
                'secure_url': 'https://res.cloudinary.com/demo-cloud/image/upload/v1/admin1.png',
                'public_id': 'greennest/products/admin1',
                'width': 800,
                'height': 800,
                'format': 'png',
                'bytes': 12345,
            },
            {
                'secure_url': 'https://res.cloudinary.com/demo-cloud/image/upload/v1/admin2.png',
                'public_id': 'greennest/products/admin2',
                'width': 800,
                'height': 800,
                'format': 'png',
                'bytes': 23456,
            },
        ]
        with patch(
            'sellers.cloudinary_service.cloudinary.uploader.upload',
            side_effect=mock_responses,
        ):
            upload_res = self.client.post(
                reverse('admin-product-image-upload', args=[product.id]),
                {'images': [img1, img2]},
                format='multipart',
            )
        self.assertEqual(upload_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(upload_res.data['images']), 2)
        product.refresh_from_db()
        self.assertEqual(
            product.image_url,
            'https://res.cloudinary.com/demo-cloud/image/upload/v1/admin1.png',
        )

        second_image_id = upload_res.data['images'][1]['id']
        primary_res = self.client.patch(
            reverse('admin-product-image-primary', args=[product.id, second_image_id])
        )
        self.assertEqual(primary_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            primary_res.data['primary_image_url'],
            'https://res.cloudinary.com/demo-cloud/image/upload/v1/admin2.png',
        )

        # Delete cleans up Cloudinary assets as well as ProductImage rows.
        with patch('sellers.cloudinary_service.cloudinary.uploader.destroy') as mock_destroy:
            delete_product_res = self.client.delete(
                reverse('admin-product-image-detail', args=[product.id, second_image_id])
            )
        self.assertEqual(delete_product_res.status_code, status.HTTP_200_OK)
        mock_destroy.assert_called_once_with('greennest/products/admin2', resource_type='image')
        self.assertEqual(ProductImage.objects.filter(product=product).count(), 1)

        with patch('sellers.cloudinary_service.cloudinary.uploader.destroy') as mock_destroy:
            destroy_res = self.client.delete(detail_url)
        self.assertEqual(destroy_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Product.objects.filter(pk=product.id).exists())
        mock_destroy.assert_any_call('greennest/products/admin1', resource_type='image')

        # Seller-owned products remain intact after platform product deletion.
        self.assertTrue(Product.objects.filter(pk=seller_product.id).exists())

        # Non-admins cannot use the superadmin product endpoints.
        self._auth_as('customer_user', 'CustomerPassword123!')
        self.assertEqual(self.client.get(reverse('admin-product-list')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(reverse('admin-product-list'), create_payload, format='json').status_code, status.HTTP_403_FORBIDDEN)

    def test_superadmin_product_form_fields_and_status_validation(self):
        self._auth_as('admin_user', 'AdminPassword123!')

        payload = {
            'name': 'Admin Form Fields Plant',
            'description': 'Full botanical detail for the admin product form.',
            'category': self.category.id,
            'price': '499.00',
            'sku': 'ADMIN-FORM-001',
            'stock_quantity': 4,
            'plant_type': 'Evergreen',
            'sunlight': 'INDIRECT',
            'suitability': 'BOTH',
            'tax_rate': '5.00',
        }
        create_res = self.client.post(reverse('admin-product-list'), payload, format='json')
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)

        product = Product.objects.get(sku='ADMIN-FORM-001')
        self.assertEqual(product.plant_type, 'Evergreen')
        self.assertEqual(product.sunlight, Product.Sunlight.INDIRECT)
        self.assertEqual(product.suitability, Product.Suitability.BOTH)
        self.assertEqual(str(product.tax_rate), '5.00')
        self.assertEqual(product.approval_status, Product.ApprovalStatus.APPROVED)
        self.assertEqual(
            create_res.data['seller_store_name'],
            'GreenNest Nursery',
            'Platform-owned products must remain available to superadmins.',
        )

        bad_tax_res = self.client.patch(
            reverse('admin-product-detail', args=[product.id]),
            {'tax_rate': '150.00'},
            format='json',
        )
        self.assertEqual(bad_tax_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('tax_rate', bad_tax_res.data)

        status_url = reverse('admin-product-status', args=[product.id])
        missing_reason_res = self.client.patch(
            status_url,
            {'approval_status': 'REJECTED'},
            format='json',
        )
        self.assertEqual(missing_reason_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('rejection_reason', missing_reason_res.data)

        reject_res = self.client.patch(
            status_url,
            {'approval_status': 'REJECTED', 'rejection_reason': '  Photos missing  '},
            format='json',
        )
        self.assertEqual(reject_res.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(product.rejection_reason, 'Photos missing')

        approve_res = self.client.patch(
            status_url,
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(product.approval_status, Product.ApprovalStatus.APPROVED)
        self.assertEqual(product.rejection_reason, '')

    def test_admin_seller_detail_and_notices_after_approval_actions(self):
        self._auth_as('admin_user', 'AdminPassword123!')

        profile = SellerProfile.objects.create(
            user=self.customer,
            business_name='Detail Test Nursery',
            business_address='12 Garden Road',
            city='Bengaluru',
            state='Karnataka',
            pincode='560001',
            business_email='detail@greennest.test',
            approval_status=SellerProfile.ApprovalStatus.PENDING,
        )

        detail_url = reverse('admin-seller-detail', args=[profile.id])
        detail_res = self.client.get(detail_url)
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data['seller']['id'], profile.id)
        self.assertEqual(detail_res.data['seller']['business_name'], 'Detail Test Nursery')
        self.assertEqual(detail_res.data['notices'], [])

        notice_res = self.client.post(
            reverse('admin-seller-notices', args=[profile.id]),
            {
                'title': 'Document verification',
                'message': 'Please upload a valid address proof.',
                'notice_type': 'ACTION_REQUIRED',
            },
            format='json',
        )
        self.assertEqual(notice_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(SellerNotice.objects.filter(seller=profile).exists())

        detail_res = self.client.get(detail_url)
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail_res.data['notices']), 1)
        self.assertEqual(detail_res.data['notices'][0]['title'], 'Document verification')
        self.assertEqual(detail_res.data['notices'][0]['message'], 'Please upload a valid address proof.')

        reject_res = self.client.patch(
            reverse('admin-seller-status', args=[profile.id]),
            {'approval_status': 'REJECTED', 'rejection_reason': 'Address proof missing'},
            format='json',
        )
        self.assertEqual(reject_res.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.REJECTED)
        self.assertEqual(profile.rejection_reason, 'Address proof missing')
        self.assertEqual(profile.reviewed_by_id, self.admin.id)
        self.assertIsNotNone(profile.reviewed_at)

        approve_res = self.client.patch(
            reverse('admin-seller-status', args=[profile.id]),
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.APPROVED)
        self.assertEqual(profile.rejection_reason, '')

        # Notices remain attached after approval; no seller profile is duplicated.
        self.assertTrue(SellerNotice.objects.filter(seller=profile).exists())
        self.assertEqual(SellerProfile.objects.filter(user=self.customer).count(), 1)

    def test_seller_can_list_own_notices_and_mark_read(self):
        seller_user, seller_profile, seller_password = self._create_direct_seller(
            'notice_seller_a',
            'Notice Nursery A',
            approval_status=SellerProfile.ApprovalStatus.PENDING,
        )
        _, other_profile, _ = self._create_direct_seller('notice_seller_b', 'Notice Nursery B')

        own_notice = SellerNotice.objects.create(
            seller=seller_profile,
            title='Application update',
            message='Your documents are under review.',
            notice_type=SellerNotice.NoticeType.INFO,
            created_by=self.admin,
        )
        SellerNotice.objects.create(
            seller=other_profile,
            title='Other seller notice',
            message='This must not be visible.',
            created_by=self.admin,
        )

        self._auth_as(seller_user.username, seller_password)
        list_res = self.client.get(reverse('seller-notice-list'))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data['count'], 1)
        self.assertEqual(list_res.data['results'][0]['id'], own_notice.id)
        self.assertEqual(list_res.data['results'][0]['title'], 'Application update')
        self.assertFalse(list_res.data['results'][0]['is_read'])

        mark_res = self.client.patch(
            reverse('seller-notice-mark-read', args=[own_notice.id]),
            {},
            format='json',
        )
        self.assertEqual(mark_res.status_code, status.HTTP_200_OK)
        self.assertTrue(mark_res.data['is_read'])

        own_notice.refresh_from_db()
        self.assertTrue(own_notice.is_read)

        refreshed = self.client.get(reverse('seller-notice-list'))
        self.assertTrue(refreshed.data['results'][0]['is_read'])

    def test_seller_cannot_access_another_sellers_notices(self):
        seller_user, seller_profile, seller_password = self._create_direct_seller(
            'notice_seller_c',
            'Notice Nursery C',
        )
        _, other_profile, _ = self._create_direct_seller('notice_seller_d', 'Notice Nursery D')

        other_notice = SellerNotice.objects.create(
            seller=other_profile,
            title='Private notice',
            message='Only the other seller can read this.',
            created_by=self.admin,
        )

        self._auth_as(seller_user.username, seller_password)
        list_res = self.client.get(reverse('seller-notice-list'))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data['count'], 0)

        mark_res = self.client.patch(
            reverse('seller-notice-mark-read', args=[other_notice.id]),
            {},
            format='json',
        )
        self.assertEqual(mark_res.status_code, status.HTTP_404_NOT_FOUND)

        other_notice.refresh_from_db()
        self.assertFalse(other_notice.is_read)
        self.assertTrue(SellerNotice.objects.filter(seller=seller_profile).count() == 0)

    def test_invalid_seller_notice_id_returns_404(self):
        seller_user, _, seller_password = self._create_direct_seller(
            'notice_seller_e',
            'Notice Nursery E',
        )
        self._auth_as(seller_user.username, seller_password)

        res = self.client.patch(
            reverse('seller-notice-mark-read', args=[999999]),
            {},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_seller_notice_endpoints_reject_unauthorized_users(self):
        _, profile, _ = self._create_direct_seller('notice_seller_f', 'Notice Nursery F')
        notice = SellerNotice.objects.create(
            seller=profile,
            title='Admin only test notice',
            message='Stored for permission checks.',
            created_by=self.admin,
        )
        list_url = reverse('seller-notice-list')
        mark_url = reverse('seller-notice-mark-read', args=[notice.id])

        self.client.credentials()
        self.assertIn(self.client.get(list_url).status_code, (401, 403))
        self.assertIn(
            self.client.patch(mark_url, {}, format='json').status_code,
            (401, 403),
        )

        self._auth_as('customer_user', 'CustomerPassword123!')
        self.assertEqual(self.client.get(list_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(mark_url, {}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self._auth_as('admin_user', 'AdminPassword123!')
        self.assertEqual(self.client.get(list_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(mark_url, {}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        notice.refresh_from_db()
        self.assertFalse(notice.is_read)

    def test_admin_notice_delivery_is_honest_and_preserves_notices(self):
        _, profile, _ = self._create_direct_seller('notice_delivery_seller', 'Delivery Nursery')
        self._auth_as('admin_user', 'AdminPassword123!')
        notices_url = reverse('admin-seller-notices', args=[profile.id])
        initial_count = SellerNotice.objects.filter(seller=profile).count()
        payload = {
            'title': 'Verification reminder',
            'message': 'Please upload a current address proof.',
            'notice_type': SellerNotice.NoticeType.ACTION_REQUIRED,
        }

        with patch('django.core.mail.send_mail', return_value=1) as send_mail_mock:
            success_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(success_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(success_res.data['delivery']['attempted'])
        self.assertTrue(success_res.data['delivery']['delivered'])
        self.assertEqual(success_res.data['delivery']['status'], 'accepted')
        self.assertEqual(success_res.data['delivery']['recipient'], profile.business_email)
        self.assertEqual(send_mail_mock.call_count, 1)
        self.assertIs(send_mail_mock.call_args.kwargs['fail_silently'], False)

        with patch('django.core.mail.send_mail', return_value=0):
            zero_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(zero_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(zero_res.data['delivery']['attempted'])
        self.assertFalse(zero_res.data['delivery']['delivered'])
        self.assertEqual(zero_res.data['delivery']['status'], 'zero_messages')

        with patch('django.core.mail.send_mail', side_effect=RuntimeError('SMTP outage')):
            failure_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(failure_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(failure_res.data['delivery']['attempted'])
        self.assertFalse(failure_res.data['delivery']['delivered'])
        self.assertEqual(failure_res.data['delivery']['status'], 'error')

        self.assertEqual(
            SellerNotice.objects.filter(seller=profile).count(),
            initial_count + 3,
        )

        admin_list_res = self.client.get(notices_url)
        self.assertEqual(admin_list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_list_res.data['count'], initial_count + 3)

        detail_res = self.client.get(reverse('admin-seller-detail', args=[profile.id]))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail_res.data['notices']), initial_count + 3)

    def test_admin_notice_delivery_selects_one_valid_recipient_without_duplicates(self):
        user, profile, _ = self._create_direct_seller(
            'notice_delivery_recipient', 'Recipient Nursery'
        )
        profile.business_email = 'Business.Mail@GreenNest.test'
        profile.save(update_fields=['business_email'])
        self._auth_as('admin_user', 'AdminPassword123!')

        notices_url = reverse('admin-seller-notices', args=[profile.id])
        payload = {
            'title': 'Recipient check',
            'message': 'Verifying exact recipient selection.',
        }

        with patch('django.core.mail.send_mail', return_value=1) as send_mail_mock:
            res = self.client.post(notices_url, payload, format='json')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(send_mail_mock.call_count, 1)
        self.assertEqual(
            send_mail_mock.call_args.kwargs['recipient_list'],
            ['Business.Mail@GreenNest.test'],
        )
        self.assertEqual(res.data['delivery']['recipient'], profile.business_email)
        self.assertEqual(res.data['delivery']['status'], 'accepted')
        self.assertTrue(res.data['delivery']['delivered'])

        # Fall back to the linked account address when no business email exists.
        profile.business_email = ''
        profile.save(update_fields=['business_email'])
        with patch('django.core.mail.send_mail', return_value=1) as send_mail_mock:
            fallback_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(fallback_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            send_mail_mock.call_args.kwargs['recipient_list'],
            [user.email],
        )
        self.assertEqual(fallback_res.data['delivery']['recipient'], user.email)

        # Identical business/account addresses are de-duplicated to one recipient.
        profile.business_email = user.email.upper()
        profile.save(update_fields=['business_email'])
        with patch('django.core.mail.send_mail', return_value=1) as send_mail_mock:
            dedup_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(dedup_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            send_mail_mock.call_args.kwargs['recipient_list'],
            [profile.business_email],
        )

    def test_admin_notice_delivery_reports_invalid_or_missing_recipients(self):
        user, profile, _ = self._create_direct_seller(
            'notice_delivery_invalid', 'Invalid Mail Nursery'
        )
        self._auth_as('admin_user', 'AdminPassword123!')

        notices_url = reverse('admin-seller-notices', args=[profile.id])
        payload = {
            'title': 'Address check',
            'message': 'Invalid recipient must not trigger delivery.',
        }

        profile.business_email = 'invalid-address'
        profile.save(update_fields=['business_email'])
        with patch('django.core.mail.send_mail') as send_mail_mock:
            invalid_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(invalid_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(invalid_res.data['delivery']['status'], 'invalid_recipient')
        self.assertTrue(invalid_res.data['delivery']['attempted'])
        self.assertFalse(invalid_res.data['delivery']['delivered'])
        self.assertEqual(
            invalid_res.data['delivery']['recipient'],
            'invalid-address',
        )
        send_mail_mock.assert_not_called()

        profile.business_email = ''
        profile.save(update_fields=['business_email'])
        user.email = ''
        user.save(update_fields=['email'])
        with patch('django.core.mail.send_mail') as send_mail_mock:
            missing_res = self.client.post(notices_url, payload, format='json')
        self.assertEqual(missing_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(missing_res.data['delivery']['status'], 'no_recipient')
        self.assertFalse(missing_res.data['delivery']['attempted'])
        self.assertIsNone(missing_res.data['delivery']['recipient'])
        send_mail_mock.assert_not_called()

        self.assertEqual(
            SellerNotice.objects.filter(seller=profile).count(),
            2,
        )

    def test_admin_notice_delivery_exception_is_reported_without_secrets(self):
        _, profile, _ = self._create_direct_seller(
            'notice_delivery_exception', 'Exception Nursery'
        )
        self._auth_as('admin_user', 'AdminPassword123!')

        notices_url = reverse('admin-seller-notices', args=[profile.id])
        payload = {
            'title': 'Outage check',
            'message': 'The notice must survive a delivery exception.',
        }
        secret_marker = 'smtp-password-should-never-be-exposed'

        with patch(
            'django.core.mail.send_mail',
            side_effect=RuntimeError(f'SMTP auth failed: {secret_marker}'),
        ) as send_mail_mock:
            res = self.client.post(notices_url, payload, format='json')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['delivery']['status'], 'error')
        self.assertFalse(res.data['delivery']['delivered'])
        self.assertNotIn(secret_marker, str(res.data))
        self.assertEqual(send_mail_mock.call_count, 1)
        self.assertTrue(SellerNotice.objects.filter(seller=profile).exists())

    def test_admin_notice_recipient_isolation_across_sellers(self):
        _, profile_a, _ = self._create_direct_seller(
            'notice_delivery_isolation_a', 'Isolation Nursery A'
        )
        _, profile_b, _ = self._create_direct_seller(
            'notice_delivery_isolation_b', 'Isolation Nursery B'
        )
        self._auth_as('admin_user', 'AdminPassword123!')

        mail.outbox = []
        url_a = reverse('admin-seller-notices', args=[profile_a.id])
        url_b = reverse('admin-seller-notices', args=[profile_b.id])
        payload_a = {'title': 'Only seller A', 'message': 'Isolated notice A.'}
        payload_b = {'title': 'Only seller B', 'message': 'Isolated notice B.'}

        res_a = self.client.post(url_a, payload_a, format='json')
        res_b = self.client.post(url_b, payload_b, format='json')

        self.assertEqual(res_a.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_b.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_a.data['delivery']['recipient'], profile_a.business_email)
        self.assertEqual(res_b.data['delivery']['recipient'], profile_b.business_email)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(
            {message.to[0] for message in mail.outbox},
            {profile_a.business_email, profile_b.business_email},
        )
        self.assertEqual(SellerNotice.objects.filter(seller=profile_a).count(), 1)
        self.assertEqual(SellerNotice.objects.filter(seller=profile_b).count(), 1)
        self.assertEqual(
            list(SellerNotice.objects.filter(seller=profile_a).values_list('title', flat=True)),
            ['Only seller A'],
        )
        self.assertEqual(
            list(SellerNotice.objects.filter(seller=profile_b).values_list('title', flat=True)),
            ['Only seller B'],
        )

    def test_legacy_seller_registration_validation_and_delivery_rollback(self):
        self.client.credentials()
        valid_payload = {
            'username': 'legacy_validation_seller',
            'seller_name': 'Legacy Validation Nursery',
            'email': 'legacy-validation@greennest.test',
            'phone_number': '+919876543210',
            'password': 'SellerPassword123!',
            'business_name': 'Legacy Validation Store',
            'business_description': 'Validation coverage.',
            'business_address': '1 Garden Street',
            'city': 'Pune',
            'state': 'MH',
            'pincode': '411001',
        }
        initial_user_count = User.objects.count()

        for field in ('username', 'seller_name', 'password', 'phone_number', 'business_name', 'business_address'):
            with self.subTest(missing_field=field):
                missing_payload = {
                    key: value for key, value in valid_payload.items() if key != field
                }
                missing_res = self.client.post(
                    self.seller_register_url,
                    missing_payload,
                    format='json',
                )
                self.assertEqual(missing_res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, missing_res.data)

        invalid_cases = (
            ({'email': 'not-an-email'}, 'email'),
            ({'phone_number': '12345'}, 'phone_number'),
            ({'business_phone': '12345'}, 'business_phone'),
            ({'password': 'short'}, 'password'),
            (
                {'username': self.customer.username, 'email': 'unique-validation@greennest.test'},
                'username',
            ),
            (
                {'username': 'unique-validation-user', 'email': self.customer.email},
                'email',
            ),
        )
        for changes, expected_field in invalid_cases:
            with self.subTest(expected_field=expected_field):
                res = self.client.post(
                    self.seller_register_url,
                    {**valid_payload, **changes},
                    format='json',
                )
                self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(expected_field, res.data)

        self.assertEqual(User.objects.count(), initial_user_count)
        self.assertFalse(SellerProfile.objects.exists())

        with patch(
            'sellers.views.issue_registration_otp',
            side_effect=EmailDeliveryError('Mail service is unavailable.'),
        ):
            rollback_res = self.client.post(
                self.seller_register_url,
                valid_payload,
                format='json',
            )
        self.assertEqual(rollback_res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('detail', rollback_res.data)
        self.assertFalse(User.objects.filter(username=valid_payload['username']).exists())
        self.assertFalse(SellerProfile.objects.exists())

    def test_seller_suspension_requires_reason_and_reactivation_restores_access(self):
        seller, profile, seller_pw = self._create_direct_seller(
            'suspend_reactivate', 'Reactivation Nursery'
        )
        product = Product.objects.create(
            seller=seller,
            name='Reactivation Fern',
            slug='reactivation-fern',
            description='Approved fern used to verify public visibility.',
            category=self.category,
            price='420.00',
            sku='SKU-REACT-FERN',
            stock_quantity=7,
            approval_status=Product.ApprovalStatus.APPROVED,
            is_active=True,
        )

        self._auth_as('admin_user', 'AdminPassword123!')
        status_url = reverse('admin-seller-status', args=[profile.id])

        invalid_status_res = self.client.patch(
            status_url,
            {'approval_status': 'NOT_A_STATUS'},
            format='json',
        )
        self.assertEqual(invalid_status_res.status_code, status.HTTP_400_BAD_REQUEST)

        missing_reason_res = self.client.patch(
            status_url,
            {'approval_status': 'SUSPENDED'},
            format='json',
        )
        self.assertEqual(missing_reason_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('detail', missing_reason_res.data)

        suspend_res = self.client.patch(
            status_url,
            {'approval_status': 'SUSPENDED', 'rejection_reason': '  Policy review  '},
            format='json',
        )
        self.assertEqual(suspend_res.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.approval_status, 'SUSPENDED')
        self.assertEqual(profile.rejection_reason, 'Policy review')
        self.assertEqual(profile.reviewed_by, self.admin)

        self.client.credentials()
        public_suspended = self.client.get(self.public_products_url)
        self.assertEqual(public_suspended.data['count'], 0)

        self._auth_as(seller.username, seller_pw)
        self.assertEqual(self.client.get(self.seller_dashboard_url).status_code, status.HTTP_200_OK)
        product_url = reverse('seller-product-detail', args=[product.id])
        self.assertEqual(self.client.get(product_url).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.patch(product_url, {'stock_quantity': 9}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.seller_products_url,
                {
                    'name': 'Blocked While Suspended',
                    'description': 'Suspended sellers cannot publish.',
                    'category': self.category.id,
                    'price': '100.00',
                    'sku': 'SKU-SUSP-BLOCK',
                    'stock_quantity': 1,
                },
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self._auth_as('admin_user', 'AdminPassword123!')
        reactivate_res = self.client.patch(
            status_url,
            {'approval_status': 'APPROVED'},
            format='json',
        )
        self.assertEqual(reactivate_res.status_code, status.HTTP_200_OK)
        profile.refresh_from_db()
        self.assertEqual(profile.approval_status, 'APPROVED')
        self.assertEqual(profile.rejection_reason, '')

        self._auth_as(seller.username, seller_pw)
        create_res = self.client.post(
            self.seller_products_url,
            {
                'name': 'Reactivation New Product',
                'description': 'Approved sellers may publish again.',
                'category': self.category.id,
                'price': '250.00',
                'sku': 'SKU-REACT-NEW',
                'stock_quantity': 4,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            self.client.patch(product_url, {'stock_quantity': 11}, format='json').status_code,
            status.HTTP_200_OK,
        )

        self.client.credentials()
        public_reactivated = self.client.get(self.public_products_url)
        self.assertEqual(public_reactivated.data['count'], 1)
        self.assertEqual(public_reactivated.data['results'][0]['name'], product.name)

    def test_seller_product_delete_invalid_ids_and_malformed_payloads(self):
        seller, _, seller_pw = self._create_direct_seller(
            'product_validation', 'Product Validation Nursery'
        )
        self._auth_as(seller.username, seller_pw)

        create_res = self.client.post(
            self.seller_products_url,
            {
                'name': 'Snake Plant',
                'description': 'Hardy indoor plant.',
                'category': self.category.id,
                'price': '500.00',
                'sku': 'SKU-SNAKE-VALIDATION',
                'stock_quantity': 12,
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        product_id = create_res.data['id']
        product_url = reverse('seller-product-detail', args=[product_id])

        invalid_payload_cases = (
            ({'price': '0.00'}, 'price'),
            ({'price': '100.00', 'discount_price': '150.00'}, 'discount_price'),
            ({'category': 999999}, 'category'),
            ({'name': ''}, 'name'),
        )
        for changes, expected_field in invalid_payload_cases:
            with self.subTest(expected_field=expected_field):
                res = self.client.patch(product_url, changes, format='json')
                self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(expected_field, res.data)

        invalid_id = 999999
        self.assertEqual(
            self.client.get(reverse('seller-product-detail', args=[invalid_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                reverse('seller-product-detail', args=[invalid_id]),
                {'stock_quantity': 1},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                reverse('seller-product-submit', args=[invalid_id]),
                {},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                reverse('seller-product-duplicate', args=[invalid_id]),
                {},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.credentials()
        anonymous_res = self.client.delete(product_url)
        self.assertIn(anonymous_res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        self._auth_as('customer_user', 'CustomerPassword123!')
        customer_res = self.client.delete(product_url)
        self.assertIn(customer_res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        self._auth_as(seller.username, seller_pw)
        delete_res = self.client.delete(product_url)
        self.assertEqual(delete_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Product.objects.filter(pk=product_id).exists())

    def test_seller_product_image_endpoints_are_isolated_and_validate_payloads(self):
        seller_a, _, pw_a = self._create_direct_seller('image_iso_a', 'Image Isolation A')
        seller_b, _, pw_b = self._create_direct_seller('image_iso_b', 'Image Isolation B')

        product_a = Product.objects.create(
            seller=seller_a,
            name='Isolated Image Plant A',
            slug='isolated-image-plant-a',
            description='Image ownership fixture.',
            category=self.category,
            price='300.00',
            sku='SKU-IMG-ISO-A',
            stock_quantity=3,
        )
        image_a = ProductImage.objects.create(
            product=product_a,
            image_url='https://res.cloudinary.com/demo-cloud/image/upload/v1/iso-a.png',
            public_id='greennest/products/iso-a',
            is_primary=True,
            sort_order=1,
        )

        self._auth_as(seller_b.username, pw_b)
        primary_url = reverse('seller-product-image-primary', args=[product_a.id, image_a.id])
        delete_url = reverse('seller-product-image-delete', args=[product_a.id, image_a.id])
        reorder_url = reverse('seller-product-image-reorder', args=[product_a.id])
        # Image endpoints resolve the product globally and then run object-level
        # ownership checks, so another seller receives 403 rather than 404.
        self.assertEqual(self.client.patch(primary_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(delete_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(reorder_url, {'image_ids': [image_a.id]}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        image_a.refresh_from_db()
        self.assertTrue(image_a.is_primary)
        self.assertEqual(image_a.sort_order, 1)

        self._auth_as(seller_a.username, pw_a)
        malformed_reorder = self.client.patch(
            reorder_url,
            {'image_ids': str(image_a.id)},
            format='json',
        )
        self.assertEqual(malformed_reorder.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('detail', malformed_reorder.data)

        valid_reorder = self.client.patch(
            reorder_url,
            {'image_ids': [image_a.id]},
            format='json',
        )
        self.assertEqual(valid_reorder.status_code, status.HTTP_200_OK)
        image_a.refresh_from_db()
        self.assertEqual(image_a.sort_order, 0)

        invalid_primary = reverse(
            'seller-product-image-primary',
            args=[product_a.id, 999999],
        )
        self.assertEqual(self.client.patch(invalid_primary).status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_product_and_user_endpoints_reject_unauthorized_and_invalid_ids(self):
        product = Product.objects.create(
            seller=None,
            name='Platform Auth Fixture',
            slug='platform-auth-fixture',
            description='Admin authorization fixture.',
            category=self.category,
            price='199.00',
            sku='SKU-PLATFORM-AUTH',
            stock_quantity=5,
        )
        detail_url = reverse('admin-product-detail', args=[product.id])
        status_url = reverse('admin-product-status', args=[product.id])
        reorder_url = reverse('admin-product-image-reorder', args=[product.id])

        self.client.credentials()
        for response in (
            self.client.get(self.admin_products_url),
            self.client.post(self.admin_products_url, {}, format='json'),
            self.client.get(detail_url),
            self.client.patch(status_url, {'approval_status': 'APPROVED'}, format='json'),
        ):
            self.assertIn(response.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        self._auth_as('customer_user', 'CustomerPassword123!')
        for response in (
            self.client.get(self.admin_products_url),
            self.client.post(self.admin_products_url, {}, format='json'),
            self.client.get(detail_url),
        ):
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        seller, _, seller_pw = self._create_direct_seller('admin_products_seller', 'Admin Product Guard')
        self._auth_as(seller.username, seller_pw)
        self.assertEqual(self.client.get(self.admin_products_url).status_code, status.HTTP_403_FORBIDDEN)

        self._auth_as('admin_user', 'AdminPassword123!')
        invalid_id = 999999
        self.assertEqual(
            self.client.get(reverse('admin-product-detail', args=[invalid_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                reverse('admin-product-status', args=[invalid_id]),
                {'approval_status': 'APPROVED'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                reverse('admin-product-image-reorder', args=[invalid_id]),
                {'image_ids': []},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        invalid_category = self.client.post(
            self.admin_products_url,
            {
                'name': 'Invalid Category Product',
                'description': 'Should be rejected.',
                'category': 999999,
                'price': '100.00',
                'sku': 'SKU-INVALID-CATEGORY',
                'stock_quantity': 1,
            },
            format='json',
        )
        self.assertEqual(invalid_category.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('category', invalid_category.data)

        invalid_status = self.client.patch(
            status_url,
            {'approval_status': 'NOT_A_STATUS'},
            format='json',
        )
        self.assertEqual(invalid_status.status_code, status.HTTP_400_BAD_REQUEST)

        malformed_reorder = self.client.patch(
            reorder_url,
            {'image_ids': 'not-a-list'},
            format='json',
        )
        self.assertEqual(malformed_reorder.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertEqual(
            self.client.patch(
                reverse('admin-user-status', args=[999999]),
                {'is_active': False},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        invalid_bool = self.client.patch(
            reverse('admin-user-status', args=[self.customer.id]),
            {'is_active': 'maybe'},
            format='json',
        )
        self.assertEqual(invalid_bool.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_notice_validation_authorization_and_invalid_seller_id(self):
        _, profile, seller_pw = self._create_direct_seller('notice_guard', 'Notice Guard Nursery')
        notices_url = reverse('admin-seller-notices', args=[profile.id])

        self._auth_as('admin_user', 'AdminPassword123!')
        invalid_payloads = (
            ({'message': 'Missing title.'}, 'title'),
            ({'title': 'Missing message.'}, 'message'),
            ({'title': '   ', 'message': 'Blank title.'}, 'title'),
            ({'title': 'Title', 'message': '   '}, 'message'),
            ({'title': 'Title', 'message': 'Body', 'notice_type': 'UNKNOWN'}, 'notice_type'),
        )
        for payload, expected_field in invalid_payloads:
            with self.subTest(expected_field=expected_field):
                res = self.client.post(notices_url, payload, format='json')
                self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(expected_field, res.data)
        self.assertFalse(SellerNotice.objects.exists())

        invalid_seller_url = reverse('admin-seller-notices', args=[999999])
        self.assertEqual(self.client.get(invalid_seller_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.post(
                invalid_seller_url,
                {'title': 'Title', 'message': 'Body'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(reverse('admin-seller-detail', args=[999999])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.credentials()
        anonymous_res = self.client.get(notices_url)
        self.assertIn(anonymous_res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        self._auth_as('customer_user', 'CustomerPassword123!')
        self.assertEqual(self.client.get(notices_url).status_code, status.HTTP_403_FORBIDDEN)

        self._auth_as(profile.user.username, seller_pw)
        self.assertEqual(self.client.get(notices_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(SellerNotice.objects.exists())

    def test_deactivated_seller_cannot_login(self):
        seller, _, seller_pw = self._create_direct_seller('deactivated_seller', 'Deactivated Nursery')

        self._auth_as('admin_user', 'AdminPassword123!')
        deactivate_res = self.client.patch(
            reverse('admin-user-status', args=[seller.id]),
            {'is_active': False},
            format='json',
        )
        self.assertEqual(deactivate_res.status_code, status.HTTP_200_OK)
        self.assertFalse(deactivate_res.data['is_active'])

        self.client.credentials()
        login_res = self.client.post(
            self.login_url,
            {'username': seller.username, 'password': seller_pw},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', login_res.data)


    # ------------------------------------------------------------------
    # Phase 6 P1: seller-authorization regression coverage
    # ------------------------------------------------------------------

    def _authz_product_payload(self, name: str, sku: str):
        return {
            'name': name,
            'description': f'{name} description used by authorization regression tests.',
            'category': self.category.id,
            'price': '425.00',
            'sku': sku,
            'stock_quantity': 5,
        }

    def test_seller_approval_status_matrix_governs_endpoint_access(self):
        statuses = (
            SellerProfile.ApprovalStatus.PENDING,
            SellerProfile.ApprovalStatus.REJECTED,
            SellerProfile.ApprovalStatus.SUSPENDED,
            SellerProfile.ApprovalStatus.APPROVED,
        )
        for approval_status in statuses:
            with self.subTest(seller_status=approval_status):
                user, profile, password = self._create_direct_seller(
                    f'authz_matrix_{approval_status.lower()}',
                    f'{approval_status.title()} Authorization Nursery',
                    approval_status=approval_status,
                )
                product = Product.objects.create(
                    seller=user,
                    name=f'{approval_status.title()} Plant',
                    slug=f'authz-matrix-{approval_status.lower()}',
                    description='Seller authorization matrix fixture.',
                    category=self.category,
                    price='425.00',
                    sku=f'AUTHZ-{approval_status}',
                    stock_quantity=5,
                    approval_status=Product.ApprovalStatus.DRAFT,
                )
                image = ProductImage.objects.create(
                    product=product,
                    image_url='https://res.cloudinary.com/demo-cloud/image/upload/v1/authz.png',
                    public_id='greennest/products/authz-matrix',
                    is_primary=True,
                    sort_order=1,
                )
                self._auth_as(user.username, password)

                approved = approval_status == SellerProfile.ApprovalStatus.APPROVED
                ok = status.HTTP_200_OK
                denied = status.HTTP_403_FORBIDDEN
                write_code = ok if approved else denied
                create_code = status.HTTP_201_CREATED if approved else denied
                delete_code = status.HTTP_204_NO_CONTENT if approved else denied

                # Read-only onboarding/status views remain available so an
                # applicant can see why a request is pending/rejected/suspended.
                self.assertEqual(self.client.get(self.seller_dashboard_url).status_code, ok)
                self.assertEqual(self.client.get(reverse('seller-profile')).status_code, ok)
                self.assertEqual(self.client.get(self.seller_products_url).status_code, ok)
                product_url = reverse('seller-product-detail', args=[product.id])
                self.assertEqual(self.client.get(product_url).status_code, ok)
                self.assertEqual(self.client.get(reverse('seller-notice-list')).status_code, ok)

                # Protected business-operation reads require approval.
                for url in (
                    reverse('seller-order-list'),
                    reverse('seller-analytics'),
                    reverse('seller-reviews-list'),
                ):
                    self.assertEqual(
                        self.client.get(url).status_code,
                        ok if approved else denied,
                        f'{approval_status} should not read {url} unless approved',
                    )

                # Profile writes require approval (GET above still works).
                self.assertEqual(
                    self.client.patch(
                        reverse('seller-profile'),
                        {'seller_name': 'Renamed Owner'},
                        format='json',
                    ).status_code,
                    write_code,
                )
                self.assertEqual(
                    self.client.put(
                        reverse('seller-profile'),
                        {
                            'seller_name': 'Renamed Owner',
                            'phone_number': '+919876543210',
                            'business_name': profile.business_name,
                            'business_address': profile.business_address,
                        },
                        format='json',
                    ).status_code,
                    write_code,
                )

                # Store logo POST reaches the handler only for approved sellers.
                self.assertEqual(
                    self.client.post(reverse('seller-logo-upload'), {}, format='multipart').status_code,
                    status.HTTP_400_BAD_REQUEST if approved else denied,
                )

                # Product creation and sub-resource mutations require approval.
                self.assertEqual(
                    self.client.post(
                        self.seller_products_url,
                        self._authz_product_payload(
                            f'Authz New {approval_status.title()}',
                            f'AUTHZ-NEW-{approval_status}',
                        ),
                        format='json',
                    ).status_code,
                    create_code,
                )
                self.assertEqual(
                    self.client.patch(
                        reverse('seller-product-submit', args=[product.id]),
                        {},
                        format='json',
                    ).status_code,
                    write_code,
                )
                self.assertEqual(
                    self.client.post(
                        reverse('seller-product-duplicate', args=[product.id]),
                        {},
                        format='json',
                    ).status_code,
                    create_code,
                )
                self.assertEqual(
                    self.client.post(
                        reverse('seller-product-image-upload', args=[product.id]),
                        {},
                        format='multipart',
                    ).status_code,
                    status.HTTP_400_BAD_REQUEST if approved else denied,
                )
                self.assertEqual(
                    self.client.patch(
                        reverse('seller-product-image-reorder', args=[product.id]),
                        {'image_ids': [image.id]},
                        format='json',
                    ).status_code,
                    write_code,
                )
                self.assertEqual(
                    self.client.patch(
                        reverse('seller-product-image-primary', args=[product.id, image.id]),
                        {},
                        format='json',
                    ).status_code,
                    write_code,
                )
                image_url = reverse('seller-product-image-delete', args=[product.id, image.id])
                self.assertEqual(
                    self.client.patch(
                        image_url,
                        {'alt_text': 'Updated by approved seller'},
                        format='json',
                    ).status_code,
                    write_code,
                )
                with patch('sellers.views.delete_product_image'):
                    self.assertEqual(self.client.delete(image_url).status_code, ok if approved else denied)

                # Own-product PATCH / PUT / DELETE require approval.
                self.assertEqual(
                    self.client.patch(product_url, {'stock_quantity': 9}, format='json').status_code,
                    write_code,
                )
                self.assertEqual(
                    self.client.put(
                        product_url,
                        self._authz_product_payload(
                            f'Authz Replaced {approval_status.title()}',
                            f'AUTHZ-PUT-{approval_status}',
                        ),
                        format='json',
                    ).status_code,
                    write_code,
                )
                self.assertEqual(self.client.delete(product_url).status_code, delete_code)

    def test_deactivated_seller_is_denied_even_with_a_valid_session(self):
        seller, _, password = self._create_direct_seller(
            'authz_deactivated', 'Deactivated Authorization Nursery'
        )
        product = Product.objects.create(
            seller=seller,
            name='Deactivated Seller Plant',
            slug='deactivated-seller-plant',
            description='Deactivation authorization fixture.',
            category=self.category,
            price='300.00',
            sku='AUTHZ-DEACTIVATED',
            stock_quantity=4,
        )

        self._auth_as(seller.username, password)
        self._auth_as('admin_user', 'AdminPassword123!')
        self.assertEqual(
            self.client.patch(
                reverse('admin-user-status', args=[seller.id]),
                {'is_active': False},
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        seller.refresh_from_db()
        self.assertFalse(seller.is_active)

        # A previously issued token is rejected by authentication.
        self.client.credentials()
        self.assertEqual(
            self.client.post(
                self.login_url,
                {'username': seller.username, 'password': password},
                format='json',
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Even when authentication is bypassed, every seller permission class
        # explicitly requires an active account.
        self.client.force_authenticate(user=seller)
        for url in (
            self.seller_dashboard_url,
            reverse('seller-profile'),
            self.seller_products_url,
            reverse('seller-product-detail', args=[product.id]),
            reverse('seller-notice-list'),
            reverse('seller-order-list'),
            reverse('seller-analytics'),
            reverse('seller-reviews-list'),
        ):
            self.assertEqual(
                self.client.get(url).status_code,
                status.HTTP_403_FORBIDDEN,
                f'deactivated seller should not read {url}',
            )
        self.assertEqual(
            self.client.patch(
                reverse('seller-profile'),
                {'seller_name': 'Should Not Change'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                self.seller_products_url,
                self._authz_product_payload('Should Not Exist', 'AUTHZ-INACTIVE-CREATE'),
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertFalse(Product.objects.filter(sku='AUTHZ-INACTIVE-CREATE').exists())
        self.client.force_authenticate(user=None)

    def test_one_seller_cannot_access_or_modify_another_sellers_resources(self):
        seller_a, profile_a, _ = self._create_direct_seller('authz_iso_a', 'Authorization Isolation A')
        seller_b, _, password_b = self._create_direct_seller('authz_iso_b', 'Authorization Isolation B')
        product_a = Product.objects.create(
            seller=seller_a,
            name='Isolated Authorization Plant A',
            slug='isolated-authorization-plant-a',
            description='Cross-seller isolation fixture.',
            category=self.category,
            price='300.00',
            sku='AUTHZ-ISO-A',
            stock_quantity=5,
            approval_status=Product.ApprovalStatus.DRAFT,
        )
        image_a = ProductImage.objects.create(
            product=product_a,
            image_url='https://res.cloudinary.com/demo-cloud/image/upload/v1/iso-authz-a.png',
            public_id='greennest/products/iso-authz-a',
            is_primary=True,
            sort_order=1,
        )
        notice_a = SellerNotice.objects.create(
            seller=profile_a,
            title='Private notice for seller A',
            message='Seller B must never see this.',
            created_by=self.admin,
        )
        order = Order.objects.create(
            user=self.customer,
            order_number='ORD-AUTHZ-ISO-0001',
            shipping_full_name='Customer User',
            shipping_phone_number='+919876543210',
            shipping_house_number='12',
            shipping_road_name='Green Lane',
            shipping_city='Bengaluru',
            shipping_state='Karnataka',
            shipping_pincode='560001',
            subtotal='300.00',
            total_amount='300.00',
            payment_method=Order.PaymentMethod.COD,
            payment_status=Order.PaymentStatus.PENDING,
            order_status=Order.OrderStatus.CONFIRMED,
        )
        suborder_a = SellerSubOrder.objects.create(
            order=order,
            seller=seller_a,
            seller_store_name='Authorization Isolation A',
            suborder_number='SUB-AUTHZ-ISO-0001',
            subtotal='300.00',
            total_amount='300.00',
        )

        self._auth_as(seller_b.username, password_b)
        product_url = reverse('seller-product-detail', args=[product_a.id])
        self.assertEqual(self.client.get(product_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(product_url, {'stock_quantity': 99}, format='json').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.put(
                product_url,
                self._authz_product_payload('Hijacked Product', 'AUTHZ-HIJACK-PUT'),
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.delete(product_url).status_code, status.HTTP_404_NOT_FOUND)

        # Global-lookup endpoints enforce object ownership.
        self.assertEqual(
            self.client.patch(
                reverse('seller-product-submit', args=[product_a.id]),
                {},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse('seller-product-duplicate', args=[product_a.id]),
                {},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse('seller-product-image-upload', args=[product_a.id]),
                {},
                format='multipart',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                reverse('seller-product-image-reorder', args=[product_a.id]),
                {'image_ids': [image_a.id]},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                reverse('seller-product-image-primary', args=[product_a.id, image_a.id]),
                {},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        image_url = reverse('seller-product-image-delete', args=[product_a.id, image_a.id])
        self.assertEqual(
            self.client.patch(image_url, {'alt_text': 'hijacked'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(image_url).status_code, status.HTTP_403_FORBIDDEN)

        # Order and notice endpoints scope records to the authenticated seller.
        self.assertEqual(
            self.client.patch(
                reverse('seller-order-status', args=[suborder_a.id]),
                {'fulfillment_status': 'PACKED'},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                reverse('seller-notice-mark-read', args=[notice_a.id]),
                {},
                format='json',
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.get(reverse('seller-order-list')).data['count'], 0)

        # Confirm nothing on seller A's resources changed.
        product_a.refresh_from_db()
        image_a.refresh_from_db()
        notice_a.refresh_from_db()
        suborder_a.refresh_from_db()
        self.assertEqual(product_a.stock_quantity, 5)
        self.assertEqual(product_a.approval_status, Product.ApprovalStatus.DRAFT)
        self.assertEqual(product_a.name, 'Isolated Authorization Plant A')
        self.assertTrue(image_a.is_primary)
        self.assertEqual(image_a.alt_text, '')
        self.assertFalse(notice_a.is_read)
        self.assertEqual(suborder_a.fulfillment_status, SellerSubOrder.FulfillmentStatus.PENDING)
        self.assertFalse(Product.objects.filter(seller=seller_b).exists())

    def test_superadmin_permissions_and_public_onboarding_are_preserved(self):
        superadmin = User.objects.create_superuser(
            username='phase6_superadmin',
            email='phase6-superadmin@greennest.test',
            password='SuperAdminPassword123!',
            role=User.Role.CUSTOMER,
        )
        self.assertTrue(superadmin.is_superuser)
        self._auth_as(superadmin.username, 'SuperAdminPassword123!')
        for url in (
            reverse('admin-overview'),
            reverse('admin-seller-list'),
            reverse('admin-product-list'),
            reverse('admin-order-list'),
            reverse('admin-user-list'),
        ):
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

        # Public seller application onboarding remains available.
        self.client.credentials()
        registration = self.client.post(
            self.seller_register_url,
            {
                'username': 'phase6_public_applicant',
                'seller_name': 'Phase 6 Applicant',
                'email': 'phase6-public-applicant@greennest.test',
                'phone_number': '+919876543210',
                'password': 'SellerPassword123!',
                'business_name': 'Phase 6 Public Nursery',
                'business_address': '22 Public Road, Bengaluru',
            },
            format='json',
        )
        self.assertEqual(registration.status_code, status.HTTP_201_CREATED)
        self.assertEqual(registration.data['approval_status'], 'PENDING')

        # Public storefront of an approved seller remains reachable.
        _, profile, _ = self._create_direct_seller('authz_public_store', 'Public Authorization Store')
        self.assertEqual(
            self.client.get(reverse('public-seller-store', args=[profile.business_slug])).status_code,
            status.HTTP_200_OK,
        )

        # Existing verified customer can still apply without creating a new user.
        self._auth_as('customer_user', 'CustomerPassword123!')
        application = self.client.post(
            self.seller_register_url,
            {
                'seller_name': 'Customer Applicant',
                'phone_number': '+919876543210',
                'business_name': 'Existing Account Nursery',
                'business_address': '8 Existing User Lane, Bengaluru',
            },
            format='json',
        )
        self.assertEqual(application.status_code, status.HTTP_201_CREATED)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.seller_profile.approval_status, 'PENDING')
