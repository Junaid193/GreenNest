from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from products.models import Product
from .models import Cart, CartItem
from .serializers import CartSerializer, CartItemSerializer


class CartDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)


class AddToCartAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CartItemSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)

        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']

        with transaction.atomic():
            # Lock the product while checking and updating its cart quantity.
            product = Product.objects.select_for_update().get(
                pk=product.pk,
                is_active=True
            )

            cart, created = Cart.objects.get_or_create(user=request.user)

            item = CartItem.objects.select_for_update().filter(
                cart=cart,
                product=product
            ).first()

            existing_quantity = item.quantity if item else 0
            new_quantity = existing_quantity + quantity

            if product.stock_quantity <= 0:
                return Response(
                    {'product_id': 'This product is currently out of stock.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if new_quantity > product.stock_quantity:
                return Response(
                    {
                        'quantity': (
                            f'Only {product.stock_quantity} units are '
                            f'available. You already have '
                            f'{existing_quantity} in your cart.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if item:
                item.quantity = new_quantity
                item.save(update_fields=['quantity', 'updated_at'])
            else:
                CartItem.objects.create(
                    cart=cart,
                    product=product,
                    quantity=quantity
                )

        return Response(
            CartSerializer(cart).data,
            status=status.HTTP_201_CREATED
        )


class UpdateCartItemAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        with transaction.atomic():
            try:
                item = CartItem.objects.select_for_update().get(
                    pk=pk,
                    cart__user=request.user
                )
            except CartItem.DoesNotExist:
                return Response(
                    {'error': 'Cart item not found'},
                    status=status.HTTP_404_NOT_FOUND
                )

            Product.objects.select_for_update().get(pk=item.product_id)

            serializer = CartItemSerializer(
                item,
                data=request.data,
                partial=True,
                context={'request': request}
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()

            cart = item.cart

        return Response(CartSerializer(cart).data)


class RemoveCartItemAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        try:
            item = CartItem.objects.get(
                pk=pk,
                cart__user=request.user
            )
        except CartItem.DoesNotExist:
            return Response(
                {'error': 'Cart item not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        cart = item.cart
        item.delete()

        return Response(CartSerializer(cart).data)


class ClearCartAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        cart.items.all().delete()

        return Response({
            'message': 'Cart cleared successfully'
        })