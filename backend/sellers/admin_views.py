import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole
from categories.models import Category
from orders.emails import send_customer_status_email
from orders.models import Order, OrderItem, SellerSubOrder
from orders.serializers import OrderSerializer, SellerSubOrderSerializer
from orders.services import CheckoutError, cancel_customer_order
from products.models import Product, ProductImage
from reviews.models import ProductReview, SellerReview
from reviews.serializers import ProductReviewSerializer, SellerReviewSerializer
from .cloudinary_service import delete_product_image
from .models import SellerNotice, SellerProfile
from .serializers import (
    AdminCategorySerializer,
    AdminProductSerializer,
    AdminProductStatusSerializer,
    AdminProductWriteSerializer,
    AdminSellerNoticeCreateSerializer,
    AdminSellerNoticeSerializer,
    AdminSellerProfileSerializer,
    AdminSellerStatusSerializer,
    AdminUserListSerializer,
)
from .views import (
    SellerProductImageDetailAPIView,
    SellerProductImagePrimaryAPIView,
    SellerProductImageReorderAPIView,
    SellerProductImageUploadAPIView,
)

logger = logging.getLogger(__name__)


class AdminOverviewAPIView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        total_revenue = (
            Order.objects.exclude(order_status=Order.OrderStatus.CANCELLED)
            .filter(
                Q(payment_status=Order.PaymentStatus.PAID)
                | Q(payment_method=Order.PaymentMethod.COD)
            )
            .aggregate(total=Sum('total_amount'))['total']
            or 0
        )

        seller_products_qs = Product.objects.filter(seller__isnull=False)

        return Response(
            {
                'sellers': {
                    'total': SellerProfile.objects.count(),
                    'pending': SellerProfile.objects.filter(
                        approval_status=SellerProfile.ApprovalStatus.PENDING
                    ).count(),
                    'approved': SellerProfile.objects.filter(
                        approval_status=SellerProfile.ApprovalStatus.APPROVED
                    ).count(),
                    'rejected': SellerProfile.objects.filter(
                        approval_status=SellerProfile.ApprovalStatus.REJECTED
                    ).count(),
                    'suspended': SellerProfile.objects.filter(
                        approval_status=SellerProfile.ApprovalStatus.SUSPENDED
                    ).count(),
                    # "Seller stores" are seller profiles/storefronts in the system.
                    'total_stores': SellerProfile.objects.count(),
                    'total_products_listed': seller_products_qs.count(),
                },
                'products': {
                    'total': Product.objects.count(),
                    'pending': Product.objects.filter(
                        approval_status=Product.ApprovalStatus.PENDING
                    ).count(),
                    'approved': Product.objects.filter(
                        approval_status=Product.ApprovalStatus.APPROVED
                    ).count(),
                    'rejected': Product.objects.filter(
                        approval_status=Product.ApprovalStatus.REJECTED
                    ).count(),
                },
                'users': {
                    'customers': User.objects.filter(role=User.Role.CUSTOMER).count(),
                    'sellers': User.objects.filter(role=User.Role.SELLER).count(),
                    'admins': User.objects.filter(role=User.Role.ADMIN).count(),
                },
                'categories_count': Category.objects.count(),
                'orders_count': Order.objects.count(),
                'total_revenue': f'{total_revenue:.2f}',
            }
        )


class AdminSellerListAPIView(generics.ListAPIView):
    serializer_class = AdminSellerProfileSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = SellerProfile.objects.select_related('user').annotate(
            annotated_product_count=Count('user__products', distinct=True)
        ).order_by('-created_at')
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(approval_status=status_filter)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(business_name__icontains=search)
                | Q(seller_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__username__icontains=search)
            )
        return qs


class AdminSellerStatusUpdateAPIView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        seller = get_object_or_404(SellerProfile, pk=pk)
        serializer = AdminSellerStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data['approval_status']
        reason = serializer.validated_data.get('rejection_reason', '').strip()

        if new_status == SellerProfile.ApprovalStatus.REJECTED and not reason:
            return Response({'detail': 'A rejection reason is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if new_status == SellerProfile.ApprovalStatus.SUSPENDED and not reason:
            return Response({'detail': 'A suspension reason is required.'}, status=status.HTTP_400_BAD_REQUEST)

        seller.approval_status = new_status
        seller.rejection_reason = reason if new_status in ('REJECTED', 'SUSPENDED') else ''
        seller.reviewed_by = request.user
        seller.reviewed_at = timezone.now()
        seller.save(
            update_fields=[
                'approval_status',
                'rejection_reason',
                'reviewed_by',
                'reviewed_at',
                'updated_at',
            ]
        )

        # Grant seller role on the same (possibly pre-existing customer) account
        # upon approval so seller access works without a separate account.
        # Do not demote on rejection/suspension (preserves account history) and
        # never touch admin/staff accounts.
        seller_user = seller.user
        if (
            new_status == SellerProfile.ApprovalStatus.APPROVED
            and seller_user.role not in (User.Role.ADMIN,)
        ):
            if seller_user.role != User.Role.SELLER:
                seller_user.role = User.Role.SELLER
                seller_user.save(update_fields=['role'])

        return Response(AdminSellerProfileSerializer(seller).data, status=status.HTTP_200_OK)


def _admin_product_queryset():
    return (
        Product.objects.select_related('category', 'seller', 'seller__seller_profile')
        .prefetch_related('images')
        .order_by('-created_at')
    )


class AdminProductListAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return AdminProductWriteSerializer
        return AdminProductSerializer

    def get_queryset(self):
        qs = _admin_product_queryset()
        approval_status = self.request.query_params.get('approval_status')
        if approval_status:
            qs = qs.filter(approval_status=approval_status)

        seller_id = self.request.query_params.get('seller')
        if seller_id == 'platform':
            qs = qs.filter(seller__isnull=True)
        elif seller_id:
            qs = qs.filter(seller_id=seller_id)

        category_id = self.request.query_params.get('category')
        if category_id:
            qs = qs.filter(category_id=category_id)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(seller__seller_profile__business_name__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        return Response(
            AdminProductSerializer(product).data,
            status=status.HTTP_201_CREATED,
        )


class AdminProductDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdminRole]
    queryset = _admin_product_queryset()

    def get_serializer_class(self):
        return AdminProductWriteSerializer

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        if getattr(instance, '_prefetched_objects_cache', None):
            instance._prefetched_objects_cache = {}
        return Response(AdminProductSerializer(instance).data, status=status.HTTP_200_OK)

    def perform_destroy(self, instance):
        public_ids = list(
            instance.images.exclude(public_id='').values_list('public_id', flat=True)
        )
        super().perform_destroy(instance)
        for public_id in public_ids:
            delete_product_image(public_id)


class AdminProductStatusUpdateAPIView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = AdminProductStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if 'approval_status' in data:
            product.approval_status = data['approval_status']
            if data['approval_status'] != Product.ApprovalStatus.REJECTED:
                product.rejection_reason = ''
        if 'rejection_reason' in data and product.approval_status == Product.ApprovalStatus.REJECTED:
            product.rejection_reason = data['rejection_reason'].strip()
        if (
            product.approval_status == Product.ApprovalStatus.REJECTED
            and not product.rejection_reason.strip()
        ):
            return Response(
                {'rejection_reason': 'A rejection reason is required for rejected products.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if 'is_active' in data:
            product.is_active = data['is_active']
        if 'is_featured' in data:
            product.is_featured = data['is_featured']

        product.save()
        return Response(AdminProductSerializer(product).data, status=status.HTTP_200_OK)


class AdminProductImageUploadAPIView(SellerProductImageUploadAPIView):
    """Admin image upload; reuses the seller Cloudinary/ProductImage workflow."""

    permission_classes = [IsAdminRole]


class AdminProductImageReorderAPIView(SellerProductImageReorderAPIView):
    permission_classes = [IsAdminRole]


class AdminProductImagePrimaryAPIView(SellerProductImagePrimaryAPIView):
    permission_classes = [IsAdminRole]


class AdminProductImageDetailAPIView(SellerProductImageDetailAPIView):
    permission_classes = [IsAdminRole]


class AdminCategoryListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = AdminCategorySerializer
    permission_classes = [IsAdminRole]
    queryset = Category.objects.all().order_by('name')


class AdminCategoryDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AdminCategorySerializer
    permission_classes = [IsAdminRole]
    queryset = Category.objects.all()


class AdminUserListAPIView(generics.ListAPIView):
    serializer_class = AdminUserListSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = User.objects.select_related('seller_profile').order_by('-date_joined')
        role = self.request.query_params.get('role')
        if role:
            qs = qs.filter(role=role)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
            )
        return qs


class AdminUserStatusUpdateAPIView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        target_user = get_object_or_404(User, pk=pk)
        if target_user.pk == request.user.pk:
            return Response(
                {'detail': 'You cannot deactivate your own administrator account.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if target_user.is_superuser or target_user.is_staff:
            return Response(
                {'detail': 'Django staff and superuser accounts can only be managed via Django Admin.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        is_active = request.data.get('is_active')
        if not isinstance(is_active, bool):
            return Response(
                {'detail': 'is_active must be a boolean.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target_user.is_active = is_active
        target_user.save(update_fields=['is_active'])
        return Response(AdminUserListSerializer(target_user).data, status=status.HTTP_200_OK)


class AdminOrderListAPIView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = (
            Order.objects.select_related('user', 'payment')
            .prefetch_related('suborders__items__product', 'items__product')
            .order_by('-created_at')
        )
        order_status = self.request.query_params.get('order_status')
        if order_status:
            qs = qs.filter(order_status=order_status)
        payment_status = self.request.query_params.get('payment_status')
        if payment_status:
            qs = qs.filter(payment_status=payment_status)
        return qs


class AdminOrderStatusUpdateAPIView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        new_status = request.data.get('order_status')
        if new_status == Order.OrderStatus.CANCELLED:
            try:
                updated = cancel_customer_order(
                    order=order,
                    reason=request.data.get('reason', 'Cancelled by administrator'),
                )
            except CheckoutError as err:
                return Response({'detail': err.detail}, status=err.status_code)
            return Response(OrderSerializer(updated).data, status=status.HTTP_200_OK)

        prev_order_status = order.order_status
        prev_payment_status = order.payment_status

        if new_status:
            if new_status not in Order.OrderStatus.values:
                return Response({'detail': 'Invalid order status.'}, status=status.HTTP_400_BAD_REQUEST)
            order.order_status = new_status
        if 'payment_status' in request.data:
            ps = request.data['payment_status']
            if ps in Order.PaymentStatus.values:
                order.payment_status = ps
        order.save()

        if order.order_status in (Order.OrderStatus.SHIPPED, Order.OrderStatus.DELIVERED) and order.order_status != prev_order_status:
            send_customer_status_email(order, order.order_status)
        if order.payment_status == Order.PaymentStatus.REFUNDED and prev_payment_status != Order.PaymentStatus.REFUNDED:
            send_customer_status_email(order, 'REFUNDED')

        return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)


class AdminAnalyticsAPIView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        active_orders = Order.objects.exclude(order_status=Order.OrderStatus.CANCELLED)
        total_revenue = (
            active_orders.filter(
                Q(payment_status=Order.PaymentStatus.PAID)
                | Q(payment_method=Order.PaymentMethod.COD)
            ).aggregate(total=Sum('total_amount'))['total']
            or 0
        )

        best_selling = list(
            OrderItem.objects.exclude(order__order_status=Order.OrderStatus.CANCELLED)
            .values('product_id', 'product_name')
            .annotate(units_sold=Sum('quantity'), revenue=Sum('line_total'))
            .order_by('-units_sold')[:5]
        )

        trends = list(
            active_orders.annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(orders=Count('id'), revenue=Sum('total_amount'))
            .order_by('day')[:14]
        )

        return Response(
            {
                'total_revenue': f'{total_revenue:.2f}',
                'total_orders': Order.objects.count(),
                'paid_orders': Order.objects.filter(payment_status=Order.PaymentStatus.PAID).count(),
                'best_selling_plants': [
                    {
                        'product_id': row['product_id'],
                        'product_name': row['product_name'],
                        'units_sold': row['units_sold'] or 0,
                        'revenue': f"{(row['revenue'] or 0):.2f}",
                    }
                    for row in best_selling
                ],
                'sales_trends': [
                    {
                        'date': str(row['day']),
                        'orders': row['orders'],
                        'revenue': f"{(row['revenue'] or 0):.2f}",
                    }
                    for row in trends
                ],
            }
        )

class AdminSellerDetailAPIView(APIView):
    """Full seller/store detail for superadmin review & monitoring."""
    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        seller = get_object_or_404(
            SellerProfile.objects.select_related('user', 'reviewed_by'),
            pk=pk,
        )

        products_qs = Product.objects.filter(seller=seller.user)
        suborders_qs = (
            SellerSubOrder.objects.filter(seller=seller.user)
            .select_related('order', 'order__user')
            .prefetch_related('items__product')
            .order_by('-created_at')
        )

        sales_qs = (
            suborders_qs.exclude(fulfillment_status=SellerSubOrder.FulfillmentStatus.CANCELLED)
            .filter(
                Q(order__payment_status=Order.PaymentStatus.PAID)
                | Q(order__payment_method=Order.PaymentMethod.COD)
            )
        )

        stats = {
            'total_products': products_qs.count(),
            'approved_products': products_qs.filter(approval_status=Product.ApprovalStatus.APPROVED).count(),
            'pending_products': products_qs.filter(approval_status=Product.ApprovalStatus.PENDING).count(),
            'rejected_products': products_qs.filter(approval_status=Product.ApprovalStatus.REJECTED).count(),
            'total_orders': suborders_qs.count(),
            'pending_orders': suborders_qs.filter(
                fulfillment_status__in=(
                    SellerSubOrder.FulfillmentStatus.PENDING,
                    SellerSubOrder.FulfillmentStatus.CONFIRMED,
                    SellerSubOrder.FulfillmentStatus.PACKED,
                )
            ).count(),
            'completed_orders': suborders_qs.filter(
                fulfillment_status=SellerSubOrder.FulfillmentStatus.DELIVERED
            ).count(),
            'cancelled_orders': suborders_qs.filter(
                fulfillment_status=SellerSubOrder.FulfillmentStatus.CANCELLED
            ).count(),
            'total_sales': f"{(sales_qs.aggregate(total=Sum('total_amount'))['total'] or 0):.2f}",
        }

        recent_products = AdminProductSerializer(
            products_qs.select_related('category', 'seller', 'seller__seller_profile')
            .prefetch_related('images')
            .order_by('-created_at')[:20],
            many=True,
        ).data
        recent_orders = SellerSubOrderSerializer(suborders_qs[:10], many=True).data

        seller_reviews = SellerReview.objects.filter(seller_profile=seller).select_related('user').order_by('-created_at')[:20]
        product_reviews = (
            ProductReview.objects.filter(product__seller=seller.user)
            .select_related('user', 'product')
            .order_by('-created_at')[:20]
        )
        notices = SellerNotice.objects.filter(seller=seller).select_related('created_by')[:20]

        return Response({
            'seller': AdminSellerProfileSerializer(seller).data,
            'stats': stats,
            'products': recent_products,
            'orders': recent_orders,
            'seller_reviews': SellerReviewSerializer(seller_reviews, many=True).data,
            'product_reviews': ProductReviewSerializer(product_reviews, many=True).data,
            'notices': AdminSellerNoticeSerializer(notices, many=True).data,
        })


class AdminSellerNoticeListCreateAPIView(generics.ListCreateAPIView):
    """Per-seller administrative notices.

    The notice is a single in-app record tied to exactly one SellerProfile.
    Bulk/all-seller broadcasts are not supported by this endpoint, so a notice
    can only target the seller identified in the URL.
    """

    permission_classes = [IsAdminRole]

    def get_queryset(self):
        seller = get_object_or_404(SellerProfile, pk=self.kwargs['pk'])
        return SellerNotice.objects.filter(seller=seller).select_related('created_by', 'seller').order_by('-created_at')

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return AdminSellerNoticeCreateSerializer
        return AdminSellerNoticeSerializer

    @staticmethod
    def _recipient_for(seller):
        """Resolve at most one valid, de-duplicated recipient address.

        The seller's business email is preferred over the linked account email.
        Matching addresses are collapsed so a single notice never produces
        duplicate deliveries to the same mailbox.
        """
        candidates = (
            (seller.business_email or '').strip(),
            (seller.user.email or '').strip(),
        )
        seen = set()
        for candidate in candidates:
            if not candidate:
                continue
            normalized = candidate.lower()
            if normalized in seen:
                continue
            seen.add(normalized)
            try:
                validate_email(candidate)
            except DjangoValidationError:
                # An invalid preferred address must not silently fall through
                # to a different mailbox; report the invalid recipient instead.
                return candidate, False
            return candidate, True
        return '', False

    @staticmethod
    def _delivery_result(recipient, valid_recipient, sent_count=None, error=None):
        """Build an honest delivery report for a saved notice."""
        result = {
            'attempted': False,
            'delivered': False,
            'recipient': recipient or None,
            'channel': 'in_app_record_only',
            'status': 'not_attempted',
        }
        if not recipient:
            result['status'] = 'no_recipient'
            return result

        result['attempted'] = True
        result['channel'] = 'email'
        if not valid_recipient:
            # The selected recipient was present but malformed, so email
            # delivery was attempted/blocked rather than silently skipped.
            result['status'] = 'invalid_recipient'
            return result

        if error is not None:
            # Log only the exception class; never expose SMTP/API details or
            # credentials in an API response.
            logger.warning(
                'Seller notice email delivery failed (%s).',
                error.__class__.__name__,
            )
            result['status'] = 'error'
        elif sent_count is None:
            result['status'] = 'failed'
        elif sent_count > 0:
            result['delivered'] = True
            result['status'] = 'accepted'
        else:
            result['status'] = 'zero_messages'
        return result

    def create(self, request, *args, **kwargs):
        seller = get_object_or_404(SellerProfile, pk=self.kwargs['pk'])
        serializer = AdminSellerNoticeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Persist first. A delivery failure must never erase the in-app notice.
        notice = serializer.save(seller=seller, created_by=request.user)

        recipient, valid_recipient = self._recipient_for(seller)
        sent_count = None
        error = None
        if recipient and valid_recipient:
            try:
                from django.core.mail import send_mail
                # fail_silently=False ensures backend exceptions surface here;
                # they are recorded in the response but do not roll back the notice.
                sent_count = send_mail(
                    subject=f"[GreenNest] {notice.title}",
                    message=notice.message,
                    from_email=None,
                    recipient_list=[recipient],
                    fail_silently=False,
                )
            except Exception as exc:
                error = exc

        data = AdminSellerNoticeSerializer(notice).data
        data['delivery'] = self._delivery_result(
            recipient,
            valid_recipient,
            sent_count=sent_count,
            error=error,
        )
        return Response(data, status=status.HTTP_201_CREATED)
