from django.contrib import admin
from .models import Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'category',
        'seller',
        'price',
        'discount_price',
        'stock_quantity',
        'approval_status',
        'is_active',
        'is_featured',
    )

    search_fields = ('name', 'scientific_name', 'sku')

    list_filter = (
        'category',
        'approval_status',
        'sunlight',
        'suitability',
        'is_active',
        'is_featured',
    )

    prepopulated_fields = {'slug': ('name',)}

    ordering = ('-created_at',)

    inlines = [ProductImageInline]