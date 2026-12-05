import { useCallback, useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, MapPin, Package, Store, XCircle } from 'lucide-react';
import { ordersService } from '../api/ordersService';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';
import PlantImage from '../components/common/PlantImage';
import { formatPrice, parseApiError } from '../utils/formatters';

const TRACKING_STEPS = ['PENDING', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED'];

export default function OrderDetailPage() {
  const { orderNumber } = useParams();
  const location = useLocation();
  const justPlaced = Boolean(location.state?.justPlaced);

  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [cancelling, setCancelling] = useState(false);

  const loadOrder = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await ordersService.getOrderByNumber(orderNumber);
      setOrder(data);
    } catch (err) {
      setError(parseApiError(err, 'Order not found.'));
    } finally {
      setLoading(false);
    }
  }, [orderNumber]);

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  const handleCancel = async () => {
    setError('');
    setCancelling(true);
    try {
      const updated = await ordersService.cancelOrder(orderNumber, 'Cancelled by customer');
      setOrder(updated);
    } catch (err) {
      setError(parseApiError(err, 'Could not cancel this order.'));
    } finally {
      setCancelling(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading order details..." />
      </div>
    );
  }

  if (!order) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8">
        <EmptyState
          icon={Package}
          title="Order not found"
          description={error}
          actionLabel="My Orders"
          actionTo="/orders"
        />
      </div>
    );
  }

  const currentStepIdx = TRACKING_STEPS.indexOf(order.order_status);
  const canCancel = !['SHIPPED', 'DELIVERED', 'CANCELLED'].includes(order.order_status);

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <Link to="/orders" className="inline-flex items-center gap-1.5 text-sm font-medium text-forest hover:underline">
        <ArrowLeft className="h-4 w-4" />
        Back to My Orders
      </Link>

      {justPlaced && (
        <div className="mt-5 flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-5 py-4 text-sm text-emerald-900">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-700" />
          <span>
            Order <strong>{order.order_number}</strong> confirmed! Thank you for shopping with GreenNest.
          </span>
        </div>
      )}

      {error && (
        <div role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-6 flex flex-wrap items-start justify-between gap-4 border-b border-forest/10 pb-6">
        <div>
          <p className="font-mono text-sm font-semibold text-terracotta">{order.order_number}</p>
          <h1 className="mt-1 font-display text-3xl font-semibold text-ink">Order Details</h1>
          <p className="mt-1 text-xs text-muted">
            Placed on {new Date(order.created_at).toLocaleString()} • Payment:{' '}
            <strong>{order.payment_method}</strong> ({order.payment_status})
          </p>
        </div>

        <div className="flex items-center gap-3">
          <span className="rounded-full bg-forest px-4 py-1.5 text-xs font-semibold text-cream">
            {order.order_status}
          </span>
          {canCancel && (
            <button
              type="button"
              disabled={cancelling}
              onClick={handleCancel}
              className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-4 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-60"
            >
              <XCircle className="h-3.5 w-3.5" />
              {cancelling ? 'Cancelling...' : 'Cancel Order'}
            </button>
          )}
        </div>
      </div>

      {/* Order Tracking Timeline */}
      {order.order_status !== 'CANCELLED' && (
        <div className="mt-6 rounded-2xl border border-forest/10 bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Order Tracking</p>
          <div className="mt-4 grid grid-cols-5 gap-2">
            {TRACKING_STEPS.map((step, idx) => {
              const reached = currentStepIdx >= idx;
              return (
                <div key={step} className="text-center">
                  <div
                    className={`mx-auto h-2.5 rounded-full ${
                      reached ? 'bg-forest' : 'bg-cream-dark'
                    }`}
                  />
                  <p
                    className={`mt-2 text-[11px] font-semibold ${
                      reached ? 'text-forest' : 'text-muted'
                    }`}
                  >
                    {step}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Multi-Seller Shipments */}
      <div className="mt-6 space-y-5">
        {order.suborders?.map((sub) => (
          <div key={sub.id} className="rounded-2xl border border-forest/10 bg-white p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-forest/10 pb-3">
              <div className="flex items-center gap-2">
                <Store className="h-4 w-4 text-forest" />
                <span className="font-semibold text-ink">{sub.seller_store_name}</span>
                <span className="font-mono text-xs text-muted">({sub.suborder_number})</span>
              </div>
              <div className="flex items-center gap-2 text-xs">
                {sub.tracking_number && (
                  <span className="rounded bg-cream px-2 py-0.5 font-mono text-ink">
                    Tracking: {sub.tracking_number}
                  </span>
                )}
                <span className="rounded-full bg-cream-dark px-3 py-0.5 font-semibold text-forest">
                  {sub.fulfillment_status}
                </span>
              </div>
            </div>

            <div className="mt-4 space-y-3">
              {sub.items?.map((item) => (
                <div key={item.id} className="flex items-center gap-4">
                  <div className="h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-cream-dark">
                    <PlantImage
                      src={item.product_image_url}
                      alt={item.product_name}
                      className="h-full w-full"
                    />
                  </div>
                  <div className="min-w-0 flex-1">
                    <Link
                      to={`/products/${item.product_slug}`}
                      className="font-medium text-ink capitalize hover:text-forest hover:underline"
                    >
                      {item.product_name}
                    </Link>
                    <p className="text-xs text-muted">
                      Qty: {item.quantity} × {formatPrice(item.unit_price)}
                    </p>
                  </div>
                  <p className="font-semibold text-ink">{formatPrice(item.line_total)}</p>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Address & Payment Totals */}
      <div className="mt-6 grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-forest/10 bg-white p-5 text-sm">
          <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-ink">
            <MapPin className="h-4 w-4 text-terracotta" />
            Delivery Address
          </h2>
          <p className="mt-3 font-semibold text-ink">{order.shipping_full_name}</p>
          <p className="text-xs text-muted">{order.shipping_phone_number}</p>
          <p className="mt-2 text-xs leading-relaxed text-ink/85">
            {order.shipping_house_number}, {order.shipping_road_name}
            {order.shipping_landmark ? `, ${order.shipping_landmark}` : ''}
            <br />
            {order.shipping_city}, {order.shipping_state} - {order.shipping_pincode}
            <br />
            {order.shipping_country}
          </p>
        </div>

        <div className="rounded-2xl border border-forest/10 bg-white p-5 text-sm">
          <h2 className="font-display text-lg font-semibold text-ink">Payment Summary</h2>
          <dl className="mt-3 space-y-2 text-xs">
            <div className="flex justify-between">
              <dt className="text-muted">Subtotal</dt>
              <dd>{formatPrice(order.subtotal)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Delivery</dt>
              <dd>{Number(order.delivery_charge) === 0 ? 'Free' : formatPrice(order.delivery_charge)}</dd>
            </div>
            {Number(order.tax_amount) > 0 && (
              <div className="flex justify-between">
                <dt className="text-muted">Tax</dt>
                <dd>{formatPrice(order.tax_amount)}</dd>
              </div>
            )}
            <div className="flex justify-between border-t border-forest/10 pt-2 text-base font-bold text-forest">
              <dt>Total</dt>
              <dd>{formatPrice(order.total_amount)}</dd>
            </div>
          </dl>
        </div>
      </div>
    </div>
  );
}
