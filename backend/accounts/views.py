import logging
import smtplib

from django.conf import settings
from django.db import connection
from django.db import transaction
from django.middleware.csrf import CsrfViewMiddleware, get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import User
from .serializers import (
    GreenNestTokenObtainPairSerializer,
    LogoutSerializer,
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
from .throttles import (
    AuthLoginThrottle,
    AuthLogoutThrottle,
    AuthOTPResendThrottle,
    AuthOTPVerifyThrottle,
    AuthRefreshThrottle,
    AuthRegisterThrottle,
)

logger = logging.getLogger(__name__)


@api_view(['GET'])
def home(request):
    return Response({
        'message': 'Welcome to GreenNest API!',
        'status': 'success',
        'description': 'Your online plant nursery backend is running.'
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """Lightweight liveness/readiness check for platform health probes.

    Performs a minimal DB round-trip. Returns 200 when healthy, 503 when the
    database is unavailable. Never exposes internal error details.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception:
        logger.exception('Health check failed: database connectivity error.')
        return Response(
            {'status': 'unhealthy', 'database': 'unavailable'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return Response({'status': 'ok', 'database': 'ok'}, status=status.HTTP_200_OK)


class CsrfCookieView(APIView):
    """Ensure the CSRF cookie is set for SPA clients using cookie auth."""

    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response({"detail": "CSRF cookie set.", "csrfToken": get_token(request)})


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRegisterThrottle]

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
    throttle_classes = [AuthOTPVerifyThrottle]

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
    throttle_classes = [AuthOTPResendThrottle]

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


def _refresh_cookie_max_age():
    lifetime = settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"]
    return max(int(lifetime.total_seconds()), 0)


def _set_refresh_cookie(response, refresh_token):
    response.set_cookie(
        key=settings.AUTH_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=_refresh_cookie_max_age(),
        path=settings.AUTH_REFRESH_COOKIE_PATH,
        secure=settings.AUTH_REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.AUTH_REFRESH_COOKIE_SAMESITE,
    )


def _clear_refresh_cookie(response):
    response.delete_cookie(
        key=settings.AUTH_REFRESH_COOKIE_NAME,
        path=settings.AUTH_REFRESH_COOKIE_PATH,
        samesite=settings.AUTH_REFRESH_COOKIE_SAMESITE,
    )


def _enforce_csrf(request):
    # Require a valid CSRF token for cookie-authenticated refresh/logout.
    reason = CsrfViewMiddleware(lambda req: None).process_view(request, None, (), {})
    if reason is not None:
        raise PermissionDenied("CSRF validation failed.")


def _get_refresh_from_cookie(request):
    token = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME, "")
    if not token:
        raise AuthenticationFailed("Refresh token cookie is missing.")
    return token


class GreenNestTokenObtainPairView(TokenObtainPairView):
    serializer_class = GreenNestTokenObtainPairSerializer
    throttle_classes = [AuthLoginThrottle]

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            refresh = response.data.pop("refresh", None)
            if refresh:
                _set_refresh_cookie(response, refresh)
        return response


class GreenNestTokenRefreshView(TokenRefreshView):
    """Refresh using an HttpOnly cookie; rotates and reissues the cookie."""

    permission_classes = [AllowAny]
    throttle_classes = [AuthRefreshThrottle]

    def post(self, request, *args, **kwargs):
        _enforce_csrf(request)
        refresh_token = _get_refresh_from_cookie(request)

        serializer = self.get_serializer(data={"refresh": refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except (AuthenticationFailed, TokenError, ValidationError):
            response = Response(
                {"detail": "Invalid or expired refresh token.", "code": "token_not_valid"},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            _clear_refresh_cookie(response)
            return response

        data = dict(serializer.validated_data)
        new_refresh = data.pop("refresh", None)
        response = Response(data, status=status.HTTP_200_OK)
        # Rotation is enabled: always set the replacement refresh cookie.
        # If rotation were ever disabled, keep the existing cookie lifetime.
        if new_refresh:
            _set_refresh_cookie(response, new_refresh)
        return response


class LogoutAPIView(APIView):
    """Revoke the refresh token from the HttpOnly cookie."""

    # Cookie + CSRF is the revocation credential; access may already be expired.
    permission_classes = [AllowAny]
    throttle_classes = [AuthLogoutThrottle]

    def post(self, request):
        _enforce_csrf(request)
        refresh_token = _get_refresh_from_cookie(request)

        try:
            refresh = RefreshToken(refresh_token)
        except TokenError:
            response = Response(
                {"detail": "Invalid refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            _clear_refresh_cookie(response)
            return response

        token_user_id = refresh.payload.get(api_settings.USER_ID_CLAIM)
        if request.user and request.user.is_authenticated:
            if str(token_user_id) != str(request.user.pk):
                raise ValidationError({"detail": "This refresh token does not belong to you."})

        try:
            refresh.blacklist()
        except TokenError:
            pass

        response = Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)
        _clear_refresh_cookie(response)
        return response


class UserProfileAPIView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user
