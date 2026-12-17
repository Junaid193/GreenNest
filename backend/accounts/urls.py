from django.urls import path
from .views import (
    CsrfCookieView,
    LogoutAPIView,
    RegisterAPIView,
    ResendOTPAPIView,
    UserProfileAPIView,
    VerifyEmailAPIView,
)

urlpatterns = [
    path('csrf/', CsrfCookieView.as_view(), name='auth-csrf'),
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('verify-email/', VerifyEmailAPIView.as_view(), name='verify-email'),
    path('resend-otp/', ResendOTPAPIView.as_view(), name='resend-otp'),
    path('logout/', LogoutAPIView.as_view(), name='logout'),
    path('profile/', UserProfileAPIView.as_view(), name='profile'),
]
