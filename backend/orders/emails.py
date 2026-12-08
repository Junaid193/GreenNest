from email.utils import parseaddr
import logging
import smtplib

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone
from django.utils.html import escape

from config.email_backends import BrevoEmailError
from .models import Order, SellerSubOrder

logger = logging.getLogger(__name__)


def _format_inr(amount) -> str:
    try:
        return f'Rs. {float(amount):,.2f}'
    except (TypeError, ValueError):
        return f'Rs. {amount}'


def _smtp_ready() -> bool:
    if settings.EMAIL_BACKEND == 'config.email_backends.BrevoEmailBackend':
        api_key = (getattr(settings, 'BREVO_API_KEY', '') or '').strip()
        _, sender_addr = parseaddr(getattr(settings, 'DEFAULT_FROM_EMAIL', '') or '')
        if not api_key or not sender_addr.strip():
            logger.warning('Order email skipped: Brevo API key or DEFAULT_FROM_EMAIL is not configured.')
            return False
        return True

    if (
        settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'
        and (not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD)
    ):
        logger.warning('Order email skipped: SMTP credentials are not configured.')
        return False
    return True


def _wrap_greennest_html(*, title: str, heading: str, intro: str, body_html: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape(title)}</title>
</head>
<body style="margin:0;padding:0;background-color:#F8F7F1;font-family:'Segoe UI',Arial,sans-serif;color:#1A2E22;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#F8F7F1;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="640" cellspacing="0" cellpadding="0" style="max-width:640px;width:100%;background-color:#FFFFFF;border:1px solid #DCE5D8;border-radius:16px;overflow:hidden;">
          <tr>
            <td style="background-color:#234B35;padding:24px 28px;color:#F8F7F1;">
              <div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#A8BFA5;font-weight:700;">
                GreenNest Botanical Marketplace
              </div>
              <h1 style="margin:8px 0 0 0;font-size:22px;line-height:1.3;color:#FFFFFF;font-weight:700;">
                {escape(heading)}
              </h1>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 28px;">
              <p style="margin:0 0 18px 0;font-size:15px;line-height:1.6;color:#31463A;">
                {escape(intro)}
              </p>
              {body_html}
            </td>
          </tr>
          <tr>
            <td style="background-color:#F2F4EC;padding:18px 28px;border-top:1px solid #DCE5D8;font-size:12px;color:#5C6B62;text-align:center;">
              GreenNest Online Plant Nursery &bull; Grown with care for mindful living
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _send_html_email(*, subject: str, text_body: str, html_body: str, recipients: list[str]) -> bool:
    clean_recipients = [r.strip() for r in recipients if r and r.strip()]
    if not clean_recipients:
        return False
    if not _smtp_ready():
        return False

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=clean_recipients,
    )
    msg.attach_alternative(html_body, 'text/html')
    sent = msg.send(fail_silently=False)
    return sent > 0


def _build_address_lines(order: Order) -> list[str]:
    lines = [
        f'{order.shipping_full_name} ({order.shipping_phone_number})',
        f'{order.shipping_house_number}, {order.shipping_road_name}',
    ]
    if order.shipping_landmark:
        lines.append(f'Landmark: {order.shipping_landmark}')
    lines.append(f'{order.shipping_city}, {order.shipping_state} - {order.shipping_pincode}')
    lines.append(order.shipping_country)
    return lines


def _build_items_html_and_text(items) -> tuple[str, str]:
    rows_html = []
    text_lines = []
    for item in items:
        store_name = item.suborder.seller_store_name if item.suborder_id else 'GreenNest Nursery'
        img_cell = (
            f'<img src="{escape(item.product_image_url)}" alt="{escape(item.product_name)}" '
            f'width="48" height="48" style="border-radius:8px;object-fit:cover;display:block;border:1px solid #E5EAE2;" />'
            if item.product_image_url
            else '<div style="width:48px;height:48px;border-radius:8px;background:#EAEFE6;color:#234B35;font-size:11px;line-height:48px;text-align:center;">Plant</div>'
        )
        rows_html.append(
            f"""<tr>
              <td style="padding:10px 8px;border-bottom:1px solid #EFECE2;vertical-align:top;width:56px;">{img_cell}</td>
              <td style="padding:10px 8px;border-bottom:1px solid #EFECE2;vertical-align:top;">
                <div style="font-weight:600;color:#1A2E22;font-size:14px;">{escape(item.product_name)}</div>
                <div style="font-size:12px;color:#5C6B62;">SKU: {escape(item.product_sku)} &bull; Seller: {escape(store_name)}</div>
              </td>
              <td style="padding:10px 8px;border-bottom:1px solid #EFECE2;text-align:center;font-size:13px;vertical-align:top;">{item.quantity}</td>
              <td style="padding:10px 8px;border-bottom:1px solid #EFECE2;text-align:right;font-size:13px;vertical-align:top;">{_format_inr(item.unit_price)}</td>
              <td style="padding:10px 8px;border-bottom:1px solid #EFECE2;text-align:right;font-weight:600;font-size:13px;vertical-align:top;">{_format_inr(item.line_total)}</td>
            </tr>"""
        )
        text_lines.append(
            f'- {item.product_name} (SKU: {item.product_sku}, Seller: {store_name}) '
            f'x {item.quantity} @ {_format_inr(item.unit_price)} = {_format_inr(item.line_total)}'
        )

    table_html = (
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="border-collapse:collapse;margin-top:12px;">'
        '<thead><tr style="background-color:#F8F7F1;color:#5C6B62;font-size:11px;text-transform:uppercase;">'
        '<th align="left" style="padding:8px;">Image</th>'
        '<th align="left" style="padding:8px;">Product</th>'
        '<th align="center" style="padding:8px;">Qty</th>'
        '<th align="right" style="padding:8px;">Price</th>'
        '<th align="right" style="padding:8px;">Total</th>'
        '</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody></table>'
    )
    return table_html, '\n'.join(text_lines)


def send_admin_order_notification(order: Order) -> bool:
    raw_admin_emails = (
        getattr(settings, 'ORDER_NOTIFICATION_EMAIL', '')
        or getattr(settings, 'ADMIN_NOTIFICATION_EMAIL', '')
        or ''
    ).strip()
    admin_recipients = [addr.strip() for addr in raw_admin_emails.split(',') if addr.strip()]
    if not admin_recipients:
        logger.warning(
            'Admin order notification skipped for %s: ORDER_NOTIFICATION_EMAIL is not configured.',
            order.order_number,
        )
        return False

    with transaction.atomic():
        locked = Order.objects.select_for_update().select_related('user', 'payment').prefetch_related(
            'items__suborder'
        ).get(pk=order.pk)
        if locked.admin_notified_at is not None:
            return False
        if (
            locked.order_status == Order.OrderStatus.CANCELLED
            or locked.payment_status == Order.PaymentStatus.FAILED
            or (
                locked.payment_method == Order.PaymentMethod.RAZORPAY
                and locked.payment_status != Order.PaymentStatus.PAID
            )
        ):
            logger.info(
                'Admin order notification skipped for %s (order_status=%s, payment_status=%s).',
                locked.order_number,
                locked.order_status,
                locked.payment_status,
            )
            return False

        order_time = timezone.localtime(locked.created_at).strftime('%d %b %Y, %I:%M %p')
        customer_name = (
            locked.user.get_full_name().strip()
            or locked.shipping_full_name
            or locked.user.username
        )
        customer_email = locked.user.email or 'N/A'
        customer_phone = (locked.user.phone_number or locked.shipping_phone_number or '').strip()
        phone_display = customer_phone or 'Not provided'
        delivery_instructions = (getattr(locked, 'delivery_instructions', '') or '').strip()
        payment = getattr(locked, 'payment', None)
        txn_id = payment.razorpay_payment_id if payment and payment.razorpay_payment_id else 'N/A'
        address_lines = _build_address_lines(locked)
        items_html, items_text = _build_items_html_and_text(locked.items.all())

        subject = f'New Order Received – GreenNest | Order #{locked.order_number}'
        intro = (
            f'Order #{locked.order_number} (Order ID: {locked.id}) was placed on {order_time}. '
            'Review the full customer, delivery, product, and payment breakdown below.'
        )

        instructions_html = (
            f"""
        <div style="background:#FFFBF0;border:1px solid #F0DFB4;border-radius:12px;padding:14px;margin-bottom:18px;">
          <div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#8A5A12;margin-bottom:4px;">Customer Delivery Instructions</div>
          <div style="font-size:13px;line-height:1.5;color:#31463A;">{escape(delivery_instructions)}</div>
        </div>"""
            if delivery_instructions
            else ''
        )
        instructions_text = (
            f'\nDelivery Instructions:\n{delivery_instructions}\n'
            if delivery_instructions
            else ''
        )

        body_html = f"""
        <div style="background:#F8F7F1;border-radius:12px;padding:16px;margin-bottom:18px;">
          <div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#234B35;margin-bottom:8px;">Order &amp; Payment Details</div>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="4" style="font-size:13px;">
            <tr><td style="color:#5C6B62;">Order ID:</td><td align="right"><strong>#{locked.id}</strong></td></tr>
            <tr><td style="color:#5C6B62;">Order Number:</td><td align="right"><strong>{escape(locked.order_number)}</strong></td></tr>
            <tr><td style="color:#5C6B62;">Order Date:</td><td align="right">{escape(order_time)}</td></tr>
            <tr><td style="color:#5C6B62;">Order Status:</td><td align="right"><strong>{escape(locked.order_status)}</strong></td></tr>
            <tr><td style="color:#5C6B62;">Payment Method:</td><td align="right">{escape(locked.payment_method)}</td></tr>
            <tr><td style="color:#5C6B62;">Payment Status:</td><td align="right"><strong>{escape(locked.payment_status)}</strong></td></tr>
            <tr><td style="color:#5C6B62;">Transaction ID:</td><td align="right">{escape(txn_id)}</td></tr>
          </table>
        </div>

        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-bottom:18px;">
          <tr>
            <td width="48%" valign="top" style="background:#FFFFFF;border:1px solid #E5EAE2;border-radius:12px;padding:14px;">
              <div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#234B35;margin-bottom:6px;">Customer</div>
              <div style="font-size:13px;line-height:1.5;">
                <strong>{escape(customer_name)}</strong><br/>
                Email: {escape(customer_email)}<br/>
                Phone: {escape(phone_display)}
              </div>
            </td>
            <td width="4%"></td>
            <td width="48%" valign="top" style="background:#FFFFFF;border:1px solid #E5EAE2;border-radius:12px;padding:14px;">
              <div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#234B35;margin-bottom:6px;">Delivery Address</div>
              <div style="font-size:13px;line-height:1.5;">
                {"<br/>".join(escape(line) for line in address_lines)}
              </div>
            </td>
          </tr>
        </table>
        {instructions_html}

        <div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#234B35;">Ordered Products</div>
        {items_html}

        <div style="margin-top:18px;background:#F8F7F1;border-radius:12px;padding:16px;">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="4" style="font-size:13px;">
            <tr><td style="color:#5C6B62;">Subtotal:</td><td align="right">{_format_inr(locked.subtotal)}</td></tr>
            <tr><td style="color:#5C6B62;">Discount Savings:</td><td align="right">-{_format_inr(locked.discount_amount)}</td></tr>
            <tr><td style="color:#5C6B62;">Tax:</td><td align="right">{_format_inr(locked.tax_amount)}</td></tr>
            <tr><td style="color:#5C6B62;">Delivery Charges:</td><td align="right">{_format_inr(locked.delivery_charge)}</td></tr>
            <tr><td style="border-top:1px solid #DCE5D8;padding-top:8px;font-size:16px;font-weight:700;color:#234B35;">Final Total:</td><td align="right" style="border-top:1px solid #DCE5D8;padding-top:8px;font-size:16px;font-weight:700;color:#234B35;">{_format_inr(locked.total_amount)}</td></tr>
          </table>
        </div>
        """

        text_body = (
            f'You have received a new order on GreenNest!\n\n'
            f'Order ID: #{locked.id}\n'
            f'Order Number: {locked.order_number}\n'
            f'Order Date: {order_time}\n'
            f'Order Status: {locked.order_status}\n'
            f'Payment Method: {locked.payment_method} ({locked.payment_status})\n'
            f'Transaction ID: {txn_id}\n\n'
            f'Customer Name: {customer_name}\n'
            f'Customer Email: {customer_email}\n'
            f'Customer Phone: {phone_display}\n\n'
            f'Delivery Address:\n' + '\n'.join(address_lines) + '\n'
            f'{instructions_text}\n'
            f'Ordered Products:\n{items_text}\n\n'
            f'Subtotal: {_format_inr(locked.subtotal)}\n'
            f'Discounts: -{_format_inr(locked.discount_amount)}\n'
            f'Tax: {_format_inr(locked.tax_amount)}\n'
            f'Shipping / Delivery Charges: {_format_inr(locked.delivery_charge)}\n'
            f'Final Total: {_format_inr(locked.total_amount)}\n'
        )

        html_body = _wrap_greennest_html(
            title=subject,
            heading='You have received a new order!',
            intro=intro,
            body_html=body_html,
        )

        try:
            sent = _send_html_email(
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                recipients=admin_recipients,
            )
            if sent:
                locked.admin_notified_at = timezone.now()
                locked.last_email_error = ''
                locked.save(update_fields=['admin_notified_at', 'last_email_error', 'updated_at'])
                logger.info('Admin order notification sent for order %s.', locked.order_number)
                return True
            return False
        except (smtplib.SMTPException, OSError, TimeoutError, Exception) as exc:
            logger.error(
                'Failed to send admin order notification for order %s (%s).',
                locked.order_number,
                exc.__class__.__name__,
            )
            safe_reason = exc.detail if isinstance(exc, BrevoEmailError) else exc.__class__.__name__
            locked.last_email_error = f'Admin email failed: {safe_reason}'[:500]
            locked.save(update_fields=['last_email_error', 'updated_at'])
            return False


def send_customer_order_confirmation(order: Order) -> bool:
    if not order.user.email:
        return False

    with transaction.atomic():
        locked = Order.objects.select_for_update().select_related('user').prefetch_related(
            'items__suborder'
        ).get(pk=order.pk)
        if locked.customer_confirmation_sent_at is not None:
            return False

        address_lines = _build_address_lines(locked)
        items_html, items_text = _build_items_html_and_text(locked.items.all())
        subject = f'Order Confirmed – GreenNest | Order #{locked.order_number}'
        intro = (
            f'Hi {locked.shipping_full_name or locked.user.username}, '
            f'thank you for ordering from GreenNest! Your order #{locked.order_number} is confirmed.'
        )
        body_html = f"""
        <div style="background:#F8F7F1;border-radius:12px;padding:14px;margin-bottom:16px;font-size:13px;">
          <strong>Order #{escape(locked.order_number)}</strong> &bull;
          Status: <strong>{escape(locked.order_status)}</strong> &bull;
          Payment: {escape(locked.payment_method)} ({escape(locked.payment_status)})
        </div>
        {items_html}
        <div style="margin-top:16px;font-size:13px;">
          <strong>Delivery To:</strong><br/>
          {"<br/>".join(escape(line) for line in address_lines)}
        </div>
        <div style="margin-top:16px;background:#F8F7F1;border-radius:12px;padding:14px;font-size:14px;">
          <strong>Total Payable: {_format_inr(locked.total_amount)}</strong>
          (Subtotal {_format_inr(locked.subtotal)}, Delivery {_format_inr(locked.delivery_charge)})
        </div>
        """
        text_body = (
            f'{intro}\n\nOrdered Plants:\n{items_text}\n\n'
            f'Delivery Address:\n' + '\n'.join(address_lines) + '\n\n'
            f'Total: {_format_inr(locked.total_amount)}\n'
        )
        html_body = _wrap_greennest_html(
            title=subject,
            heading='Your GreenNest order is confirmed!',
            intro=intro,
            body_html=body_html,
        )

        try:
            sent = _send_html_email(
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                recipients=[locked.user.email],
            )
            if sent:
                locked.customer_confirmation_sent_at = timezone.now()
                locked.save(update_fields=['customer_confirmation_sent_at', 'updated_at'])
                return True
            return False
        except Exception as exc:
            logger.exception('Failed to send customer confirmation email for %s.', locked.order_number)
            locked.last_email_error = f'Customer confirmation failed: {exc}'[:500]
            locked.save(update_fields=['last_email_error', 'updated_at'])
            return False


def send_customer_payment_confirmation(order: Order) -> bool:
    if not order.user.email:
        return False

    with transaction.atomic():
        locked = Order.objects.select_for_update().select_related('user', 'payment').get(pk=order.pk)
        if locked.payment_confirmation_sent_at is not None:
            return False
        payment = getattr(locked, 'payment', None)
        txn_id = payment.razorpay_payment_id if payment and payment.razorpay_payment_id else 'Verified'

        subject = f'Payment Received – GreenNest | Order #{locked.order_number}'
        intro = (
            f'We have verified your payment of {_format_inr(locked.total_amount)} '
            f'for GreenNest Order #{locked.order_number}.'
        )
        body_html = f"""
        <div style="background:#F8F7F1;border-radius:12px;padding:16px;font-size:13px;">
          <div><strong>Order Number:</strong> {escape(locked.order_number)}</div>
          <div style="margin-top:6px;"><strong>Transaction ID:</strong> {escape(txn_id)}</div>
          <div style="margin-top:6px;"><strong>Amount Paid:</strong> {_format_inr(locked.total_amount)}</div>
          <div style="margin-top:6px;"><strong>Payment Status:</strong> {escape(locked.payment_status)}</div>
        </div>
        """
        text_body = (
            f'{intro}\nOrder Number: {locked.order_number}\n'
            f'Transaction ID: {txn_id}\nAmount Paid: {_format_inr(locked.total_amount)}\n'
        )
        html_body = _wrap_greennest_html(
            title=subject,
            heading='Payment Confirmation',
            intro=intro,
            body_html=body_html,
        )

        try:
            sent = _send_html_email(
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                recipients=[locked.user.email],
            )
            if sent:
                locked.payment_confirmation_sent_at = timezone.now()
                locked.save(update_fields=['payment_confirmation_sent_at', 'updated_at'])
                return True
            return False
        except Exception as exc:
            logger.exception('Failed to send payment confirmation email for %s.', locked.order_number)
            locked.last_email_error = f'Payment confirmation failed: {exc}'[:500]
            locked.save(update_fields=['last_email_error', 'updated_at'])
            return False


def send_customer_status_email(order: Order, event_type: str, tracking_number: str = '') -> bool:
    if not order.user.email:
        return False

    copy_map = {
        'SHIPPED': (
            f'Your GreenNest Order #{order.order_number} Has Shipped',
            'Your plants are on the way!',
            f'Good news! Order #{order.order_number} has been shipped.'
            + (f' Tracking number: {tracking_number}.' if tracking_number else ''),
        ),
        'DELIVERED': (
            f'Your GreenNest Order #{order.order_number} Was Delivered',
            'Your GreenNest delivery is complete!',
            f'Order #{order.order_number} has been delivered. Enjoy your new greenery!',
        ),
        'CANCELLED': (
            f'Order Cancelled – GreenNest | Order #{order.order_number}',
            'Your order has been cancelled',
            f'Order #{order.order_number} has been cancelled.'
            + (f' Reason: {order.cancellation_reason}' if order.cancellation_reason else ''),
        ),
        'REFUNDED': (
            f'Refund Processed – GreenNest | Order #{order.order_number}',
            'Refund initiated for your order',
            f'A refund of {_format_inr(order.total_amount)} has been processed for Order #{order.order_number}.',
        ),
    }
    subject, heading, intro = copy_map.get(
        event_type,
        (
            f'Order Update – GreenNest | Order #{order.order_number}',
            'Order Status Update',
            f'Order #{order.order_number} status is now {order.order_status}.',
        ),
    )

    address_lines = _build_address_lines(order)
    body_html = f"""
    <div style="background:#F8F7F1;border-radius:12px;padding:16px;font-size:13px;">
      <div><strong>Order Number:</strong> {escape(order.order_number)}</div>
      <div style="margin-top:6px;"><strong>Order Status:</strong> {escape(order.order_status)}</div>
      <div style="margin-top:6px;"><strong>Payment Status:</strong> {escape(order.payment_status)}</div>
      {f'<div style="margin-top:6px;"><strong>Tracking Number:</strong> {escape(tracking_number)}</div>' if tracking_number else ''}
    </div>
    <div style="margin-top:14px;font-size:13px;color:#5C6B62;">
      <strong>Delivery Address:</strong><br/>
      {"<br/>".join(escape(line) for line in address_lines)}
    </div>
    """
    text_body = f'{intro}\nOrder #{order.order_number} | Status: {order.order_status} | Payment: {order.payment_status}\n'
    html_body = _wrap_greennest_html(title=subject, heading=heading, intro=intro, body_html=body_html)

    try:
        return _send_html_email(
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            recipients=[order.user.email],
        )
    except Exception:
        logger.exception('Failed to send %s email for order %s.', event_type, order.order_number)
        return False


def send_seller_suborder_notifications(order: Order) -> None:
    suborders = SellerSubOrder.objects.filter(
        order=order,
        seller__isnull=False,
        seller_notified_at__isnull=True,
    ).select_related('seller', 'seller__seller_profile', 'order').prefetch_related('items')

    for sub in suborders:
        with transaction.atomic():
            locked_sub = SellerSubOrder.objects.select_for_update().select_related(
                'seller', 'seller__seller_profile', 'order'
            ).prefetch_related('items').get(pk=sub.pk)
            if locked_sub.seller_notified_at is not None or not locked_sub.seller_id:
                continue

            profile = getattr(locked_sub.seller, 'seller_profile', None)
            recipient = (profile.business_email if profile and profile.business_email else '') or locked_sub.seller.email
            if not recipient:
                continue

            items = list(locked_sub.items.all())
            items_html, items_text = _build_items_html_and_text(items)
            subject = f'New Seller Order #{locked_sub.suborder_number} – GreenNest'
            intro = (
                f'Hello {locked_sub.seller_store_name}, you have a new order '
                f'({locked_sub.suborder_number}) from GreenNest.'
            )
            body_html = f"""
            <div style="background:#F8F7F1;border-radius:12px;padding:14px;margin-bottom:14px;font-size:13px;">
              <div><strong>Sub-Order Reference:</strong> {escape(locked_sub.suborder_number)}</div>
              <div style="margin-top:4px;"><strong>Parent Order:</strong> {escape(order.order_number)}</div>
              <div style="margin-top:4px;"><strong>Payment:</strong> {escape(order.payment_method)} ({escape(order.payment_status)})</div>
              <div style="margin-top:4px;"><strong>Deliver To:</strong> {escape(order.shipping_full_name)}, {escape(order.shipping_city)}, {escape(order.shipping_state)} - {escape(order.shipping_pincode)}</div>
            </div>
            {items_html}
            <div style="margin-top:14px;background:#F8F7F1;border-radius:12px;padding:14px;font-size:14px;">
              <strong>Your Sub-Order Total: {_format_inr(locked_sub.total_amount)}</strong>
            </div>
            """
            text_body = (
                f'{intro}\nOrder Reference: {order.order_number} / {locked_sub.suborder_number}\n'
                f'Deliver To: {order.shipping_full_name}, {order.shipping_city}, {order.shipping_state} - {order.shipping_pincode}\n\n'
                f'Your Items:\n{items_text}\n\nSub-Order Total: {_format_inr(locked_sub.total_amount)}\n'
            )
            html_body = _wrap_greennest_html(
                title=subject,
                heading='New Order for Your Nursery Store!',
                intro=intro,
                body_html=body_html,
            )

            try:
                sent = _send_html_email(
                    subject=subject,
                    text_body=text_body,
                    html_body=html_body,
                    recipients=[recipient],
                )
                if sent:
                    locked_sub.seller_notified_at = timezone.now()
                    locked_sub.save(update_fields=['seller_notified_at', 'updated_at'])
            except Exception:
                logger.exception(
                    'Failed to send seller notification for suborder %s.',
                    locked_sub.suborder_number,
                )


def dispatch_order_confirmed_notifications(order_id: int, include_payment_confirmation: bool = False) -> None:
    """Safely send admin, customer, and seller notifications after DB commit."""
    order = Order.objects.select_related('user', 'payment').prefetch_related(
        'items__suborder', 'suborders__seller__seller_profile'
    ).filter(pk=order_id).first()
    if not order:
        return

    send_admin_order_notification(order)
    send_customer_order_confirmation(order)
    if include_payment_confirmation:
        send_customer_payment_confirmation(order)
    send_seller_suborder_notifications(order)
