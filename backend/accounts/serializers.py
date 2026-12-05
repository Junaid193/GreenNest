from django.core.validators import validate_email as django_validate_email
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(
        write_only=True,
        min_length=8,
    )

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'password',
            'phone_number',
        )
        read_only_fields = ('id',)

    def validate_email(self, value):
        normalized = value.strip().lower()
        django_validate_email(normalized)

        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError(
                'An account with this email address already exists.'
            )
        return normalized

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            phone_number=validated_data.get('phone_number', ''),
            is_active=False,
            is_email_verified=False,
        )
        return user


class VerifyEmailOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    otp = serializers.RegexField(
        regex=r'^\d{6}$',
        required=True,
        error_messages={
            'invalid': 'Please enter a valid 6-digit numeric OTP.',
        },
    )

    def validate_email(self, value):
        return value.strip().lower()


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

    def validate_email(self, value):
        return value.strip().lower()


class GreenNestTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        username = attrs.get(self.username_field)
        password = attrs.get('password', '')

        if username and password:
            user = User.objects.filter(**{self.username_field: username}).first()
            if user and user.check_password(password) and not user.is_active:
                if not user.is_email_verified:
                    raise AuthenticationFailed(
                        {
                            'detail': 'Please verify your email address before signing in.',
                            'code': 'email_not_verified',
                            'email': user.email,
                        }
                    )

        return super().validate(attrs)


class UserProfileSerializer(serializers.ModelSerializer):
    seller_status = serializers.SerializerMethodField()
    business_name = serializers.SerializerMethodField()
    is_admin = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'phone_number',
            'role',
            'is_admin',
            'is_email_verified',
            'seller_status',
            'business_name',
        )
        read_only_fields = (
            'id',
            'username',
            'role',
            'is_admin',
            'is_email_verified',
            'seller_status',
            'business_name',
        )

    def get_is_admin(self, obj):
        return obj.role == User.Role.ADMIN or obj.is_superuser

    def get_seller_status(self, obj):
        profile = getattr(obj, 'seller_profile', None)
        return profile.approval_status if profile else None

    def get_business_name(self, obj):
        profile = getattr(obj, 'seller_profile', None)
        return profile.business_name if profile else None
