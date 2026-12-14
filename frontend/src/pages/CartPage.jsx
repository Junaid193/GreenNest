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
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#252B23]/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#77736A]">Your bag</p>
          <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-[#252B23]">Shopping cart</h1>
        </div>
        {items.length > 0 && (
          <button
            type="button"
            onClick={handleClear}
            className="text-sm font-medium text-[#8C6831] underline-offset-4 transition-colors hover:text-[#123D25] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/15"
          >
            Clear cart
          </button>
        )}
      </div>

      {errorMsg && (
        <div role="alert" className="mt-5 rounded-xl border border-red-200/80 bg-red-50/70 px-4 py-3 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {items.length === 0 ? (
        <div className="mt-12">
          <EmptyState
            icon={ShoppingBag}
            title="Your cart is empty"
            description="Discover leafy houseplants, flowering pots, and pet-friendly greens to brighten your home."
            actionLabel="Browse plants"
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
                  className="flex flex-col gap-4 rounded-2xl border border-[#252B23]/10 bg-white p-4 sm:flex-row sm:items-center"
                >
                  <Link
                    to={`/products/${product.slug}`}
                    className="h-24 w-24 shrink-0 overflow-hidden rounded-xl bg-[#EFECE3]"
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
                      className="font-display text-lg font-semibold text-[#252B23] capitalize transition-colors hover:text-[#123D25]"
                    >
                      {product.name}
                    </Link>
                    <p className="text-xs text-[#77736A]">{product.category_name}</p>
                    <p className="mt-1 text-sm font-semibold text-[#123D25]">
                      {formatPrice(item.unit_price)} each
                    </p>
                    <p className="text-xs text-[#77736A]">
                      {product.stock_quantity} available in stock
                    </p>
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:justify-end">
                    <div className="inline-flex items-center rounded-full border border-[#252B23]/15 bg-[#F5F0E5]/60 px-1 py-1">
                      <button
                        type="button"
                        aria-label="Decrease quantity"
                        disabled={isBusy || item.quantity <= 1}
                        onClick={() => handleQuantityChange(item, item.quantity - 1)}
                        className="inline-flex h-9 w-9 items-center justify-center rounded-full text-[#252B23] transition-colors hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:opacity-40"
                      >
                        <Minus className="h-4 w-4" aria-hidden="true" />
                      </button>
                      <span className="w-9 text-center text-sm font-semibold text-[#252B23]">{item.quantity}</span>
                      <button
                        type="button"
                        aria-label="Increase quantity"
                        disabled={isBusy || item.quantity >= product.stock_quantity}
                        onClick={() => handleQuantityChange(item, item.quantity + 1)}
                        className="inline-flex h-9 w-9 items-center justify-center rounded-full text-[#252B23] transition-colors hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:opacity-40"
                      >
                        <Plus className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </div>

                    <div className="w-24 text-right">
                      <p className="font-semibold text-[#252B23]">{formatPrice(item.subtotal)}</p>
                    </div>

                    <button
                      type="button"
                      onClick={() => handleRemove(item.id)}
                      disabled={isBusy}
                      aria-label={`Remove ${product.name}`}
                      className="inline-flex h-9 w-9 items-center justify-center rounded-full text-[#77736A] transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:opacity-40"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Summary */}
          <aside className="lg:col-span-4">
            <div className="rounded-2xl border border-[#252B23]/10 bg-white p-6">
              <h2 className="font-display text-xl font-semibold text-[#252B23]">Order summary</h2>
              <dl className="mt-5 space-y-3 border-b border-[#252B23]/10 pb-5 text-sm">
                <div className="flex justify-between">
                  <dt className="text-[#77736A]">Items ({totalItems})</dt>
                  <dd className="font-medium text-[#252B23]">{formatPrice(totalPrice)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[#77736A]">Packaging &amp; care</dt>
                  <dd className="font-medium text-[#123D25]">Complimentary</dd>
                </div>
              </dl>
              <div className="mt-5 flex items-baseline justify-between">
                <span className="text-base font-semibold text-[#252B23]">Total</span>
                <span className="text-2xl font-bold text-[#123D25]">{formatPrice(totalPrice)}</span>
              </div>
              <Link
                to="/checkout"
                className="mt-6 block w-full rounded-full bg-[#123D25] py-3 text-center text-sm font-semibold text-white transition-colors hover:bg-[#1B472A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20"
              >
                Proceed to checkout
              </Link>
              <Link
                to="/addresses"
                className="mt-3 block w-full rounded-full border border-[#252B23]/15 bg-white py-2.5 text-center text-sm font-medium text-[#252B23] transition-colors hover:border-[#123D25]/35 hover:text-[#123D25] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/15"
              >
                Manage delivery addresses
              </Link>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
