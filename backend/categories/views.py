from django.db.models import Count, Q

from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Category
from .serializers import CategorySerializer


class CategoryListAPIView(generics.ListAPIView):

    serializer_class = CategorySerializer
    permission_classes = [AllowAny]

    def get_queryset(self):

        queryset = Category.objects.filter(
            is_active=True
        ).annotate(
            product_count=Count(
                'products',
                filter=Q(
                    products__is_active=True,
                    products__approval_status='APPROVED',
                ),
                distinct=True,
            )
        )

        return queryset.order_by('name')


class CategoryDetailAPIView(generics.RetrieveAPIView):

    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'

    def get_queryset(self):
        return Category.objects.filter(
            is_active=True
        ).annotate(
            product_count=Count(
                'products',
                filter=Q(
                    products__is_active=True,
                    products__approval_status='APPROVED',
                ),
                distinct=True,
            )
        )
