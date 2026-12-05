from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import WishlistItem
from .serializers import WishlistItemSerializer


class WishlistAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wishlist = WishlistItem.objects.filter(
            user=request.user
        ).select_related(
            'product',
            'product__category'
        ).prefetch_related('product__images')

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