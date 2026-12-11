from django.db.models import Avg, Count, Q

from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Product
from .serializers import ProductSerializer


def get_public_approved_products_queryset():
    return (
        Product.objects.filter(
            is_active=True,
            approval_status=Product.ApprovalStatus.APPROVED,
        )
        .filter(
            Q(seller__isnull=True)
            | Q(seller__seller_profile__approval_status='APPROVED')
        )
        .select_related('category', 'seller', 'seller__seller_profile')
        .prefetch_related('images')
        .annotate(avg_rating=Avg('reviews__rating'), reviews_total=Count('reviews', distinct=True))
    )


class ProductListAPIView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = get_public_approved_products_queryset()

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(scientific_name__icontains=search)
                | Q(description__icontains=search)
            )

        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(category__slug=category)

        featured = self.request.query_params.get('featured')
        if featured == 'true':
            queryset = queryset.filter(is_featured=True)

        return queryset.order_by('-created_at')


class ProductDetailAPIView(generics.RetrieveAPIView):
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'

    def get_queryset(self):
        return get_public_approved_products_queryset()
