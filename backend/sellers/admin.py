from django.contrib import admin
from .models import SellerProfile


@admin.register(SellerProfile)
class SellerProfileAdmin(admin.ModelAdmin):
    list_display = (
        'business_name',
        'seller_name',
        'user',
        'phone_number',
        'approval_status',
        'created_at',
    )
    list_filter = ('approval_status',)
    search_fields = ('business_name', 'seller_name', 'user__username', 'user__email')
