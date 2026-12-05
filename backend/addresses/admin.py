from django.contrib import admin
from .models import Address


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'full_name',
        'phone_number',
        'city',
        'pincode',
        'address_type',
        'is_default',
    )

    search_fields = (
        'full_name',
        'phone_number',
        'city',
        'pincode',
    )

    list_filter = ('address_type', 'is_default', 'city')