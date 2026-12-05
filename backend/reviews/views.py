from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import Order, OrderItem
from products.models import Product
from sellers.models import SellerProfile
from .models import ProductReview, SellerReview
from .serializers import ProductReviewSerializer, SellerReviewSerializer


def _has_verified_product_purchase(user, product: Product) -> bool:
    return OrderItem.objects.filter(
        order__user=user,
        product=product,
    ).filter(
        Q(order__payment_status=Order.PaymentStatus.PAID)
        | Q(
            order__order_status__in=(
                Order.OrderStatus.CONFIRMED,
                Order.OrderStatus.PROCESSING,
                Order.OrderStatus.SHIPPED,
                Order.OrderStatus.DELIVERED,
            )
        )
    ).exclude(order__order_status=Order.OrderStatus.CANCELLED).exists()


def _has_verified_seller_purchase(user, seller_profile: SellerProfile) -> bool:
    return OrderItem.objects.filter(
        order__user=user,
        seller=seller_profile.user,
    ).filter(
        Q(order__payment_status=Order.PaymentStatus.PAID)
        | Q(
            order__order_status__in=(
                Order.OrderStatus.CONFIRMED,
                Order.OrderStatus.PROCESSING,
                Order.OrderStatus.SHIPPED,
                Order.OrderStatus.DELIVERED,
            )
        )
    ).exclude(order__order_status=Order.OrderStatus.CANCELLED).exists()


class ProductReviewListCreateAPIView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return [AllowAny()]

    def get(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        reviews = ProductReview.objects.filter(product=product).select_related('user')
        agg = reviews.aggregate(avg=Avg('rating'))
        can_review = (
            request.user.is_authenticated
            and _has_verified_product_purchase(request.user, product)
        )
        return Response(
            {
                'average_rating': round(float(agg['avg']), 1) if agg['avg'] else 0,
                'review_count': reviews.count(),
                'can_review': can_review,
                'results': ProductReviewSerializer(reviews, many=True).data,
            }
        )

    def post(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        if not _has_verified_product_purchase(request.user, product):
            return Response(
                {'detail': 'Only verified purchasers of this plant can submit a review.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        existing = ProductReview.objects.filter(product=product, user=request.user).first()
        serializer = ProductReviewSerializer(existing, data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save(
            product=product,
            user=request.user,
            is_verified_purchase=True,
        )
        return Response(
            ProductReviewSerializer(review).data,
            status=status.HTTP_200_OK if existing else status.HTTP_201_CREATED,
        )


class SellerReviewListCreateAPIView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated()]
        return [AllowAny()]

    def get(self, request, business_slug):
        seller_profile = get_object_or_404(SellerProfile, business_slug=business_slug)
        reviews = SellerReview.objects.filter(seller_profile=seller_profile).select_related('user')
        agg = reviews.aggregate(avg=Avg('rating'))
        can_review = (
            request.user.is_authenticated
            and _has_verified_seller_purchase(request.user, seller_profile)
        )
        return Response(
            {
                'average_rating': round(float(agg['avg']), 1) if agg['avg'] else 0,
                'review_count': reviews.count(),
                'can_review': can_review,
                'results': SellerReviewSerializer(reviews, many=True).data,
            }
        )

    def post(self, request, business_slug):
        seller_profile = get_object_or_404(SellerProfile, business_slug=business_slug)
        if not _has_verified_seller_purchase(request.user, seller_profile):
            return Response(
                {'detail': 'Only verified customers who ordered from this nursery can leave a store review.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        existing = SellerReview.objects.filter(
            seller_profile=seller_profile,
            user=request.user,
        ).first()
        serializer = SellerReviewSerializer(existing, data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save(
            seller_profile=seller_profile,
            user=request.user,
            is_verified_purchase=True,
        )
        return Response(
            SellerReviewSerializer(review).data,
            status=status.HTTP_200_OK if existing else status.HTTP_201_CREATED,
        )
