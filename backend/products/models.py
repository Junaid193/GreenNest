from django.conf import settings
from django.db import models


class Product(models.Model):

    class ApprovalStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING = 'PENDING', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        INACTIVE = 'INACTIVE', 'Inactive'

    class Sunlight(models.TextChoices):
        LOW = 'LOW', 'Low Light'
        INDIRECT = 'INDIRECT', 'Indirect Sunlight'
        DIRECT = 'DIRECT', 'Direct Sunlight'
        FULL = 'FULL', 'Full Sunlight'

    class Suitability(models.TextChoices):
        INDOOR = 'INDOOR', 'Indoor'
        OUTDOOR = 'OUTDOOR', 'Outdoor'
        BOTH = 'BOTH', 'Indoor and Outdoor'

    class Difficulty(models.TextChoices):
        EASY = 'EASY', 'Beginner Friendly'
        MODERATE = 'MODERATE', 'Moderate Care'
        EXPERT = 'EXPERT', 'Experienced Grower'

    # Basic information
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    scientific_name = models.CharField(max_length=200, blank=True)
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField()
    subcategory = models.CharField(max_length=120, blank=True)
    brand_name = models.CharField(max_length=150, blank=True)
    tags = models.CharField(max_length=300, blank=True)

    # Category relationship
    category = models.ForeignKey(
        'categories.Category',
        on_delete=models.PROTECT,
        related_name='products'
    )

    # Seller ownership
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='products',
        null=True,
        blank=True,
    )

    # Pricing
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    cost_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    tax_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    # Inventory
    sku = models.CharField(max_length=50, unique=True)
    stock_quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=5)

    # Plant care & botanical information
    plant_type = models.CharField(max_length=100, blank=True)
    sunlight = models.CharField(
        max_length=10,
        choices=Sunlight.choices,
        blank=True
    )
    watering_frequency = models.CharField(max_length=100, blank=True)
    watering_instructions = models.TextField(blank=True)
    soil_type = models.CharField(max_length=120, blank=True)
    humidity_requirements = models.CharField(max_length=100, blank=True)
    temperature_range = models.CharField(max_length=100, blank=True)
    height = models.CharField(max_length=50, blank=True)
    plant_width = models.CharField(max_length=50, blank=True)
    pot_size = models.CharField(max_length=50, blank=True)
    pot_material = models.CharField(max_length=100, blank=True)
    flowering_season = models.CharField(max_length=100, blank=True)
    growth_rate = models.CharField(max_length=80, blank=True)
    plant_age = models.CharField(max_length=80, blank=True)
    suitability = models.CharField(
        max_length=10,
        choices=Suitability.choices,
        blank=True
    )
    pet_safe = models.BooleanField(null=True, blank=True)
    difficulty_level = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        blank=True,
    )
    fertilizer_requirements = models.TextField(blank=True)
    maintenance_instructions = models.TextField(blank=True)
    propagation_instructions = models.TextField(blank=True)

    # Delivery information
    weight_grams = models.PositiveIntegerField(null=True, blank=True)
    package_dimensions = models.CharField(max_length=100, blank=True)
    shipping_available = models.BooleanField(default=True)
    delivery_restrictions = models.TextField(blank=True)
    estimated_dispatch_days = models.PositiveSmallIntegerField(default=2)
    return_eligible = models.BooleanField(default=True)

    # Product status
    image_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    approval_status = models.CharField(
        max_length=15,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
    )
    rejection_reason = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def effective_price(self):
        return self.discount_price if self.discount_price is not None else self.price

    @property
    def discount_percentage(self):
        if self.discount_price is not None and self.price and self.discount_price < self.price:
            return round(((self.price - self.discount_price) / self.price) * 100)
        return 0

    @property
    def stock_status(self):
        if self.stock_quantity <= 0:
            return 'OUT_OF_STOCK'
        if self.stock_quantity <= self.low_stock_threshold:
            return 'LOW_STOCK'
        return 'IN_STOCK'

    class Meta:
        indexes = [
            models.Index(fields=['is_active', 'approval_status', '-created_at'], name='product_public_list_idx'),
            models.Index(fields=['seller', '-created_at'], name='product_seller_list_idx'),
            models.Index(fields=['seller', 'approval_status'], name='product_seller_status_idx'),
            models.Index(fields=['category', 'is_active', 'approval_status'], name='product_category_pub_idx'),
        ]

    def __str__(self):
        return self.name


# Separate model for multiple product images
class ProductImage(models.Model):

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='images'
    )

    image_url = models.URLField()
    public_id = models.CharField(max_length=255, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    format = models.CharField(max_length=20, blank=True)
    bytes_size = models.PositiveIntegerField(null=True, blank=True)
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f"{self.product.name} - Image"
