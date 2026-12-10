import re
from unittest.mock import patch

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from categories.models import Category
from orders.models import Order, OrderItem, SellerSubOrder
from products.models import Product, ProductImage
from .models import SellerProfile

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
    CLOUDINARY_CLOUD_NAME='demo-cloud',
    CLOUDINARY_API_KEY='demo-key',
    CLOUDINARY_API_SECRET='demo-secret',
)
class MultiVendorSellerAndAdminTests(APITestCase):
    def setUp(self):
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
        self.assertEqual(self_approve_res.status_code, status.HTTP_200_OK)
        self.assertEqual(self_approve_res.data['approval_status'], 'REJECTED')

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
