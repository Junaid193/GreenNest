
from decimal import Decimal

from rest_framework import serializers

from products.models import Product

from .models import Cart, CartItem
from products.serializers import ProductSerializer



from rest_framework import serializers
from .models import CartItem
from products.models import Product
from products.serializers import ProductSerializer


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True),
        source='product',
        write_only=True
    )

    quantity = serializers.IntegerField(min_value=1)

    unit_price = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            'id', 'product', 'product_id', 'quantity',
            'unit_price', 'subtotal',
        )
        read_only_fields = ('id',)

    def validate(self, attrs):
        product = attrs.get(
            'product',
            self.instance.product if self.instance else None
        )

        quantity = attrs.get(
            'quantity',
            self.instance.quantity if self.instance else None
        )

        if product and quantity is not None:
            if product.stock_quantity <= 0:
                raise serializers.ValidationError({
                    'product_id': 'This product is currently out of stock.'
                })

            # Adding a new quantity to an existing cart item
            if self.instance is None:
                request = self.context.get('request')

                if request and request.user.is_authenticated:
                    existing_item = CartItem.objects.filter(
                        cart__user=request.user,
                        product=product
                    ).first()

                    if existing_item:
                        quantity += existing_item.quantity

            if quantity > product.stock_quantity:
                raise serializers.ValidationError({
                    'quantity': (
                        f'Only {product.stock_quantity} units are available.'
                    )
                })

        return attrs

    def get_unit_price(self, obj):
        return obj.product.discount_price or obj.product.price

    def get_subtotal(self, obj):
        price = obj.product.discount_price or obj.product.price
        return price * obj.quantity



class CartSerializer(serializers.ModelSerializer):

    items = CartItemSerializer(many=True, read_only=True)

    total_items = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = (
            'id',
            'items',
            'total_items',
            'total_price',
            'created_at',
            'updated_at',
        )

    def get_total_items(self, obj):
        return sum(item.quantity for item in obj.items.all())

    def get_total_price(self, obj):
        total = Decimal('0.00')

        for item in obj.items.all():
            price = item.product.discount_price or item.product.price
            total += price * item.quantity

        return total
