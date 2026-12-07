from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.validators import validate_mobile_number
from .models import Order, OrderItem, Payment, SellerSubOrder


class OrderItemSerializer(serializers.ModelSerializer):
    product_slug = serializers.CharField(source='product.slug', read_only=True)

    class Meta:
        model = OrderItem
        fields = (
            'id',
            'product',
            'product_slug',
            'product_name',
            'product_sku',
            'product_image_url',
            'unit_price',
            'tax_rate',
            'quantity',
            'line_total',
        )


class SellerSubOrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    payment_method = serializers.CharField(source='order.payment_method', read_only=True)
    payment_status = serializers.CharField(source='order.payment_status', read_only=True)
    shipping_full_name = serializers.CharField(source='order.shipping_full_name', read_only=True)
    shipping_city = serializers.CharField(source='order.shipping_city', read_only=True)
    shipping_state = serializers.CharField(source='order.shipping_state', read_only=True)
    shipping_pincode = serializers.CharField(source='order.shipping_pincode', read_only=True)
    created_at = serializers.DateTimeField(source='order.created_at', read_only=True)

    class Meta:
        model = SellerSubOrder
        fields = (
            'id',
            'suborder_number',
            'order_number',
            'seller',
            'seller_store_name',
            'subtotal',
            'delivery_share',
            'total_amount',
            'fulfillment_status',
            'tracking_number',
            'seller_notes',
            'payment_method',
            'payment_status',
            'shipping_full_name',
            'shipping_city',
            'shipping_state',
            'shipping_pincode',
            'items',
            'created_at',
            'updated_at',
        )


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = (
            'id',
            'provider',
            'razorpay_order_id',
            'razorpay_payment_id',
            'amount',
            'currency',
            'status',
            'failure_reason',
            'created_at',
        )


class OrderSerializer(serializers.ModelSerializer):
    suborders = SellerSubOrderSerializer(many=True, read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    payment = PaymentSerializer(read_only=True)
    customer_username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Order
        fields = (
            'id',
            'order_number',
            'customer_username',
            'shipping_full_name',
            'shipping_phone_number',
            'shipping_house_number',
            'shipping_road_name',
            'shipping_landmark',
            'shipping_city',
            'shipping_state',
            'shipping_pincode',
            'shipping_country',
            'shipping_latitude',
            'shipping_longitude',
            'subtotal',
            'delivery_charge',
            'discount_amount',
            'tax_amount',
            'total_amount',
            'payment_method',
            'payment_status',
            'order_status',
            'cancellation_reason',
            'cancelled_at',
            'suborders',
            'items',
            'payment',
            'created_at',
            'updated_at',
        )


class CheckoutCreateSerializer(serializers.Serializer):
    address_id = serializers.IntegerField()
    payment_method = serializers.ChoiceField(
        choices=Order.PaymentMethod.choices,
        default=Order.PaymentMethod.COD,
    )
    idempotency_key = serializers.CharField(max_length=64, required=False, allow_blank=True, default='')
    contact_phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')

    def validate_contact_phone_number(self, value):
        if not (value or '').strip():
            return ''
        try:
            return validate_mobile_number(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc


class RazorpayVerifySerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100)
    razorpay_payment_id = serializers.CharField(max_length=100)
    razorpay_signature = serializers.CharField(max_length=255)


class RazorpayFailureSerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100)
    reason = serializers.CharField(required=False, allow_blank=True, default='')
