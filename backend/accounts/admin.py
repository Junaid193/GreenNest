from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import EmailVerificationOTP, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        'username',
        'email',
        'phone_number',
        'role',
        'is_email_verified',
        'is_staff',
        'is_superuser',
        'is_active',
    )
    list_filter = ('role', 'is_staff', 'is_superuser', 'is_active', 'is_email_verified')
    fieldsets = UserAdmin.fieldsets + (
        ('GreenNest Profile', {'fields': ('phone_number', 'role', 'is_email_verified')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('GreenNest Profile', {'fields': ('email', 'phone_number', 'role', 'is_email_verified')}),
    )


@admin.register(EmailVerificationOTP)
class EmailVerificationOTPAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'expires_at',
        'attempt_count',
        'resend_count',
        'last_sent_at',
    )
    readonly_fields = ('otp_hash', 'created_at', 'updated_at')
