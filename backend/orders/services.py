from decimal import Decimal
import logging
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
import razorpay
from razorpay.errors import SignatureVerificationError

from accounts.validators import validate_mobile_number

from addresses.models import Address
from cart.models import Cart
from products.models import Product
from .emails import dispatch_order_confirmed_notifications, send_customer_status_email
from .models import Order, OrderItem, Payment, SellerSubOrder

logger = logging.getLogger(__name__)

FREE_DELIVERY_THRESHOLD = Decimal('999.00')
STANDARD_DELIVERY_FEE = Decimal('79.00')


class CheckoutError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _generate_order_number(prefix: str = 'GN') -> str:
    date_part = timezone.now().strftime('%Y%m%d')
    rand_part = secrets.token_hex(3).upper()
    return f'{prefix}-{date_part}-{rand_part}'


def calculate_cart_pricing(cart: Cart) -> dict:
    items = list(
        cart.items.select_related(
            'product',
            'product__category',
            'product__seller',
            'product__seller__seller_profile',
        ).prefetch_related(
            'product__images',
            'product__reviews',
        ).order_by('id')
    )
    if not items:
        raise CheckoutError('Your cart is empty.', status_code=400)

    vendor_groups = {}
    subtotal = Decimal('0.00')
    discount_savings = Decimal('0.00')
    tax_amount = Decimal('0.00')

    for cart_item in items:
        product = cart_item.product
        if not product.is_active or product.approval_status != Product.ApprovalStatus.APPROVED:
            raise CheckoutError(
                f'"{product.name}" is currently unavailable for purchase.',
                status_code=400,
            )
        if product.seller_id and hasattr(product.seller, 'seller_profile'):
            if product.seller.seller_profile.approval_status != 'APPROVED':
                raise CheckoutError(
                    f'"{product.name}" is temporarily unavailable.',
                    status_code=400,
                )
        if product.stock_quantity < cart_item.quantity:
            raise CheckoutError(
                f'Only {product.stock_quantity} unit(s) available for "{product.name}".',
                status_code=400,
            )

        unit_price = product.discount_price if product.discount_price is not None else product.price
        line_total = (unit_price * cart_item.quantity).quantize(Decimal('0.01'))
        if product.discount_price is not None and product.discount_price < product.price:
            discount_savings += ((product.price - product.discount_price) * cart_item.quantity).quantize(Decimal('0.01'))

        item_tax = (line_total * (product.tax_rate or Decimal('0.00')) / Decimal('100.00')).quantize(Decimal('0.01'))
        tax_amount += item_tax
        subtotal += line_total

        seller_key = product.seller_id or 0
        store_name = (
            product.seller.seller_profile.business_name
            if product.seller_id and hasattr(product.seller, 'seller_profile')
            else 'GreenNest Nursery'
        )
        if seller_key not in vendor_groups:
            vendor_groups[seller_key] = {
                'seller': product.seller,
                'seller_store_name': store_name,
                'subtotal': Decimal('0.00'),
                'items': [],
            }
        vendor_groups[seller_key]['subtotal'] += line_total
        vendor_groups[seller_key]['items'].append((cart_item, product, unit_price, line_total))

    delivery_charge = (
        Decimal('0.00') if subtotal >= FREE_DELIVERY_THRESHOLD else STANDARD_DELIVERY_FEE
    )
    total_amount = (subtotal + delivery_charge + tax_amount).quantize(Decimal('0.01'))

    vendor_list = list(vendor_groups.values())
    allocated_delivery = Decimal('0.00')
    for idx, group in enumerate(vendor_list):
        if delivery_charge == Decimal('0.00') or subtotal == Decimal('0.00'):
            share = Decimal('0.00')
        elif idx == len(vendor_list) - 1:
            share = (delivery_charge - allocated_delivery).quantize(Decimal('0.01'))
        else:
            share = (delivery_charge * group['subtotal'] / subtotal).quantize(Decimal('0.01'))
            allocated_delivery += share
        group['delivery_share'] = share
        group['total_amount'] = (group['subtotal'] + share).quantize(Decimal('0.01'))

    return {
        'items': items,
        'vendor_groups': vendor_list,
        'subtotal': subtotal.quantize(Decimal('0.01')),
        'discount_amount': discount_savings.quantize(Decimal('0.01')),
        'tax_amount': tax_amount.quantize(Decimal('0.01')),
        'delivery_charge': delivery_charge.quantize(Decimal('0.01')),
        'total_amount': total_amount,
        'free_delivery_threshold': FREE_DELIVERY_THRESHOLD,
    }


def _get_razorpay_client():
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise CheckoutError(
            'Razorpay credentials are not configured on the server. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET.',
            status_code=503,
        )
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def _deduct_stock_for_order(order: Order) -> None:
    if order.stock_deducted:
        return

    order_items = list(order.items.select_related('product').order_by('product_id'))
    product_ids = [item.product_id for item in order_items]
    locked_products = {
        p.id: p for p in Product.objects.select_for_update().filter(id__in=product_ids).order_by('id')
    }

    for item in order_items:
        product = locked_products[item.product_id]
        if not product.is_active or product.approval_status != Product.ApprovalStatus.APPROVED:
            raise CheckoutError(f'"{product.name}" is no longer available.', status_code=400)
        if product.stock_quantity < item.quantity:
            raise CheckoutError(
                f'Insufficient stock for "{product.name}" ({product.stock_quantity} left).',
                status_code=400,
            )

    for item in order_items:
        product = locked_products[item.product_id]
        product.stock_quantity -= item.quantity
        product.save(update_fields=['stock_quantity', 'updated_at'])

    order.stock_deducted = True
    order.save(update_fields=['stock_deducted', 'updated_at'])


def restore_stock_for_order(order: Order) -> None:
    if not order.stock_deducted:
        return

    order_items = list(order.items.order_by('product_id'))
    product_ids = [item.product_id for item in order_items]
    locked_products = {
        p.id: p for p in Product.objects.select_for_update().filter(id__in=product_ids).order_by('id')
    }
    for item in order_items:
        product = locked_products.get(item.product_id)
        if product:
            product.stock_quantity += item.quantity
            product.save(update_fields=['stock_quantity', 'updated_at'])

    order.stock_deducted = False
    order.save(update_fields=['stock_deducted', 'updated_at'])


def create_checkout_order(
    *,
    user,
    address_id: int,
    payment_method: str,
    idempotency_key: str = '',
    contact_phone_number: str = '',
) -> tuple[Order, dict | None]:
    clean_key = (idempotency_key or '').strip()[:64]
    clean_contact_phone = (contact_phone_number or '').strip()

    with transaction.atomic():
        if clean_key:
            existing = Order.objects.select_for_update().filter(
                user=user,
                idempotency_key=clean_key,
            ).first()
            if existing:
                rzp_payload = None
                if existing.payment_method == Order.PaymentMethod.RAZORPAY and existing.payment_status != Order.PaymentStatus.PAID:
                    payment = getattr(existing, 'payment', None)
                    if payment and payment.razorpay_order_id:
                        rzp_payload = {
                            'key_id': settings.RAZORPAY_KEY_ID,
                            'razorpay_order_id': payment.razorpay_order_id,
                            'amount': int(existing.total_amount * 100),
                            'currency': payment.currency,
                        }
                return existing, rzp_payload

        address = Address.objects.filter(pk=address_id, user=user).first()
        if not address:
            raise CheckoutError('Selected delivery address was not found.', status_code=404)

        try:
            validate_mobile_number(address.phone_number)
        except DjangoValidationError as exc:
            raise CheckoutError(
                'Selected delivery address must include a valid mobile number before checkout.',
                status_code=400,
            ) from exc

        if clean_contact_phone:
            try:
                normalized_phone = validate_mobile_number(clean_contact_phone)
            except DjangoValidationError as exc:
                raise CheckoutError(exc.messages[0], status_code=400) from exc
            if user.phone_number != normalized_phone:
                user.phone_number = normalized_phone
                user.save(update_fields=['phone_number'])
        else:
            try:
                validate_mobile_number(user.phone_number)
            except DjangoValidationError as exc:
                raise CheckoutError(
                    'A valid mobile number is required on your profile to complete checkout.',
                    status_code=400,
                ) from exc

        cart = Cart.objects.select_for_update().filter(user=user).first()
        if not cart:
            raise CheckoutError('Your cart is empty.', status_code=400)

        cart_product_ids = sorted(cart.items.values_list('product_id', flat=True))
        if not cart_product_ids:
            raise CheckoutError('Your cart is empty.', status_code=400)
        list(Product.objects.select_for_update().filter(id__in=cart_product_ids).order_by('id'))

        pricing = calculate_cart_pricing(cart)
        order_number = _generate_order_number('GN')

        order = Order.objects.create(
            user=user,
            order_number=order_number,
            shipping_full_name=address.full_name,
            shipping_phone_number=address.phone_number,
            shipping_house_number=address.house_number,
            shipping_road_name=address.road_name,
            shipping_landmark=address.landmark,
            shipping_city=address.city,
            shipping_state=address.state,
            shipping_pincode=address.pincode,
            shipping_country=address.country,
            shipping_latitude=address.latitude,
            shipping_longitude=address.longitude,
            subtotal=pricing['subtotal'],
            delivery_charge=pricing['delivery_charge'],
            discount_amount=pricing['discount_amount'],
            tax_amount=pricing['tax_amount'],
            total_amount=pricing['total_amount'],
            payment_method=payment_method,
            payment_status=Order.PaymentStatus.PENDING,
            order_status=(
                Order.OrderStatus.CONFIRMED
                if payment_method == Order.PaymentMethod.COD
                else Order.OrderStatus.PENDING
            ),
            idempotency_key=clean_key,
        )

        for idx, group in enumerate(pricing['vendor_groups'], start=1):
            suborder = SellerSubOrder.objects.create(
                order=order,
                seller=group['seller'],
                seller_store_name=group['seller_store_name'],
                suborder_number=f'{order_number}-S{idx}',
                subtotal=group['subtotal'],
                delivery_share=group['delivery_share'],
                total_amount=group['total_amount'],
                fulfillment_status=(
                    SellerSubOrder.FulfillmentStatus.CONFIRMED
                    if payment_method == Order.PaymentMethod.COD
                    else SellerSubOrder.FulfillmentStatus.PENDING
                ),
            )
            for cart_item, product, unit_price, line_total in group['items']:
                primary_img = product.image_url
                if not primary_img:
                    prefetched_images = getattr(product, '_prefetched_objects_cache', {}).get('images')
                    if prefetched_images is not None:
                        primary = next((img for img in prefetched_images if img.is_primary), None)
                        chosen = primary or (prefetched_images[0] if prefetched_images else None)
                        primary_img = chosen.image_url if chosen else ''
                    else:
                        primary_img = (
                            product.images.filter(is_primary=True).values_list('image_url', flat=True).first()
                            or product.images.values_list('image_url', flat=True).first()
                            or ''
                        )
                OrderItem.objects.create(
                    order=order,
                    suborder=suborder,
                    product=product,
                    seller=product.seller,
                    product_name=product.name,
                    product_sku=product.sku,
                    product_image_url=primary_img,
                    unit_price=unit_price,
                    tax_rate=product.tax_rate or Decimal('0.00'),
                    quantity=cart_item.quantity,
                    line_total=line_total,
                )

        if payment_method == Order.PaymentMethod.COD:
            _deduct_stock_for_order(order)
            Payment.objects.create(
                order=order,
                provider=Payment.Provider.COD,
                amount=order.total_amount,
                currency='INR',
                status=Payment.Status.CREATED,
            )
            cart.items.all().delete()
            transaction.on_commit(
                lambda oid=order.id: dispatch_order_confirmed_notifications(
                    oid, include_payment_confirmation=False
                )
            )
            return order, None

        # Razorpay online payment flow (do NOT confirm order or send emails until verified)
        client = _get_razorpay_client()
        amount_paise = int(order.total_amount * 100)
        try:
            rzp_order = client.order.create(
                {
                    'amount': amount_paise,
                    'currency': 'INR',
                    'receipt': order.order_number,
                    'payment_capture': 1,
                }
            )
        except Exception as exc:
            logger.error('Razorpay order creation failed (%s).', exc.__class__.__name__)
            raise CheckoutError(
                'Unable to initialize Razorpay payment order right now. Please check Razorpay keys or try COD.',
                status_code=503,
            ) from exc

        Payment.objects.create(
            order=order,
            provider=Payment.Provider.RAZORPAY,
            razorpay_order_id=rzp_order['id'],
            amount=order.total_amount,
            currency='INR',
            status=Payment.Status.CREATED,
            raw_payload=rzp_order,
        )

        return order, {
            'key_id': settings.RAZORPAY_KEY_ID,
            'razorpay_order_id': rzp_order['id'],
            'amount': amount_paise,
            'currency': 'INR',
        }


def verify_razorpay_signature(razorpay_order_id: str, razorpay_payment_id: str, razorpay_signature: str) -> bool:
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        return False
    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    try:
        client.utility.verify_payment_signature(
            {
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature,
            }
        )
        return True
    except SignatureVerificationError:
        return False


def verify_razorpay_webhook_signature(body_text: str, signature: str) -> bool:
    webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not webhook_secret or not signature:
        return False
    auth_pair = (settings.RAZORPAY_KEY_ID or 'key', settings.RAZORPAY_KEY_SECRET or 'secret')
    client = razorpay.Client(auth=auth_pair)
    try:
        client.utility.verify_webhook_signature(body_text, signature, webhook_secret)
        return True
    except SignatureVerificationError:
        return False


def confirm_razorpay_payment(
    *,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    user=None,
    skip_signature_check: bool = False,
    expected_amount_paise: int | None = None,
    expected_currency: str | None = None,
) -> Order:
    if not skip_signature_check and not verify_razorpay_signature(
        razorpay_order_id, razorpay_payment_id, razorpay_signature
    ):
        raise CheckoutError('Invalid Razorpay payment signature.', status_code=400)

    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related('order').filter(
            razorpay_order_id=razorpay_order_id
        ).first()
        if not payment:
            raise CheckoutError('Payment order not found.', status_code=404)

        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if user is not None and order.user_id != user.id:
            raise CheckoutError('You do not have permission to verify this order.', status_code=403)

        # Idempotent guard against duplicate verification or webhook replay
        if payment.status == Payment.Status.CAPTURED and order.payment_status == Order.PaymentStatus.PAID:
            return order

        # Guard against payment ID reuse across orders
        if (
            razorpay_payment_id
            and Payment.objects.filter(razorpay_payment_id=razorpay_payment_id)
            .exclude(pk=payment.pk)
            .exists()
        ):
            raise CheckoutError('This Razorpay payment ID has already been processed.', status_code=400)

        # Verify expected amount and currency match internal order
        order_paise = int(order.total_amount * 100)
        if payment.currency != 'INR' or payment.amount != order.total_amount:
            raise CheckoutError('Payment amount or currency mismatch.', status_code=400)
        if expected_amount_paise is not None and int(expected_amount_paise) != order_paise:
            raise CheckoutError('Captured payment amount does not match order total.', status_code=400)
        if expected_currency is not None and expected_currency.upper() != 'INR':
            raise CheckoutError('Unsupported payment currency.', status_code=400)

        _deduct_stock_for_order(order)

        payment.razorpay_payment_id = razorpay_payment_id
        if razorpay_signature:
            payment.razorpay_signature = razorpay_signature
        payment.status = Payment.Status.CAPTURED
        payment.failure_reason = ''
        payment.save(
            update_fields=[
                'razorpay_payment_id',
                'razorpay_signature',
                'status',
                'failure_reason',
                'updated_at',
            ]
        )

        order.payment_status = Order.PaymentStatus.PAID
        order.order_status = Order.OrderStatus.CONFIRMED
        order.save(update_fields=['payment_status', 'order_status', 'updated_at'])
        order.suborders.update(fulfillment_status=SellerSubOrder.FulfillmentStatus.CONFIRMED)

        cart = Cart.objects.filter(user_id=order.user_id).first()
        if cart:
            cart.items.all().delete()

        transaction.on_commit(
            lambda oid=order.id: dispatch_order_confirmed_notifications(
                oid, include_payment_confirmation=True
            )
        )
        return order


def mark_razorpay_payment_failed(*, razorpay_order_id: str, reason: str = '', user=None) -> Order:
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related('order').filter(
            razorpay_order_id=razorpay_order_id
        ).first()
        if not payment:
            raise CheckoutError('Payment order not found.', status_code=404)
        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if user is not None and order.user_id != user.id:
            raise CheckoutError('Permission denied.', status_code=403)
        if payment.status == Payment.Status.CAPTURED:
            return order

        payment.status = Payment.Status.FAILED
        payment.failure_reason = reason[:500]
        payment.save(update_fields=['status', 'failure_reason', 'updated_at'])

        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=['payment_status', 'updated_at'])
        return order


def cancel_customer_order(*, order: Order, reason: str = '') -> Order:
    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(pk=order.pk)
        if locked_order.order_status == Order.OrderStatus.CANCELLED:
            return locked_order

        if locked_order.order_status in (Order.OrderStatus.SHIPPED, Order.OrderStatus.DELIVERED):
            raise CheckoutError(
                'Orders that have already been shipped or delivered cannot be cancelled.',
                status_code=400,
            )

        if locked_order.suborders.filter(
            fulfillment_status__in=(
                SellerSubOrder.FulfillmentStatus.SHIPPED,
                SellerSubOrder.FulfillmentStatus.DELIVERED,
            )
        ).exists():
            raise CheckoutError(
                'One or more items in this order have already shipped.',
                status_code=400,
            )

        restore_stock_for_order(locked_order)

        was_paid = locked_order.payment_status == Order.PaymentStatus.PAID
        locked_order.order_status = Order.OrderStatus.CANCELLED
        locked_order.cancellation_reason = reason.strip()
        locked_order.cancelled_at = timezone.now()
        if was_paid:
            locked_order.payment_status = Order.PaymentStatus.REFUNDED
            if hasattr(locked_order, 'payment'):
                locked_order.payment.status = Payment.Status.REFUNDED
                locked_order.payment.save(update_fields=['status', 'updated_at'])
        locked_order.save()
        locked_order.suborders.update(fulfillment_status=SellerSubOrder.FulfillmentStatus.CANCELLED)

        def _notify_cancel():
            send_customer_status_email(locked_order, 'CANCELLED')
            if was_paid:
                send_customer_status_email(locked_order, 'REFUNDED')

        transaction.on_commit(_notify_cancel)
        return locked_order
