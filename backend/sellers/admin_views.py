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
from orders.models import Order, OrderItem
from orders.serializers import OrderSerializer
from orders.services import CheckoutError, cancel_customer_order
from products.models import Product
from .models import SellerProfile
from .serializers import (
    AdminCategorySerializer,
    AdminProductSerializer,
    AdminProductStatusSerializer,
    AdminSellerProfileSerializer,
    AdminSellerStatusSerializer,
    AdminUserListSerializer,
)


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

        return Response(AdminSellerProfileSerializer(seller).data, status=status.HTTP_200_OK)


class AdminProductListAPIView(generics.ListAPIView):
    serializer_class = AdminProductSerializer
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        qs = (
            Product.objects.select_related('category', 'seller', 'seller__seller_profile')
            .prefetch_related('images')
            .order_by('-created_at')
        )
        approval_status = self.request.query_params.get('approval_status')
        if approval_status:
            qs = qs.filter(approval_status=approval_status)

        seller_id = self.request.query_params.get('seller')
        if seller_id:
            qs = qs.filter(seller_id=seller_id)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(seller__seller_profile__business_name__icontains=search)
            )
        return qs


class AdminProductStatusUpdateAPIView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = AdminProductStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if 'approval_status' in data:
            product.approval_status = data['approval_status']
            if data['approval_status'] == Product.ApprovalStatus.APPROVED:
                product.rejection_reason = ''
        if 'rejection_reason' in data and product.approval_status == Product.ApprovalStatus.REJECTED:
            product.rejection_reason = data['rejection_reason'].strip()
        if 'is_active' in data:
            product.is_active = data['is_active']
        if 'is_featured' in data:
            product.is_featured = data['is_featured']

        product.save()
        return Response(AdminProductSerializer(product).data, status=status.HTTP_200_OK)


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
