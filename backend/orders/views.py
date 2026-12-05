import hashlib
import hmac
import json

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from cart.models import Cart
from .models import Order
from .serializers import (
    CheckoutCreateSerializer,
    OrderSerializer,
    RazorpayFailureSerializer,
    RazorpayVerifySerializer,
)
from .services import (
    CheckoutError,
    calculate_cart_pricing,
    cancel_customer_order,
    confirm_razorpay_payment,
    create_checkout_order,
    mark_razorpay_payment_failed,
)


class CheckoutPreviewAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart = Cart.objects.filter(user=request.user).first()
        if not cart:
            return Response(
                {'detail': 'Your cart is empty.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            pricing = calculate_cart_pricing(cart)
        except CheckoutError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response(
            {
                'subtotal': str(pricing['subtotal']),
                'discount_amount': str(pricing['discount_amount']),
                'tax_amount': str(pricing['tax_amount']),
                'delivery_charge': str(pricing['delivery_charge']),
                'total_amount': str(pricing['total_amount']),
                'free_delivery_threshold': str(pricing['free_delivery_threshold']),
                'vendors': [
                    {
                        'seller_store_name': g['seller_store_name'],
                        'subtotal': str(g['subtotal']),
                        'delivery_share': str(g['delivery_share']),
                        'total_amount': str(g['total_amount']),
                        'item_count': sum(ci.quantity for ci, *_ in g['items']),
                    }
                    for g in pricing['vendor_groups']
                ],
            }
        )


class CheckoutCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CheckoutCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order, razorpay_data = create_checkout_order(
                user=request.user,
                address_id=serializer.validated_data['address_id'],
                payment_method=serializer.validated_data['payment_method'],
                idempotency_key=serializer.validated_data.get('idempotency_key', ''),
            )
        except CheckoutError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response(
            {
                'order': OrderSerializer(order).data,
                'razorpay': razorpay_data,
            },
            status=status.HTTP_201_CREATED,
        )


class RazorpayVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = RazorpayVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order = confirm_razorpay_payment(
                razorpay_order_id=serializer.validated_data['razorpay_order_id'],
                razorpay_payment_id=serializer.validated_data['razorpay_payment_id'],
                razorpay_signature=serializer.validated_data['razorpay_signature'],
                user=request.user,
            )
        except CheckoutError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response(
            {
                'message': 'Payment verified and order confirmed.',
                'order': OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )


class RazorpayFailureAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = RazorpayFailureSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order = mark_razorpay_payment_failed(
                razorpay_order_id=serializer.validated_data['razorpay_order_id'],
                reason=serializer.validated_data.get('reason', ''),
                user=request.user,
            )
        except CheckoutError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response({'order': OrderSerializer(order).data}, status=status.HTTP_200_OK)


class RazorpayWebhookAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET
        signature = request.headers.get('X-Razorpay-Signature', '')

        if not webhook_secret:
            return Response(
                {'detail': 'Webhook secret not configured.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        expected = hmac.new(
            webhook_secret.encode('utf-8'),
            request.body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return Response({'detail': 'Invalid webhook signature.'}, status=status.HTTP_400_BAD_REQUEST)

        payload = json.loads(request.body.decode('utf-8') or '{}')
        event = payload.get('event', '')
        entity = payload.get('payload', {}).get('payment', {}).get('entity', {})
        rzp_order_id = entity.get('order_id', '')
        rzp_payment_id = entity.get('id', '')

        if event == 'payment.captured' and rzp_order_id and rzp_payment_id:
            # Verify using internal helper path after valid webhook signature
            sig = hmac.new(
                (settings.RAZORPAY_KEY_SECRET or '').encode('utf-8'),
                f'{rzp_order_id}|{rzp_payment_id}'.encode('utf-8'),
                hashlib.sha256,
            ).hexdigest()
            try:
                confirm_razorpay_payment(
                    razorpay_order_id=rzp_order_id,
                    razorpay_payment_id=rzp_payment_id,
                    razorpay_signature=sig,
                )
            except CheckoutError as err:
                return Response({'detail': err.detail}, status=err.status_code)
        elif event == 'payment.failed' and rzp_order_id:
            try:
                mark_razorpay_payment_failed(
                    razorpay_order_id=rzp_order_id,
                    reason=entity.get('error_description', 'Payment failed'),
                )
            except CheckoutError:
                pass

        return Response({'status': 'ok'}, status=status.HTTP_200_OK)


class CustomerOrderListAPIView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related('suborders__items__product', 'items__product', 'payment')
            .order_by('-created_at')
        )


class CustomerOrderDetailAPIView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'order_number'

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related('suborders__items__product', 'items__product', 'payment')
        )


class CustomerOrderCancelAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        reason = request.data.get('reason', '')

        try:
            updated = cancel_customer_order(order=order, reason=reason)
        except CheckoutError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response(OrderSerializer(updated).data, status=status.HTTP_200_OK)
