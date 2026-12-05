import logging
import smtplib

from django.conf import settings
from django.db import transaction
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import User
from .serializers import (
    GreenNestTokenObtainPairSerializer,
    RegisterSerializer,
    ResendOTPSerializer,
    UserProfileSerializer,
    VerifyEmailOTPSerializer,
)
from .services import (
    EmailDeliveryError,
    OTPError,
    issue_registration_otp,
    resend_verification_otp,
    verify_email_otp,
)

logger = logging.getLogger(__name__)


@api_view(['GET'])
def home(request):
    return Response({
        'message': 'Welcome to GreenNest API!',
        'status': 'success',
        'description': 'Your online plant nursery backend is running.'
    })


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                user = serializer.save()
                issue_registration_otp(user)
        except EmailDeliveryError as err:
            return Response({'detail': err.detail}, status=err.status_code)

        return Response(
            {
                'message': (
                    'Registration successful. Please verify your email using '
                    'the 6-digit OTP sent to your email address.'
                ),
                'username': user.username,
                'email': user.email,
                'requires_verification': True,
                'expires_in_seconds': getattr(settings, 'OTP_EXPIRY_MINUTES', 5) * 60,
                'resend_cooldown_seconds': getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60),
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyEmailOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = verify_email_otp(
                email=serializer.validated_data['email'],
                otp_code=serializer.validated_data['otp'],
            )
        except OTPError as err:
            payload = {'detail': err.detail, **err.extra}
            return Response(payload, status=err.status_code)

        return Response(
            {
                'message': 'Email verified successfully. Your account is now active.',
                'username': user.username,
                'email': user.email,
                'is_email_verified': user.is_email_verified,
            },
            status=status.HTTP_200_OK,
        )


class ResendOTPAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            resend_verification_otp(serializer.validated_data['email'])
        except OTPError as err:
            payload = {'detail': err.detail, **err.extra}
            return Response(payload, status=err.status_code)

        return Response(
            {
                'message': 'A new 6-digit verification OTP has been sent to your email.',
                'expires_in_seconds': getattr(settings, 'OTP_EXPIRY_MINUTES', 5) * 60,
                'resend_cooldown_seconds': getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60),
            },
            status=status.HTTP_200_OK,
        )


class GreenNestTokenObtainPairView(TokenObtainPairView):
    serializer_class = GreenNestTokenObtainPairSerializer


class UserProfileAPIView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user
