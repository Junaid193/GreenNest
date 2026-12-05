
from rest_framework import serializers
from .models import Category


class CategorySerializer(serializers.ModelSerializer):

    product_count = serializers.IntegerField(
        source='products.count',
        read_only=True
    )

    class Meta:
        model = Category
        fields = (
            'id',
            'name',
            'slug',
            'description',
            'image',
            'is_active',
            'product_count',
            'created_at',
        )
