
from rest_framework import serializers
from .models import Product, ProductImage


class ProductImageSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProductImage
        fields = (
            'id',
            'image_url',
            'alt_text',
            'is_primary',
        )


class ProductSerializer(serializers.ModelSerializer):

    images = ProductImageSerializer(many=True, read_only=True)

    category_name = serializers.CharField(
        source='category.name',
        read_only=True
    )

    class Meta:
        model = Product
        fields = (
            'id',
            'name',
            'slug',
            'scientific_name',
            'description',
            'category',
            'category_name',
            'price',
            'discount_price',
            'sku',
            'stock_quantity',
            'sunlight',
            'watering_frequency',
            'height',
            'pot_size',
            'suitability',
            'pet_safe',
            'image_url',
            'images',
            'is_featured',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')
