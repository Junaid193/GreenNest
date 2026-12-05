import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, ShoppingBag, Trash2 } from 'lucide-react';
import { useWishlist } from '../context/WishlistContext';
import { useCart } from '../context/CartContext';
import { formatPrice, getPrimaryImage, parseApiError } from '../utils/formatters';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';
import PlantImage from '../components/common/PlantImage';

export default function WishlistPage() {
  const { items, loading, removeFromWishlist } = useWishlist();
  const { addToCart } = useCart();
  const [busyProductId, setBusyProductId] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  const handleMoveToCart = async (product) => {
    setErrorMsg('');
    setBusyProductId(product.id);
    try {
      await addToCart(product.id, 1);
      await removeFromWishlist(product.id);
    } catch (err) {
      setErrorMsg(parseApiError(err, 'Could not move item to cart.'));
    } finally {
      setBusyProductId(null);
    }
  };

  if (loading && items.length === 0) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading your saved plants..." />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="border-b border-forest/10 pb-6">
        <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Saved</p>
        <h1 className="mt-1 font-display text-3xl font-semibold text-ink">My Wishlist</h1>
      </div>

      {errorMsg && (
        <div className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {items.length === 0 ? (
        <div className="mt-12">
          <EmptyState
            icon={Heart}
            title="Your wishlist is empty"
            description="Save plants you love while browsing so you can easily find and order them later."
            actionLabel="Discover Plants"
            actionTo="/products"
          />
        </div>
      ) : (
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {items.map((entry) => {
            const product = entry.product;
            const outOfStock = product.stock_quantity <= 0;
            const effectivePrice = product.discount_price || product.price;
            const isBusy = busyProductId === product.id;

            return (
              <div
                key={entry.id}
                className="flex flex-col overflow-hidden rounded-2xl border border-forest/10 bg-white shadow-sm"
              >
                <Link to={`/products/${product.slug}`} className="aspect-[4/4] bg-cream-dark">
                  <PlantImage
                    src={getPrimaryImage(product)}
                    alt={product.name}
                    className="h-full w-full"
                  />
                </Link>
                <div className="flex flex-1 flex-col p-4">
                  <Link
                    to={`/products/${product.slug}`}
                    className="font-display text-lg font-semibold text-ink capitalize hover:text-forest"
                  >
                    {product.name}
                  </Link>
                  <p className="mt-1 text-base font-bold text-forest">
                    {formatPrice(effectivePrice)}
                  </p>

                  <div className="mt-auto flex gap-2 pt-4">
                    <button
                      type="button"
                      disabled={outOfStock || isBusy}
                      onClick={() => handleMoveToCart(product)}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-full bg-forest px-3 py-2 text-xs font-semibold text-cream transition hover:bg-forest-dark disabled:cursor-not-allowed disabled:bg-muted/40"
                    >
                      <ShoppingBag className="h-3.5 w-3.5" />
                      {outOfStock ? 'Out of Stock' : isBusy ? 'Moving...' : 'Move to Cart'}
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => removeFromWishlist(product.id)}
                      aria-label={`Remove ${product.name}`}
                      className="flex h-9 w-9 items-center justify-center rounded-full border border-forest/15 text-muted hover:border-red-300 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
