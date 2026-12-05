from rest_framework import serializers

from products.models import Product
from products.serializers import ProductSerializer
from .models import WishlistItem


class WishlistItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(
            is_active=True,
            approval_status=Product.ApprovalStatus.APPROVED,
        ),
        source='product',
        write_only=True
    )

    class Meta:
        model = WishlistItem
        fields = ('id', 'product', 'product_id', 'created_at')
        read_only_fields = ('id', 'created_at')