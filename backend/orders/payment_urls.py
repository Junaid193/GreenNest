from django.urls import path

from .views import (
    PaymentConfigAPIView,
    RazorpayCreateOrderAPIView,
    RazorpayFailureAPIView,
    RazorpayVerifyAPIView,
    RazorpayWebhookAPIView,
)

urlpatterns = [
    path('config/', PaymentConfigAPIView.as_view(), name='payment-config'),
    path('create-order/', RazorpayCreateOrderAPIView.as_view(), name='payment-create-order'),
    path('verify/', RazorpayVerifyAPIView.as_view(), name='payment-verify'),
    path('failure/', RazorpayFailureAPIView.as_view(), name='payment-failure'),
    path('webhook/', RazorpayWebhookAPIView.as_view(), name='payment-webhook'),
]
