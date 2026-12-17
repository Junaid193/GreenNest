from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsApprovedSeller, IsProductOwner, IsSellerRole
from accounts.services import EmailDeliveryError, issue_registration_otp
from accounts.throttles import SellerOnboardingThrottle
from orders.emails import send_customer_status_email
from orders.models import Order, OrderItem, SellerSubOrder
from orders.serializers import SellerSubOrderSerializer
from products.models import Product, ProductImage
from products.serializers import ProductImageSerializer, ProductSerializer
from reviews.models import ProductReview, SellerReview
from reviews.serializers import ProductReviewSerializer, SellerReviewSerializer
from .cloudinary_service import (
    CloudinaryError,
    delete_product_image,
    upload_product_image,
    upload_store_logo,
    validate_image_file,
)
from .models import SellerNotice, SellerProfile
from .serializers import (
    AdminSellerNoticeSerializer,
    PublicSellerStoreSerializer,
    SellerProductSerializer,
    SellerProfileSerializer,
    SellerRegisterSerializer,
)


def _sync_primary_image_url(product: Product) -> None:
    primary = product.images.filter(is_primary=True).first() or product.images.first()
    new_url = primary.image_url if primary else ''
    if product.image_url != new_url:
        product.image_url = new_url
        product.save(update_fields=['image_url', 'updated_at'])


class SellerRegisterAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SellerOnboardingThrottle]

    def post(self, request):
        serializer = SellerRegisterSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        is_existing_user_apply = bool(request.user and request.user.is_authenticated)

        try:
            with transaction.atomic():
                user, profile = serializer.save()
                # Only brand-new (unauthenticated) registrations need email OTP.
                # An authenticated, already-verified customer keeps their account active.
                if not is_existing_user_apply:
                    issue_registration_otp(user)
        except EmailDeliveryError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        if is_existing_user_apply:
            return Response(
                {
                    'message': (
                        'Seller application submitted for your existing account. '
                        'It is pending administrator review.'
                    ),
                    'username': user.username,
                    'email': user.email,
                    'business_name': profile.business_name,
                    'approval_status': profile.approval_status,
                    'requires_verification': False,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                'message': (
                    'Seller registration submitted. Please verify your email using '
                    'the 6-digit OTP sent to your email address.'
                ),
                'username': user.username,
                'email': user.email,
                'business_name': profile.business_name,
                'approval_status': profile.approval_status,
                'requires_verification': True,
                'expires_in_seconds': getattr(settings, 'OTP_EXPIRY_MINUTES', 5) * 60,
                'resend_cooldown_seconds': getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60),
            },
            status=status.HTTP_201_CREATED,
        )


class SellerProfileAPIView(generics.RetrieveUpdateAPIView):
    serializer_class = SellerProfileSerializer

    def get_permissions(self):
        # Pending/rejected/suspended sellers may read their application status,
        # but only an approved seller may change store profile details.
        if self.request.method in ('PUT', 'PATCH', 'DELETE'):
            return [IsApprovedSeller()]
        return [IsSellerRole()]

    def get_object(self):
        return self.request.user.seller_profile


class SellerNoticeListAPIView(generics.ListAPIView):
    """Admin notices visible to the authenticated seller only."""

    serializer_class = AdminSellerNoticeSerializer
    permission_classes = [IsSellerRole]

    def get_queryset(self):
        return (
            SellerNotice.objects.filter(seller=self.request.user.seller_profile)
            .select_related('created_by', 'seller')
            .order_by('-created_at')
        )


class SellerNoticeMarkReadAPIView(APIView):
    """Mark one of the authenticated seller's notices as read."""

    permission_classes = [IsSellerRole]

    def patch(self, request, pk):
        notice = get_object_or_404(
            SellerNotice.objects.filter(seller=request.user.seller_profile),
            pk=pk,
        )
        if not notice.is_read:
            notice.is_read = True
            notice.save(update_fields=['is_read'])
        return Response(
            AdminSellerNoticeSerializer(notice).data,
            status=status.HTTP_200_OK,
        )


class SellerLogoUploadAPIView(APIView):
    permission_classes = [IsApprovedSeller]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        profile: SellerProfile = request.user.seller_profile
        logo_file = request.FILES.get('logo') or request.FILES.get('image')
        if not logo_file:
            return Response(
                {'detail': 'Please select a logo image file.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            meta = upload_store_logo(logo_file, profile.id)
        except CloudinaryError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        old_public_id = profile.logo_public_id
        profile.logo_url = meta['image_url']
        profile.logo_public_id = meta['public_id']
        profile.save(update_fields=['logo_url', 'logo_public_id', 'updated_at'])

        if old_public_id and old_public_id != profile.logo_public_id:
            delete_product_image(old_public_id)

        return Response(SellerProfileSerializer(profile).data, status=status.HTTP_200_OK)


class PublicSellerStoreAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, business_slug):
        store = get_object_or_404(
            SellerProfile,
            business_slug=business_slug,
            approval_status=SellerProfile.ApprovalStatus.APPROVED,
        )
        products = (
            Product.objects.filter(
                seller=store.user,
                is_active=True,
                approval_status=Product.ApprovalStatus.APPROVED,
            )
            .select_related('category', 'seller', 'seller__seller_profile')
            .prefetch_related('images')
            .annotate(avg_rating=Avg('reviews__rating'), reviews_total=Count('reviews', distinct=True))
            .order_by('-created_at')
        )
        return Response(
            {
                'store': PublicSellerStoreSerializer(store).data,
                'products': ProductSerializer(products, many=True).data,
            }
        )


class SellerDashboardOverviewAPIView(APIView):
    permission_classes = [IsSellerRole]

    def get(self, request):
        profile: SellerProfile = request.user.seller_profile
        products_qs = Product.objects.filter(seller=request.user)

        total_products = products_qs.count()
        active_products = products_qs.filter(
            is_active=True,
            approval_status=Product.ApprovalStatus.APPROVED,
        ).count()
        draft_products = products_qs.filter(
            approval_status=Product.ApprovalStatus.DRAFT
        ).count()
        pending_products = products_qs.filter(
            approval_status=Product.ApprovalStatus.PENDING
        ).count()
        rejected_products = products_qs.filter(
            approval_status=Product.ApprovalStatus.REJECTED
        ).count()
        low_stock_products = products_qs.filter(
            stock_quantity__lte=F('low_stock_threshold')
        ).count()
        out_of_stock_products = products_qs.filter(stock_quantity=0).count()
        total_stock_units = products_qs.aggregate(total=Sum('stock_quantity'))['total'] or 0

        recent_products = SellerProductSerializer(
            products_qs.select_related('category').prefetch_related('images').order_by('-updated_at')[:6],
            many=True,
        ).data

        suborders_qs = SellerSubOrder.objects.filter(seller=request.user)
        orders_count = suborders_qs.count()
        pending_orders = suborders_qs.filter(
            fulfillment_status__in=(
                SellerSubOrder.FulfillmentStatus.PENDING,
                SellerSubOrder.FulfillmentStatus.CONFIRMED,
                SellerSubOrder.FulfillmentStatus.PACKED,
            )
        ).count()
        completed_orders = suborders_qs.filter(
            fulfillment_status=SellerSubOrder.FulfillmentStatus.DELIVERED
        ).count()
        total_sales = (
            suborders_qs.exclude(fulfillment_status=SellerSubOrder.FulfillmentStatus.CANCELLED)
            .filter(
                Q(order__payment_status=Order.PaymentStatus.PAID)
                | Q(order__payment_method=Order.PaymentMethod.COD)
            )
            .aggregate(total=Sum('total_amount'))['total']
            or 0
        )

        return Response(
            {
                'profile': SellerProfileSerializer(profile).data,
                'stats': {
                    'total_products': total_products,
                    'active_products': active_products,
                    'draft_products': draft_products,
                    'pending_products': pending_products,
                    'rejected_products': rejected_products,
                    'low_stock_products': low_stock_products,
                    'out_of_stock_products': out_of_stock_products,
                    'total_stock_units': total_stock_units,
                    'orders_count': orders_count,
                    'pending_orders': pending_orders,
                    'completed_orders': completed_orders,
                    'total_sales': f'{total_sales:.2f}',
                },
                'recent_products': recent_products,
            }
        )


class SellerProductListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = SellerProductSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsApprovedSeller()]
        return [IsSellerRole()]

    def get_queryset(self):
        queryset = (
            Product.objects.filter(seller=self.request.user)
            .select_related('category')
            .prefetch_related('images')
        )

        approval_status = self.request.query_params.get('approval_status')
        if approval_status:
            if approval_status == 'PENDING_APPROVAL':
                approval_status = Product.ApprovalStatus.PENDING
            queryset = queryset.filter(approval_status=approval_status)

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(name__icontains=search)

        return queryset.order_by('-created_at')

    def perform_create(self, serializer):
        submit_for_approval = serializer.validated_data.get('submit_for_approval', True)
        initial_status = (
            Product.ApprovalStatus.PENDING
            if submit_for_approval
            else Product.ApprovalStatus.DRAFT
        )
        serializer.save(
            seller=self.request.user,
            approval_status=initial_status,
        )


class SellerProductDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = SellerProductSerializer

    def get_permissions(self):
        if self.request.method in ('PUT', 'PATCH', 'DELETE'):
            return [IsApprovedSeller(), IsProductOwner()]
        return [IsSellerRole(), IsProductOwner()]

    def get_queryset(self):
        return (
            Product.objects.filter(seller=self.request.user)
            .select_related('category')
            .prefetch_related('images')
        )

    def perform_update(self, serializer):
        instance = self.get_object()
        submit_flag = serializer.validated_data.get('submit_for_approval')
        if submit_flag is True and instance.approval_status in (
            Product.ApprovalStatus.DRAFT,
            Product.ApprovalStatus.REJECTED,
        ):
            serializer.save(
                approval_status=Product.ApprovalStatus.PENDING,
                rejection_reason='',
            )
        elif instance.approval_status == Product.ApprovalStatus.REJECTED:
            serializer.save(
                approval_status=Product.ApprovalStatus.PENDING,
                rejection_reason='',
            )
        else:
            serializer.save()


class SellerProductSubmitAPIView(APIView):
    permission_classes = [IsApprovedSeller, IsProductOwner]

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, product)

        if product.approval_status not in (
            Product.ApprovalStatus.DRAFT,
            Product.ApprovalStatus.REJECTED,
            Product.ApprovalStatus.INACTIVE,
        ):
            return Response(
                {'detail': f'Product is already {product.approval_status}.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product.approval_status = Product.ApprovalStatus.PENDING
        product.rejection_reason = ''
        product.save(update_fields=['approval_status', 'rejection_reason', 'updated_at'])
        return Response(SellerProductSerializer(product).data, status=status.HTTP_200_OK)


class SellerProductDuplicateAPIView(APIView):
    permission_classes = [IsApprovedSeller, IsProductOwner]

    def post(self, request, pk):
        source = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, source)

        base_slug = slugify(f'{source.slug}-copy') or 'plant-copy'
        slug_candidate = base_slug
        counter = 1
        while Product.objects.filter(slug=slug_candidate).exists():
            slug_candidate = f'{base_slug}-{counter}'
            counter += 1

        base_sku = f'{source.sku[:40]}-COPY'
        sku_candidate = base_sku
        sku_counter = 1
        while Product.objects.filter(sku=sku_candidate).exists():
            sku_candidate = f'{base_sku}-{sku_counter}'
            sku_counter += 1

        clone = Product.objects.create(
            seller=request.user,
            name=f'{source.name} (Copy)',
            slug=slug_candidate,
            scientific_name=source.scientific_name,
            short_description=source.short_description,
            description=source.description,
            category=source.category,
            subcategory=source.subcategory,
            brand_name=source.brand_name,
            tags=source.tags,
            price=source.price,
            discount_price=source.discount_price,
            cost_price=source.cost_price,
            tax_rate=source.tax_rate,
            sku=sku_candidate,
            stock_quantity=source.stock_quantity,
            low_stock_threshold=source.low_stock_threshold,
            plant_type=source.plant_type,
            sunlight=source.sunlight,
            watering_frequency=source.watering_frequency,
            watering_instructions=source.watering_instructions,
            soil_type=source.soil_type,
            humidity_requirements=source.humidity_requirements,
            temperature_range=source.temperature_range,
            height=source.height,
            plant_width=source.plant_width,
            pot_size=source.pot_size,
            pot_material=source.pot_material,
            flowering_season=source.flowering_season,
            growth_rate=source.growth_rate,
            plant_age=source.plant_age,
            suitability=source.suitability,
            pet_safe=source.pet_safe,
            difficulty_level=source.difficulty_level,
            fertilizer_requirements=source.fertilizer_requirements,
            maintenance_instructions=source.maintenance_instructions,
            propagation_instructions=source.propagation_instructions,
            weight_grams=source.weight_grams,
            package_dimensions=source.package_dimensions,
            shipping_available=source.shipping_available,
            delivery_restrictions=source.delivery_restrictions,
            estimated_dispatch_days=source.estimated_dispatch_days,
            return_eligible=source.return_eligible,
            is_active=True,
            approval_status=Product.ApprovalStatus.DRAFT,
        )

        return Response(SellerProductSerializer(clone).data, status=status.HTTP_201_CREATED)


class SellerProductImageUploadAPIView(APIView):
    permission_classes = [IsApprovedSeller, IsProductOwner]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, product)

        files = request.FILES.getlist('images') or request.FILES.getlist('image')
        if not files:
            return Response(
                {'detail': 'Please select at least one image file to upload.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(files) > 8:
            return Response(
                {'detail': 'You can upload up to 8 images at once.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            for f in files:
                validate_image_file(f)
        except CloudinaryError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        primary_index_raw = request.data.get('primary_index')
        primary_index = None
        if primary_index_raw is not None and str(primary_index_raw).isdigit():
            primary_index = int(primary_index_raw)

        uploaded_meta = []
        try:
            for f in files:
                uploaded_meta.append((f, upload_product_image(f, product.id)))
        except CloudinaryError as err:
            for _, meta in uploaded_meta:
                delete_product_image(meta.get('public_id', ''))
            return Response({'detail': err.detail}, status=err.status_code)

        has_existing_primary = product.images.filter(is_primary=True).exists()
        next_sort_order = (product.images.order_by('-sort_order').values_list('sort_order', flat=True).first() or 0) + 1
        created_images = []

        with transaction.atomic():
            if primary_index is not None and 0 <= primary_index < len(uploaded_meta):
                product.images.update(is_primary=False)
                has_existing_primary = False

            for idx, (f, meta) in enumerate(uploaded_meta):
                should_be_primary = False
                if primary_index is not None:
                    should_be_primary = idx == primary_index
                elif not has_existing_primary and idx == 0:
                    should_be_primary = True

                img = ProductImage.objects.create(
                    product=product,
                    image_url=meta['image_url'],
                    public_id=meta['public_id'],
                    width=meta['width'],
                    height=meta['height'],
                    format=meta['format'],
                    bytes_size=meta['bytes_size'],
                    alt_text=request.data.get('alt_text') or product.name,
                    is_primary=should_be_primary,
                    sort_order=next_sort_order + idx,
                )
                created_images.append(img)

            _sync_primary_image_url(product)

        return Response(
            {
                'message': f'{len(created_images)} image(s) uploaded successfully.',
                'images': ProductImageSerializer(product.images.all(), many=True).data,
                'primary_image_url': product.image_url,
            },
            status=status.HTTP_201_CREATED,
        )


class SellerProductImageReorderAPIView(APIView):
    permission_classes = [IsApprovedSeller, IsProductOwner]

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, product)

        image_ids = request.data.get('image_ids')
        if not isinstance(image_ids, list):
            return Response(
                {'detail': 'image_ids must be a list of image IDs.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for order, img_id in enumerate(image_ids):
                ProductImage.objects.filter(pk=img_id, product=product).update(sort_order=order)

        return Response(
            {
                'message': 'Image order updated.',
                'images': ProductImageSerializer(product.images.all(), many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class SellerProductImagePrimaryAPIView(APIView):
    permission_classes = [IsApprovedSeller, IsProductOwner]

    def patch(self, request, pk, image_id):
        product = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, product)

        image = get_object_or_404(ProductImage, pk=image_id, product=product)

        with transaction.atomic():
            product.images.update(is_primary=False)
            image.is_primary = True
            image.save(update_fields=['is_primary'])
            _sync_primary_image_url(product)

        return Response(
            {
                'message': 'Primary product image updated.',
                'images': ProductImageSerializer(product.images.all(), many=True).data,
                'primary_image_url': product.image_url,
            },
            status=status.HTTP_200_OK,
        )


class SellerProductImageDetailAPIView(APIView):
    permission_classes = [IsApprovedSeller, IsProductOwner]

    def patch(self, request, pk, image_id):
        product = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, product)

        image = get_object_or_404(ProductImage, pk=image_id, product=product)
        if 'alt_text' in request.data:
            image.alt_text = str(request.data['alt_text'])[:200]
            image.save(update_fields=['alt_text'])

        return Response(
            {
                'message': 'Image details updated.',
                'images': ProductImageSerializer(product.images.all(), many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, pk, image_id):
        product = get_object_or_404(Product, pk=pk)
        self.check_object_permissions(request, product)

        image = get_object_or_404(ProductImage, pk=image_id, product=product)
        was_primary = image.is_primary
        public_id = image.public_id

        with transaction.atomic():
            image.delete()
            if was_primary:
                next_img = product.images.first()
                if next_img:
                    next_img.is_primary = True
                    next_img.save(update_fields=['is_primary'])
            _sync_primary_image_url(product)

        delete_product_image(public_id)

        return Response(
            {
                'message': 'Product image removed.',
                'images': ProductImageSerializer(product.images.all(), many=True).data,
                'primary_image_url': product.image_url,
            },
            status=status.HTTP_200_OK,
        )


class SellerOrderListAPIView(generics.ListAPIView):
    serializer_class = SellerSubOrderSerializer
    permission_classes = [IsApprovedSeller]

    def get_queryset(self):
        qs = (
            SellerSubOrder.objects.filter(seller=self.request.user)
            .select_related('order')
            .prefetch_related('items__product')
            .order_by('-created_at')
        )
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(fulfillment_status=status_filter)
        return qs


class SellerOrderStatusUpdateAPIView(APIView):
    permission_classes = [IsApprovedSeller]

    def patch(self, request, pk):
        suborder = get_object_or_404(SellerSubOrder, pk=pk, seller=request.user)
        if suborder.fulfillment_status == SellerSubOrder.FulfillmentStatus.CANCELLED:
            return Response(
                {'detail': 'Cancelled suborders cannot be updated.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_status = request.data.get('fulfillment_status')
        allowed_statuses = {
            SellerSubOrder.FulfillmentStatus.CONFIRMED,
            SellerSubOrder.FulfillmentStatus.PACKED,
            SellerSubOrder.FulfillmentStatus.SHIPPED,
            SellerSubOrder.FulfillmentStatus.DELIVERED,
        }
        if new_status and new_status not in allowed_statuses:
            return Response(
                {'detail': 'Invalid fulfillment status.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            if new_status:
                suborder.fulfillment_status = new_status
            if 'tracking_number' in request.data:
                suborder.tracking_number = str(request.data['tracking_number'])[:100]
            if 'seller_notes' in request.data:
                suborder.seller_notes = str(request.data['seller_notes'])
            suborder.save()

            parent = suborder.order
            prev_parent_status = parent.order_status
            statuses = list(parent.suborders.values_list('fulfillment_status', flat=True))
            if statuses and all(s == SellerSubOrder.FulfillmentStatus.DELIVERED for s in statuses):
                parent.order_status = Order.OrderStatus.DELIVERED
                if parent.payment_method == Order.PaymentMethod.COD:
                    parent.payment_status = Order.PaymentStatus.PAID
                parent.save(update_fields=['order_status', 'payment_status', 'updated_at'])
                if prev_parent_status != Order.OrderStatus.DELIVERED:
                    transaction.on_commit(
                        lambda p=parent: send_customer_status_email(p, 'DELIVERED')
                    )
            elif statuses and all(
                s in (SellerSubOrder.FulfillmentStatus.SHIPPED, SellerSubOrder.FulfillmentStatus.DELIVERED)
                for s in statuses
            ):
                parent.order_status = Order.OrderStatus.SHIPPED
                parent.save(update_fields=['order_status', 'updated_at'])
                if prev_parent_status != Order.OrderStatus.SHIPPED:
                    trk = suborder.tracking_number
                    transaction.on_commit(
                        lambda p=parent, t=trk: send_customer_status_email(p, 'SHIPPED', t)
                    )
            elif SellerSubOrder.FulfillmentStatus.PACKED in statuses:
                if parent.order_status in (Order.OrderStatus.PENDING, Order.OrderStatus.CONFIRMED):
                    parent.order_status = Order.OrderStatus.PROCESSING
                    parent.save(update_fields=['order_status', 'updated_at'])

        return Response(SellerSubOrderSerializer(suborder).data, status=status.HTTP_200_OK)


class SellerAnalyticsAPIView(APIView):
    permission_classes = [IsApprovedSeller]

    def get(self, request):
        suborders_qs = SellerSubOrder.objects.filter(seller=request.user).exclude(
            fulfillment_status=SellerSubOrder.FulfillmentStatus.CANCELLED
        )
        paid_revenue = (
            suborders_qs.filter(order__payment_status=Order.PaymentStatus.PAID)
            .aggregate(total=Sum('total_amount'))['total']
            or 0
        )
        cod_pending_revenue = (
            suborders_qs.filter(
                order__payment_method=Order.PaymentMethod.COD,
                order__payment_status=Order.PaymentStatus.PENDING,
            ).aggregate(total=Sum('total_amount'))['total']
            or 0
        )
        top_products = list(
            OrderItem.objects.filter(seller=request.user)
            .exclude(order__order_status=Order.OrderStatus.CANCELLED)
            .values('product_id', 'product_name')
            .annotate(units_sold=Sum('quantity'), revenue=Sum('line_total'))
            .order_by('-units_sold')[:5]
        )

        return Response(
            {
                'paid_revenue': f'{paid_revenue:.2f}',
                'cod_pending_revenue': f'{cod_pending_revenue:.2f}',
                'total_orders': suborders_qs.count(),
                'top_products': [
                    {
                        'product_id': row['product_id'],
                        'product_name': row['product_name'],
                        'units_sold': row['units_sold'] or 0,
                        'revenue': f"{(row['revenue'] or 0):.2f}",
                    }
                    for row in top_products
                ],
            }
        )


class SellerCustomerReviewsAPIView(APIView):
    permission_classes = [IsApprovedSeller]

    def get(self, request):
        product_reviews = ProductReview.objects.filter(
            product__seller=request.user
        ).select_related('product', 'user')
        store_reviews = SellerReview.objects.filter(
            seller_profile=request.user.seller_profile
        ).select_related('user', 'seller_profile')

        return Response(
            {
                'product_reviews': ProductReviewSerializer(product_reviews, many=True).data,
                'store_reviews': SellerReviewSerializer(store_reviews, many=True).data,
            }
        )
