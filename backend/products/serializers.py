from django.db.models import Avg
from rest_framework import serializers
from .models import Product, ProductImage


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = (
            'id',
            'image_url',
            'public_id',
            'width',
            'height',
            'format',
            'bytes_size',
            'alt_text',
            'is_primary',
            'sort_order',
        )


class ProductSerializer(serializers.ModelSerializer):
    """Public storefront serializer (intentionally omits seller-private fields like cost_price)."""
    images = ProductImageSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    seller_store_name = serializers.SerializerMethodField()
    seller_store_slug = serializers.SerializerMethodField()
    final_price = serializers.DecimalField(
        source='effective_price',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    discount_percentage = serializers.IntegerField(read_only=True)
    stock_status = serializers.CharField(read_only=True)
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            'id',
            'name',
            'slug',
            'scientific_name',
            'short_description',
            'description',
            'category',
            'category_name',
            'subcategory',
            'brand_name',
            'tags',
            'seller',
            'seller_store_name',
            'seller_store_slug',
            'price',
            'discount_price',
            'final_price',
            'discount_percentage',
            'tax_rate',
            'sku',
            'stock_quantity',
            'stock_status',
            'average_rating',
            'review_count',
            'plant_type',
            'sunlight',
            'watering_frequency',
            'watering_instructions',
            'soil_type',
            'humidity_requirements',
            'temperature_range',
            'height',
            'plant_width',
            'pot_size',
            'pot_material',
            'flowering_season',
            'growth_rate',
            'plant_age',
            'suitability',
            'pet_safe',
            'difficulty_level',
            'fertilizer_requirements',
            'maintenance_instructions',
            'propagation_instructions',
            'weight_grams',
            'package_dimensions',
            'shipping_available',
            'delivery_restrictions',
            'estimated_dispatch_days',
            'return_eligible',
            'image_url',
            'images',
            'is_active',
            'is_featured',
            'approval_status',
            'created_at',
            'updated_at',
        )
        read_only_fields = fields

    def get_seller_store_name(self, obj):
        if obj.seller_id and hasattr(obj.seller, 'seller_profile'):
            return obj.seller.seller_profile.business_name
        return 'GreenNest Nursery'

    def get_seller_store_slug(self, obj):
        if obj.seller_id and hasattr(obj.seller, 'seller_profile'):
            return obj.seller.seller_profile.business_slug
        return None

    def get_average_rating(self, obj):
        # Annotation is always present on public list/detail querysets (NULL when no reviews).
        if hasattr(obj, 'avg_rating'):
            annotated = obj.avg_rating
            return round(float(annotated), 1) if annotated is not None else 0
        # Use prefetched reviews when available (cart/wishlist/detail-like contexts)
        # to avoid per-object aggregate queries.
        prefetched = getattr(obj, '_prefetched_objects_cache', {}).get('reviews')
        if prefetched is not None:
            ratings = [r.rating for r in prefetched]
            return round(sum(ratings) / len(ratings), 1) if ratings else 0
        avg = obj.reviews.aggregate(avg=Avg('rating')).get('avg')
        return round(float(avg), 1) if avg is not None else 0

    def get_review_count(self, obj):
        annotated = getattr(obj, 'reviews_total', None)
        if annotated is not None:
            return annotated
        prefetched = getattr(obj, '_prefetched_objects_cache', {}).get('reviews')
        if prefetched is not None:
            return len(prefetched)
        return obj.reviews.count()
