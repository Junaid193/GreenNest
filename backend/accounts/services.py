from datetime import timedelta
import logging
import secrets
import smtplib

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from config.email_backends import BrevoEmailError
from .models import EmailVerificationOTP, User


logger = logging.getLogger(__name__)


class OTPError(Exception):
    """Domain exception carrying an HTTP status code and user-friendly payload."""

    def __init__(self, detail: str, status_code: int = 400, extra: dict | None = None):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.extra = extra or {}


class EmailDeliveryError(OTPError):
    """Raised when SMTP configuration or email delivery fails."""

    def __init__(self, detail: str, status_code: int = 503):
        super().__init__(detail, status_code=status_code)


def generate_six_digit_otp() -> str:
    return f'{secrets.randbelow(1_000_000):06d}'


def send_verification_email(user: User, otp_code: str) -> None:
    if (
        settings.EMAIL_BACKEND == 'config.email_backends.BrevoEmailBackend'
        and not (getattr(settings, 'BREVO_API_KEY', '') or '').strip()
    ):
        logger.error('Brevo delivery aborted: BREVO_API_KEY is not set.')
        raise EmailDeliveryError(
            'Email delivery service is not configured. Please contact support or set Brevo API credentials.'
        )

    if (
        settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'
        and (not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD)
    ):
        logger.error('SMTP delivery aborted: EMAIL_HOST_USER or EMAIL_HOST_PASSWORD is not set.')
        raise EmailDeliveryError(
            'Email delivery service is not configured. Please contact support or set SMTP credentials.'
        )

    expiry_minutes = getattr(settings, 'OTP_EXPIRY_MINUTES', 5)
    subject = 'Verify your GreenNest account'
    message = (
        f'Hello {user.username},\n\n'
        f'Thank you for registering with GreenNest.\n'
        f'Your 6-digit email verification code is: {otp_code}\n\n'
        f'This code will expire in {expiry_minutes} minutes.\n'
        f'If you did not create a GreenNest account, you can safely ignore this email.\n\n'
        f'Warm regards,\n'
        f'The GreenNest Team'
    )

    try:
        sent_count = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        if sent_count < 1:
            raise EmailDeliveryError('Verification email could not be delivered. Please try again.')
    except BrevoEmailError as exc:
        raise EmailDeliveryError(exc.detail)
    except smtplib.SMTPAuthenticationError:
        logger.error('SMTP authentication failed for user %s.', settings.EMAIL_HOST_USER)
        raise EmailDeliveryError(
            'Email server authentication failed. Please verify SMTP credentials and try again.'
        )
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        logger.error('SMTP email delivery failed (%s).', exc.__class__.__name__)
        raise EmailDeliveryError(
            'Unable to send verification email right now. Please try again shortly.'
        )


def issue_registration_otp(user: User) -> EmailVerificationOTP:
    """Create initial OTP for a newly registered user and send it via email."""
    now = timezone.now()
    expiry_minutes = getattr(settings, 'OTP_EXPIRY_MINUTES', 5)
    otp_code = generate_six_digit_otp()

    otp_record, _ = EmailVerificationOTP.objects.update_or_create(
        user=user,
        defaults={
            'otp_hash': make_password(otp_code),
            'expires_at': now + timedelta(minutes=expiry_minutes),
            'attempt_count': 0,
            'resend_count': 0,
            'resend_window_start': now,
            'last_sent_at': now,
        },
    )

    send_verification_email(user, otp_code)
    return otp_record


def resend_verification_otp(email: str) -> EmailVerificationOTP:
    """Enforce cooldown & window limits, regenerate OTP, and email the user."""
    now = timezone.now()
    cooldown_seconds = getattr(settings, 'OTP_RESEND_COOLDOWN_SECONDS', 60)
    max_resends = getattr(settings, 'OTP_MAX_RESENDS_PER_WINDOW', 5)
    window_minutes = getattr(settings, 'OTP_RESEND_WINDOW_MINUTES', 60)
    expiry_minutes = getattr(settings, 'OTP_EXPIRY_MINUTES', 5)

    with transaction.atomic():
        user = User.objects.select_for_update().filter(email__iexact=email.strip()).first()
        if not user:
            raise OTPError('No account found with this email address.', status_code=404)

        if user.is_active and user.is_email_verified:
            raise OTPError(
                'This email address is already verified. Please sign in.',
                status_code=400,
            )

        otp_record = EmailVerificationOTP.objects.select_for_update().filter(user=user).first()
        otp_code = generate_six_digit_otp()

        if otp_record:
            elapsed = (now - otp_record.last_sent_at).total_seconds()
            if elapsed < cooldown_seconds:
                retry_after = max(1, int(cooldown_seconds - elapsed))
                raise OTPError(
                    f'Please wait {retry_after} seconds before requesting a new OTP.',
                    status_code=429,
                    extra={'retry_after': retry_after},
                )

            window_end = otp_record.resend_window_start + timedelta(minutes=window_minutes)
            if now >= window_end:
                otp_record.resend_window_start = now
                otp_record.resend_count = 0

            if otp_record.resend_count >= max_resends:
                raise OTPError(
                    'Maximum OTP resend limit reached. Please try again later.',
                    status_code=429,
                )

            otp_record.otp_hash = make_password(otp_code)
            otp_record.expires_at = now + timedelta(minutes=expiry_minutes)
            otp_record.attempt_count = 0
            otp_record.resend_count += 1
            otp_record.last_sent_at = now
            otp_record.save()
        else:
            otp_record = EmailVerificationOTP.objects.create(
                user=user,
                otp_hash=make_password(otp_code),
                expires_at=now + timedelta(minutes=expiry_minutes),
                attempt_count=0,
                resend_count=1,
                resend_window_start=now,
                last_sent_at=now,
            )

        send_verification_email(user, otp_code)
        return otp_record


def verify_email_otp(email: str, otp_code: str) -> User:
    """Validate OTP expiry, attempt limits, and code match, then activate the user."""
    now = timezone.now()
    max_attempts = getattr(settings, 'OTP_MAX_ATTEMPTS', 5)
    deferred_error: OTPError | None = None

    with transaction.atomic():
        user = User.objects.select_for_update().filter(email__iexact=email.strip()).first()
        if not user:
            raise OTPError('No account found with this email address.', status_code=404)

        if user.is_active and user.is_email_verified:
            raise OTPError(
                'This email address is already verified. Please sign in.',
                status_code=400,
            )

        otp_record = EmailVerificationOTP.objects.select_for_update().filter(user=user).first()
        if not otp_record:
            raise OTPError(
                'No active verification code found. Please request a new OTP.',
                status_code=400,
            )

        if otp_record.attempt_count >= max_attempts:
            raise OTPError(
                'Too many incorrect verification attempts. Please request a new OTP.',
                status_code=429,
            )

        if now > otp_record.expires_at:
            raise OTPError(
                'This verification code has expired. Please request a new OTP.',
                status_code=400,
                extra={'code': 'otp_expired'},
            )

        if not check_password(otp_code.strip(), otp_record.otp_hash):
            otp_record.attempt_count += 1
            otp_record.save(update_fields=['attempt_count', 'updated_at'])
            remaining = max(0, max_attempts - otp_record.attempt_count)
            if remaining == 0:
                deferred_error = OTPError(
                    'Maximum verification attempts exceeded. Please request a new OTP.',
                    status_code=429,
                    extra={'remaining_attempts': 0},
                )
            else:
                deferred_error = OTPError(
                    f'Invalid verification code. {remaining} attempt(s) remaining.',
                    status_code=400,
                    extra={'remaining_attempts': remaining},
                )
        else:
            user.is_active = True
            user.is_email_verified = True
            user.save(update_fields=['is_active', 'is_email_verified'])
            otp_record.delete()
            return user

    # Raised outside transaction.atomic() so the attempt_count increment is committed
    raise deferred_error
