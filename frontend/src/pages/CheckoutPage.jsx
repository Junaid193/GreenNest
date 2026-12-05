import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CreditCard, MapPin, Plus, ShieldCheck, ShoppingBag, Truck } from 'lucide-react';
import { addressService } from '../api/addressService';
import { ordersService } from '../api/ordersService';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';
import { formatPrice, parseApiError } from '../utils/formatters';

function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export default function CheckoutPage() {
  const { user } = useAuth();
  const { items, fetchCart } = useCart();
  const navigate = useNavigate();

  const [addresses, setAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState(null);
  const [preview, setPreview] = useState(null);
  const [paymentMethod, setPaymentMethod] = useState('COD');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // Stable idempotency key per checkout attempt prevents duplicate orders on double-click
  const idempotencyKeyRef = useRef(
    `gn-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
  );

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const [addrRes, prevRes] = await Promise.all([
          addressService.getAddresses(),
          ordersService.getCheckoutPreview(),
        ]);
        if (!active) return;
        setAddresses(addrRes.items);
        const def = addrRes.items.find((a) => a.is_default) || addrRes.items[0];
        if (def) setSelectedAddressId(def.id);
        setPreview(prevRes);
      } catch (err) {
        if (!active) return;
        setError(parseApiError(err, 'Unable to load checkout details.'));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const handlePlaceOrder = async () => {
    setError('');
    if (!selectedAddressId) {
      setError('Please select or add a delivery address first.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await ordersService.placeOrder({
        address_id: selectedAddressId,
        payment_method: paymentMethod,
        idempotency_key: idempotencyKeyRef.current,
      });

      if (paymentMethod === 'COD') {
        await fetchCart();
        navigate(`/orders/${res.order.order_number}`, {
          replace: true,
          state: { justPlaced: true },
        });
        return;
      }

      // Razorpay Checkout
      const rzpReady = await loadRazorpayScript();
      if (!rzpReady || !res.razorpay?.razorpay_order_id) {
        setError('Unable to load Razorpay Checkout right now. Please try again or use Cash on Delivery.');
        setSubmitting(false);
        return;
      }

      const options = {
        key: res.razorpay.key_id,
        amount: res.razorpay.amount,
        currency: res.razorpay.currency,
        name: 'GreenNest',
        description: `Order ${res.order.order_number}`,
        order_id: res.razorpay.razorpay_order_id,
        prefill: {
          name: user?.username || '',
          email: user?.email || '',
          contact: user?.phone_number || '',
        },
        theme: { color: '#234B35' },
        handler: async (response) => {
          try {
            const verified = await ordersService.verifyRazorpayPayment({
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
            });
            await fetchCart();
            navigate(`/orders/${verified.order.order_number}`, {
              replace: true,
              state: { justPlaced: true },
            });
          } catch (verifyErr) {
            setError(parseApiError(verifyErr, 'Payment verification failed.'));
            setSubmitting(false);
          }
        },
        modal: {
          ondismiss: () => {
            setSubmitting(false);
          },
        },
      };

      const rzpInstance = new window.Razorpay(options);
      rzpInstance.on('payment.failed', async (failEvent) => {
        try {
          await ordersService.markPaymentFailed({
            razorpay_order_id: res.razorpay.razorpay_order_id,
            reason: failEvent?.error?.description || 'Payment failed',
          });
        } catch {
          // ignore
        }
        setError(failEvent?.error?.description || 'Payment was not completed.');
        setSubmitting(false);
      });
      rzpInstance.open();
    } catch (err) {
      setError(parseApiError(err, 'Could not place your order.'));
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Preparing checkout..." />
      </div>
    );
  }

  if (items.length === 0 || !preview) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
        <EmptyState
          icon={ShoppingBag}
          title="Your cart is empty"
          description="Add plants to your cart before proceeding to checkout."
          actionLabel="Browse Plants"
          actionTo="/products"
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="border-b border-forest/10 pb-6">
        <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Checkout</p>
        <h1 className="mt-1 font-display text-3xl font-semibold text-ink">Complete Your Order</h1>
      </div>

      {error && (
        <div role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        {/* Left: Address & Payment Method */}
        <div className="space-y-6 lg:col-span-7">
          {/* Delivery Address Selection */}
          <section className="rounded-2xl border border-forest/10 bg-white p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 font-display text-xl font-semibold text-ink">
                <MapPin className="h-5 w-5 text-terracotta" />
                1. Delivery Address
              </h2>
              <Link
                to="/addresses"
                className="inline-flex items-center gap-1 text-xs font-semibold text-forest hover:underline"
              >
                <Plus className="h-3.5 w-3.5" />
                Add / Manage Addresses
              </Link>
            </div>

            {addresses.length === 0 ? (
              <div className="mt-4 rounded-xl border border-dashed border-forest/20 bg-cream/50 p-5 text-center">
                <p className="text-sm text-muted">No saved addresses yet.</p>
                <Link
                  to="/addresses"
                  className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-forest px-5 py-2 text-xs font-semibold text-cream"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Pin Delivery Address on Map
                </Link>
              </div>
            ) : (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {addresses.map((addr) => {
                  const active = selectedAddressId === addr.id;
                  return (
                    <button
                      key={addr.id}
                      type="button"
                      onClick={() => setSelectedAddressId(addr.id)}
                      className={`rounded-xl border p-4 text-left text-sm transition ${
                        active
                          ? 'border-forest bg-cream/60 ring-1 ring-forest/30'
                          : 'border-forest/15 bg-white hover:border-forest/40'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold uppercase tracking-wider text-forest">
                          {addr.address_type}
                        </span>
                        {addr.is_default && (
                          <span className="rounded-full bg-forest px-2 py-0.5 text-[10px] font-semibold text-cream">
                            Default
                          </span>
                        )}
                      </div>
                      <p className="mt-1.5 font-semibold text-ink">{addr.full_name}</p>
                      <p className="text-xs text-muted">{addr.phone_number}</p>
                      <p className="mt-1.5 text-xs leading-relaxed text-ink/85">
                        {addr.house_number}, {addr.road_name}, {addr.city}, {addr.state} -{' '}
                        {addr.pincode}
                      </p>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          {/* Payment Method */}
          <section className="rounded-2xl border border-forest/10 bg-white p-6">
            <h2 className="flex items-center gap-2 font-display text-xl font-semibold text-ink">
              <CreditCard className="h-5 w-5 text-forest" />
              2. Payment Method
            </h2>

            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => setPaymentMethod('COD')}
                className={`flex items-start gap-3 rounded-xl border p-4 text-left transition ${
                  paymentMethod === 'COD'
                    ? 'border-forest bg-cream/60 ring-1 ring-forest/30'
                    : 'border-forest/15 bg-white hover:border-forest/40'
                }`}
              >
                <Truck className="mt-0.5 h-5 w-5 text-forest" />
                <div>
                  <p className="text-sm font-semibold text-ink">Cash on Delivery</p>
                  <p className="text-xs text-muted">Pay when your plants arrive safely.</p>
                </div>
              </button>

              <button
                type="button"
                onClick={() => setPaymentMethod('RAZORPAY')}
                className={`flex items-start gap-3 rounded-xl border p-4 text-left transition ${
                  paymentMethod === 'RAZORPAY'
                    ? 'border-forest bg-cream/60 ring-1 ring-forest/30'
                    : 'border-forest/15 bg-white hover:border-forest/40'
                }`}
              >
                <ShieldCheck className="mt-0.5 h-5 w-5 text-terracotta" />
                <div>
                  <p className="text-sm font-semibold text-ink">Razorpay Online</p>
                  <p className="text-xs text-muted">UPI, cards, wallets &amp; netbanking.</p>
                </div>
              </button>
            </div>
          </section>
        </div>

        {/* Right: Server-Calculated Summary */}
        <aside className="lg:col-span-5">
          <div className="rounded-2xl border border-forest/10 bg-white p-6 shadow-xs">
            <h2 className="font-display text-xl font-semibold text-ink">Order Summary</h2>

            <div className="mt-4 space-y-2 border-b border-forest/10 pb-4">
              {preview.vendors?.map((v, idx) => (
                <div key={idx} className="flex justify-between text-xs text-muted">
                  <span>
                    {v.seller_store_name} ({v.item_count} item{v.item_count > 1 ? 's' : ''})
                  </span>
                  <span className="font-medium text-ink">{formatPrice(v.subtotal)}</span>
                </div>
              ))}
            </div>

            <dl className="mt-4 space-y-2.5 border-b border-forest/10 pb-4 text-sm">
              <div className="flex justify-between">
                <dt className="text-muted">Subtotal</dt>
                <dd className="font-medium text-ink">{formatPrice(preview.subtotal)}</dd>
              </div>
              {Number(preview.discount_amount) > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <dt>Discount Savings</dt>
                  <dd>-{formatPrice(preview.discount_amount)}</dd>
                </div>
              )}
              {Number(preview.tax_amount) > 0 && (
                <div className="flex justify-between">
                  <dt className="text-muted">Estimated Tax</dt>
                  <dd className="font-medium text-ink">{formatPrice(preview.tax_amount)}</dd>
                </div>
              )}
              <div className="flex justify-between">
                <dt className="text-muted">
                  Delivery {Number(preview.delivery_charge) === 0 ? '(Free above ₹999)' : ''}
                </dt>
                <dd className="font-medium text-ink">
                  {Number(preview.delivery_charge) === 0
                    ? 'Free'
                    : formatPrice(preview.delivery_charge)}
                </dd>
              </div>
            </dl>

            <div className="mt-4 flex items-baseline justify-between">
              <span className="text-base font-semibold text-ink">Total Payable</span>
              <span className="text-2xl font-bold text-forest">
                {formatPrice(preview.total_amount)}
              </span>
            </div>

            <button
              type="button"
              disabled={submitting || !selectedAddressId}
              onClick={handlePlaceOrder}
              className="mt-6 w-full rounded-full bg-forest py-3.5 text-sm font-semibold text-cream shadow-xs transition hover:bg-forest-dark disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting
                ? 'Processing Order...'
                : paymentMethod === 'RAZORPAY'
                  ? 'Pay Securely with Razorpay'
                  : 'Place Cash on Delivery Order'}
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}
