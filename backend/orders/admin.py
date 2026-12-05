from django.contrib import admin
from .models import Order, OrderItem, Payment, SellerSubOrder


class SellerSubOrderInline(admin.TabularInline):
    model = SellerSubOrder
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number',
        'user',
        'payment_method',
        'payment_status',
        'order_status',
        'total_amount',
        'created_at',
    )
    list_filter = ('order_status', 'payment_status', 'payment_method')
    search_fields = ('order_number', 'user__username', 'user__email')
    inlines = [SellerSubOrderInline]


@admin.register(SellerSubOrder)
class SellerSubOrderAdmin(admin.ModelAdmin):
    list_display = ('suborder_number', 'order', 'seller_store_name', 'fulfillment_status', 'total_amount')
    list_filter = ('fulfillment_status',)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'product_name', 'quantity', 'unit_price', 'line_total')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('order', 'provider', 'status', 'amount', 'razorpay_order_id', 'razorpay_payment_id')
