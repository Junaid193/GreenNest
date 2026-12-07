from django.core.management.base import BaseCommand

from orders.emails import dispatch_order_confirmed_notifications
from orders.models import Order


class Command(BaseCommand):
    help = 'Safely retry any unsent admin, customer, or seller email notifications for confirmed orders.'

    def handle(self, *args, **options):
        pending_orders = Order.objects.filter(
            order_status__in=(
                Order.OrderStatus.CONFIRMED,
                Order.OrderStatus.PROCESSING,
                Order.OrderStatus.SHIPPED,
                Order.OrderStatus.DELIVERED,
            )
        ).filter(admin_notified_at__isnull=True)

        count = pending_orders.count()
        for order in pending_orders:
            dispatch_order_confirmed_notifications(
                order.id,
                include_payment_confirmation=(order.payment_status == Order.PaymentStatus.PAID),
            )

        self.stdout.write(self.style.SUCCESS(f'Processed {count} order(s) for notification retry.'))
