from django.db.models import Prefetch
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from products.models import ProductImage
from .models import WishlistItem
from .serializers import WishlistItemSerializer


def _wishlist_queryset(user):
    return WishlistItem.objects.filter(user=user).select_related(
        'product',
        'product__category',
        'product__seller',
        'product__seller__seller_profile',
    ).prefetch_related(
        Prefetch('product__images', queryset=ProductImage.objects.order_by('sort_order', 'id')),
        'product__reviews',
    )


class WishlistAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wishlist = _wishlist_queryset(request.user)
        serializer = WishlistItemSerializer(wishlist, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = WishlistItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        product = serializer.validated_data['product']

        wishlist_item, created = WishlistItem.objects.get_or_create(
            user=request.user,
            product=product
        )
        wishlist_item = _wishlist_queryset(request.user).get(pk=wishlist_item.pk)

        response_serializer = WishlistItemSerializer(wishlist_item)

        if created:
            return Response(
                response_serializer.data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            {
                'message': 'This product is already in your wishlist.',
                'item': response_serializer.data
            },
            status=status.HTTP_200_OK
        )


class RemoveWishlistItemAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, product_id):
        try:
            item = WishlistItem.objects.get(
                user=request.user,
                product_id=product_id
            )
        except WishlistItem.DoesNotExist:
            return Response(
                {'error': 'Wishlist item not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        item.delete()

        return Response(
            {'message': 'Product removed from wishlist.'},
            status=status.HTTP_200_OK
        )
