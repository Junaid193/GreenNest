from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Send a test email via the configured GreenNest email backend (Brevo API or SMTP).'

    def add_arguments(self, parser):
        parser.add_argument('recipient', type=str, help='Recipient email address to test delivery.')

    def handle(self, *args, **options):
        recipient = options['recipient'].strip()
        if settings.EMAIL_BACKEND == 'config.email_backends.BrevoEmailBackend':
            if not getattr(settings, 'BREVO_API_KEY', '').strip():
                raise CommandError('BREVO_API_KEY must be configured in your environment or backend/.env first.')
            self.stdout.write(f'Sending test email via Brevo Transactional API to {recipient}...')
        elif settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend':
            if not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
                raise CommandError(
                    'EMAIL_HOST_USER and EMAIL_HOST_PASSWORD must be configured in backend/.env first.'
                )
            self.stdout.write(
                f'Sending test email via {settings.EMAIL_HOST}:{settings.EMAIL_PORT} to {recipient}...'
            )
        else:
            self.stdout.write(f'Sending test email via {settings.EMAIL_BACKEND} to {recipient}...')

        try:
            sent = send_mail(
                subject='GreenNest Email Delivery Test',
                message='Your GreenNest transactional email integration is working correctly.',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient],
                fail_silently=False,
            )
        except Exception as exc:
            raise CommandError(f'Email delivery failed: {exc}') from exc

        if sent < 1:
            raise CommandError('Email backend accepted 0 messages.')

        self.stdout.write(self.style.SUCCESS(f'Test email sent successfully to {recipient}.'))
