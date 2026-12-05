from rest_framework import serializers
from .models import ProductReview, SellerReview


class ProductReviewSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = ProductReview
        fields = (
            'id',
            'product',
            'product_name',
            'user',
            'username',
            'rating',
            'title',
            'comment',
            'is_verified_purchase',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'product', 'user', 'is_verified_purchase', 'created_at', 'updated_at')


class SellerReviewSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    business_name = serializers.CharField(source='seller_profile.business_name', read_only=True)

    class Meta:
        model = SellerReview
        fields = (
            'id',
            'seller_profile',
            'business_name',
            'user',
            'username',
            'rating',
            'comment',
            'is_verified_purchase',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'seller_profile', 'user', 'is_verified_purchase', 'created_at', 'updated_at')
