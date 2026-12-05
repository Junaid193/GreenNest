
from django.db.models import Q

from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Product
from .serializers import ProductSerializer


class ProductListAPIView(generics.ListAPIView):

    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):

        queryset = Product.objects.filter(
            is_active=True
        ).select_related(
            'category'
        ).prefetch_related(
            'images'
        )

        # Search products
        search = self.request.query_params.get('search')

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(scientific_name__icontains=search) |
                Q(description__icontains=search)
            )

        # Filter by category slug
        category = self.request.query_params.get('category')

        if category:
            queryset = queryset.filter(
                category__slug=category
            )

        # Filter featured products
        featured = self.request.query_params.get('featured')

        if featured == 'true':
            queryset = queryset.filter(is_featured=True)

        return queryset.order_by('-created_at')


class ProductDetailAPIView(generics.RetrieveAPIView):

    queryset = Product.objects.filter(
        is_active=True
    ).select_related(
        'category'
    ).prefetch_related(
        'images'
    )

    serializer_class = ProductSerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'
