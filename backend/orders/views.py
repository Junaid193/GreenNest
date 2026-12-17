import json
import logging

from django.conf import settings
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from cart.models import Cart
from .models import Order, OrderItem, SellerSubOrder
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
    verify_razorpay_webhook_signature,
)
from .throttles import PaymentSensitiveThrottle

logger = logging.getLogger(__name__)


class PaymentConfigAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                'key_id': settings.RAZORPAY_KEY_ID,
                'razorpay_enabled': bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET),
                'currency': 'INR',
            }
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
    throttle_classes = [PaymentSensitiveThrottle]

    def post(self, request):
        serializer = CheckoutCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            order, razorpay_data = create_checkout_order(
                user=request.user,
                address_id=serializer.validated_data['address_id'],
                payment_method=serializer.validated_data['payment_method'],
                idempotency_key=serializer.validated_data.get('idempotency_key', ''),
                contact_phone_number=serializer.validated_data.get('contact_phone_number', ''),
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


class RazorpayCreateOrderAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PaymentSensitiveThrottle]

    def post(self, request):
        serializer = CheckoutCreateSerializer(
            data={**request.data, 'payment_method': Order.PaymentMethod.RAZORPAY}
        )
        serializer.is_valid(raise_exception=True)

        try:
            order, razorpay_data = create_checkout_order(
                user=request.user,
                address_id=serializer.validated_data['address_id'],
                payment_method=Order.PaymentMethod.RAZORPAY,
                idempotency_key=serializer.validated_data.get('idempotency_key', ''),
                contact_phone_number=serializer.validated_data.get('contact_phone_number', ''),
            )
        except CheckoutError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response(
            {
                'order': OrderSerializer(order).data,
                'order_number': order.order_number,
                'razorpay': razorpay_data,
                'key_id': razorpay_data['key_id'],
                'razorpay_order_id': razorpay_data['razorpay_order_id'],
                'amount': razorpay_data['amount'],
                'currency': razorpay_data['currency'],
            },
            status=status.HTTP_201_CREATED,
        )


class RazorpayVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PaymentSensitiveThrottle]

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
    throttle_classes = [PaymentSensitiveThrottle]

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
        if not settings.RAZORPAY_WEBHOOK_SECRET:
            logger.error('Razorpay webhook rejected: RAZORPAY_WEBHOOK_SECRET is not configured.')
            return Response(
                {'detail': 'Webhook secret not configured.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        signature = request.headers.get('X-Razorpay-Signature', '')
        body_text = request.body.decode('utf-8')
        if not verify_razorpay_webhook_signature(body_text, signature):
            logger.warning('Razorpay webhook signature verification failed.')
            return Response({'detail': 'Invalid webhook signature.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = json.loads(body_text or '{}')
        except json.JSONDecodeError:
            return Response({'detail': 'Invalid JSON payload.'}, status=status.HTTP_400_BAD_REQUEST)

        event = payload.get('event', '')
        entity = payload.get('payload', {}).get('payment', {}).get('entity', {})
        rzp_order_id = entity.get('order_id', '')
        rzp_payment_id = entity.get('id', '')

        if event == 'payment.captured' and rzp_order_id and rzp_payment_id:
            try:
                confirm_razorpay_payment(
                    razorpay_order_id=rzp_order_id,
                    razorpay_payment_id=rzp_payment_id,
                    razorpay_signature='',
                    skip_signature_check=True,
                    expected_amount_paise=entity.get('amount'),
                    expected_currency=entity.get('currency'),
                )
            except CheckoutError as err:
                logger.warning('Webhook payment.captured rejected for %s: %s', rzp_order_id, err.detail)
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


def _customer_order_queryset(user):
    item_qs = OrderItem.objects.select_related('product').order_by('id')
    suborder_qs = SellerSubOrder.objects.prefetch_related(
        Prefetch('items', queryset=item_qs)
    ).order_by('id')
    return (
        Order.objects.filter(user=user)
        .select_related('payment')
        .prefetch_related(
            Prefetch('suborders', queryset=suborder_qs),
            Prefetch('items', queryset=item_qs),
        )
        .order_by('-created_at')
    )


class CustomerOrderListAPIView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _customer_order_queryset(self.request.user)


class CustomerOrderDetailAPIView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'order_number'

    def get_queryset(self):
        return _customer_order_queryset(self.request.user)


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
