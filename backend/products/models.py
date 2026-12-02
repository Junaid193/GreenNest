
from django.db import models


class Product(models.Model):

    class Sunlight(models.TextChoices):
        LOW = 'LOW', 'Low Light'
        INDIRECT = 'INDIRECT', 'Indirect Sunlight'
        DIRECT = 'DIRECT', 'Direct Sunlight'
        FULL = 'FULL', 'Full Sunlight'

    class Suitability(models.TextChoices):
        INDOOR = 'INDOOR', 'Indoor'
        OUTDOOR = 'OUTDOOR', 'Outdoor'
        BOTH = 'BOTH', 'Indoor and Outdoor'

    # Basic information
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    scientific_name = models.CharField(max_length=200, blank=True)
    description = models.TextField()

    # Category relationship
    category = models.ForeignKey(
        'categories.Category',
        on_delete=models.PROTECT,
        related_name='products'
    )

    # Pricing
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    # Inventory
    sku = models.CharField(max_length=50, unique=True)
    stock_quantity = models.PositiveIntegerField(default=0)

    # Plant care information
    sunlight = models.CharField(
        max_length=10,
        choices=Sunlight.choices,
        blank=True
    )
    watering_frequency = models.CharField(max_length=100, blank=True)
    height = models.CharField(max_length=50, blank=True)
    pot_size = models.CharField(max_length=50, blank=True)
    suitability = models.CharField(
        max_length=10,
        choices=Suitability.choices,
        blank=True
    )
    pet_safe = models.BooleanField(null=True, blank=True)

    # Product status
    image_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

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
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} - Image"
