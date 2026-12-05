from django.urls import path
from .views import (
    RegisterAPIView,
    ResendOTPAPIView,
    UserProfileAPIView,
    VerifyEmailAPIView,
)

urlpatterns = [
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('verify-email/', VerifyEmailAPIView.as_view(), name='verify-email'),
    path('resend-otp/', ResendOTPAPIView.as_view(), name='resend-otp'),
    path('profile/', UserProfileAPIView.as_view(), name='profile'),
]
