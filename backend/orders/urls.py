from django.urls import path

from .views import (
    CheckoutCreateAPIView,
    CheckoutPreviewAPIView,
    CustomerOrderCancelAPIView,
    CustomerOrderDetailAPIView,
    CustomerOrderListAPIView,
    RazorpayFailureAPIView,
    RazorpayVerifyAPIView,
    RazorpayWebhookAPIView,
)

urlpatterns = [
    path('', CustomerOrderListAPIView.as_view(), name='order-list'),
    path('checkout/preview/', CheckoutPreviewAPIView.as_view(), name='checkout-preview'),
    path('checkout/', CheckoutCreateAPIView.as_view(), name='checkout-create'),
    path('payments/verify/', RazorpayVerifyAPIView.as_view(), name='razorpay-verify'),
    path('payments/failure/', RazorpayFailureAPIView.as_view(), name='razorpay-failure'),
    path('payments/webhook/', RazorpayWebhookAPIView.as_view(), name='razorpay-webhook'),
    path('<str:order_number>/', CustomerOrderDetailAPIView.as_view(), name='order-detail'),
    path('<str:order_number>/cancel/', CustomerOrderCancelAPIView.as_view(), name='order-cancel'),
]
