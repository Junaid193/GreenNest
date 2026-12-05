from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Send a test email via the configured Django SMTP backend to verify Gmail delivery.'

    def add_arguments(self, parser):
        parser.add_argument('recipient', type=str, help='Recipient email address to test delivery.')

    def handle(self, *args, **options):
        recipient = options['recipient'].strip()
        if not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
            raise CommandError(
                'EMAIL_HOST_USER and EMAIL_HOST_PASSWORD must be configured in backend/.env first.'
            )

        self.stdout.write(
            f'Sending test email via {settings.EMAIL_HOST}:{settings.EMAIL_PORT} '
            f'as {settings.EMAIL_HOST_USER} to {recipient}...'
        )
        try:
            sent = send_mail(
                subject='GreenNest SMTP Test',
                message='Your GreenNest Gmail SMTP integration is working correctly.',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient],
                fail_silently=False,
            )
        except Exception as exc:
            raise CommandError(f'SMTP delivery failed: {exc}') from exc

        if sent < 1:
            raise CommandError('SMTP server accepted 0 messages.')

        self.stdout.write(self.style.SUCCESS(f'Test email sent successfully to {recipient}.'))
