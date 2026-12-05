import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Package } from 'lucide-react';
import { ordersService } from '../api/ordersService';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';
import { formatPrice, parseApiError } from '../utils/formatters';

export default function OrdersPage() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    ordersService
      .getOrders()
      .then((res) => setOrders(res.items))
      .catch((err) => setError(parseApiError(err, 'Could not load your orders.')))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading your order history..." />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="border-b border-forest/10 pb-6">
        <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Account</p>
        <h1 className="mt-1 font-display text-3xl font-semibold text-ink">My Orders</h1>
      </div>

      {error && (
        <div className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {orders.length === 0 ? (
        <div className="mt-12">
          <EmptyState
            icon={Package}
            title="No orders yet"
            description="When you place an order on GreenNest, you can track each nursery shipment right here."
            actionLabel="Browse Plants"
            actionTo="/products"
          />
        </div>
      ) : (
        <div className="mt-8 space-y-4">
          {orders.map((order) => (
            <Link
              key={order.id}
              to={`/orders/${order.order_number}`}
              className="block rounded-2xl border border-forest/10 bg-white p-5 transition hover:border-forest/35 hover:shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-mono text-sm font-bold text-forest">{order.order_number}</p>
                  <p className="text-xs text-muted">
                    Placed {new Date(order.created_at).toLocaleDateString()} •{' '}
                    {order.items?.length || 0} item(s) • {order.suborders?.length || 1} shipment(s)
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="rounded-full bg-cream-dark px-3 py-1 text-xs font-semibold text-forest">
                    {order.order_status}
                  </span>
                  <span className="text-base font-bold text-ink">
                    {formatPrice(order.total_amount)}
                  </span>
                  <ArrowRight className="h-4 w-4 text-muted" />
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
