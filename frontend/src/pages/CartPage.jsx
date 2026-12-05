import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react';
import { useCart } from '../context/CartContext';
import { formatPrice, getPrimaryImage, parseApiError } from '../utils/formatters';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';
import PlantImage from '../components/common/PlantImage';

export default function CartPage() {
  const { items, totalItems, totalPrice, loading, updateItemQuantity, removeItem, clearCart } =
    useCart();
  const [busyId, setBusyId] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  const handleQuantityChange = async (item, newQty) => {
    setErrorMsg('');
    if (newQty < 1) return;
    setBusyId(item.id);
    try {
      await updateItemQuantity(item.id, newQty);
    } catch (err) {
      setErrorMsg(parseApiError(err, 'Could not update quantity.'));
    } finally {
      setBusyId(null);
    }
  };

  const handleRemove = async (itemId) => {
    setErrorMsg('');
    setBusyId(itemId);
    try {
      await removeItem(itemId);
    } catch (err) {
      setErrorMsg(parseApiError(err, 'Could not remove item.'));
    } finally {
      setBusyId(null);
    }
  };

  const handleClear = async () => {
    setErrorMsg('');
    try {
      await clearCart();
    } catch (err) {
      setErrorMsg(parseApiError(err, 'Could not clear cart.'));
    }
  };

  if (loading && items.length === 0) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading your cart..." />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-forest/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Your Bag</p>
          <h1 className="mt-1 font-display text-3xl font-semibold text-ink">Shopping Cart</h1>
        </div>
        {items.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            className="text-sm font-medium text-terracotta-dark hover:underline"
          >
            Clear cart
          </button>
        )}
      </div>

      {errorMsg && (
        <div className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {items.length === 0 ? (
        <div className="mt-12">
          <EmptyState
            icon={ShoppingBag}
            title="Your cart is empty"
            description="Discover leafy houseplants, flowering pots, and pet-friendly greens to brighten your home."
            actionLabel="Browse Plants"
            actionTo="/products"
          />
        </div>
      ) : (
        <div className="mt-8 grid gap-8 lg:grid-cols-12">
          {/* Items */}
          <div className="space-y-4 lg:col-span-8">
            {items.map((item) => {
              const product = item.product;
              const isBusy = busyId === item.id;
              return (
                <div
                  key={item.id}
                  className="flex flex-col gap-4 rounded-2xl border border-forest/10 bg-white p-4 sm:flex-row sm:items-center"
                >
                  <Link
                    to={`/products/${product.slug}`}
                    className="h-24 w-24 shrink-0 overflow-hidden rounded-xl bg-cream-dark"
                  >
                    <PlantImage
                      src={getPrimaryImage(product)}
                      alt={product.name}
                      className="h-full w-full"
                    />
                  </Link>

                  <div className="min-w-0 flex-1">
                    <Link
                      to={`/products/${product.slug}`}
                      className="font-display text-lg font-semibold text-ink capitalize hover:text-forest"
                    >
                      {product.name}
                    </Link>
                    <p className="text-xs text-muted">{product.category_name}</p>
                    <p className="mt-1 text-sm font-semibold text-forest">
                      {formatPrice(item.unit_price)} each
                    </p>
                    <p className="text-xs text-muted">
                      {product.stock_quantity} available in stock
                    </p>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:justify-end">
                    <div className="inline-flex items-center rounded-full border border-forest/20 bg-cream px-1.5 py-1">
                      <button
                        type="button"
                        aria-label="Decrease quantity"
                        disabled={isBusy || item.quantity <= 1}
                        onClick={() => handleQuantityChange(item, item.quantity - 1)}
                        className="flex h-7 w-7 items-center justify-center rounded-full hover:bg-white disabled:opacity-40"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span className="w-8 text-center text-sm font-semibold">{item.quantity}</span>
                      <button
                        type="button"
                        aria-label="Increase quantity"
                        disabled={isBusy || item.quantity >= product.stock_quantity}
                        onClick={() => handleQuantityChange(item, item.quantity + 1)}
                        className="flex h-7 w-7 items-center justify-center rounded-full hover:bg-white disabled:opacity-40"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <div className="w-24 text-right">
                      <p className="font-semibold text-ink">{formatPrice(item.subtotal)}</p>
                    </div>

                    <button
                      type="button"
                      onClick={() => handleRemove(item.id)}
                      disabled={isBusy}
                      aria-label={`Remove ${product.name}`}
                      className="rounded-full p-2 text-muted transition hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Summary */}
          <aside className="lg:col-span-4">
            <div className="rounded-2xl border border-forest/10 bg-white p-6 shadow-sm">
              <h2 className="font-display text-xl font-semibold text-ink">Order Summary</h2>
              <dl className="mt-5 space-y-3 border-b border-forest/10 pb-5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-muted">Items ({totalItems})</dt>
                  <dd className="font-medium text-ink">{formatPrice(totalPrice)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-muted">Packaging &amp; Care</dt>
                  <dd className="font-medium text-forest">Complimentary</dd>
                </div>
              </dl>
              <div className="mt-5 flex items-baseline justify-between">
                <span className="text-base font-semibold text-ink">Total</span>
                <span className="text-2xl font-bold text-forest">{formatPrice(totalPrice)}</span>
              </div>
              <Link
                to="/checkout"
                className="mt-6 block w-full rounded-full bg-forest py-3 text-center text-sm font-semibold text-cream transition hover:bg-forest-dark"
              >
                Proceed to Checkout
              </Link>
              <Link
                to="/addresses"
                className="mt-2.5 block w-full rounded-full border border-forest/20 bg-white py-2.5 text-center text-xs font-semibold text-forest transition hover:bg-cream"
              >
                Manage Delivery Addresses
              </Link>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
