import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Heart, ShoppingBag, Sun, PawPrint, Check, Star } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useWishlist } from '../../context/WishlistContext';
import { formatPrice, getPrimaryImage, getSunlightLabel, parseApiError } from '../../utils/formatters';
import PlantImage from '../common/PlantImage';

export default function ProductCard({ product }) {
  const { isAuthenticated } = useAuth();
  const { addToCart } = useCart();
  const { isWishlisted, toggleWishlist } = useWishlist();
  const navigate = useNavigate();
  const location = useLocation();

  const [adding, setAdding] = useState(false);
  const [addedFeedback, setAddedFeedback] = useState(false);
  const [togglingWish, setTogglingWish] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const imageSrc = getPrimaryImage(product);
  const wishlisted = isWishlisted(product.id);
  const outOfStock = product.stock_quantity <= 0;
  const effectivePrice = product.discount_price || product.price;
  const hasDiscount =
    Boolean(product.discount_price) && Number(product.discount_price) < Number(product.price);

  const handleAddToCart = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setErrorMsg('');

    if (!isAuthenticated) {
      navigate('/login', { state: { from: location } });
      return;
    }

    setAdding(true);
    try {
      await addToCart(product.id, 1);
      setAddedFeedback(true);
      setTimeout(() => setAddedFeedback(false), 1800);
    } catch (err) {
      setErrorMsg(parseApiError(err, 'Could not add to cart.'));
    } finally {
      setAdding(false);
    }
  };

  const handleWishlist = async (e) => {
    e.preventDefault();
    e.stopPropagation();

    if (!isAuthenticated) {
      navigate('/login', { state: { from: location } });
      return;
    }

    setTogglingWish(true);
    try {
      await toggleWishlist(product.id);
    } finally {
      setTogglingWish(false);
    }
  };

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-forest/10 bg-white transition duration-300 hover:-translate-y-0.5 hover:shadow-md">
      <Link to={`/products/${product.slug}`} className="relative block aspect-[4/4.3] overflow-hidden bg-cream-dark">
        <PlantImage
          src={imageSrc}
          alt={product.name}
          className="h-full w-full transition duration-500 group-hover:scale-105"
        />

        <div className="absolute top-3 left-3 flex flex-wrap gap-1.5">
          {hasDiscount && (
            <span className="rounded-full bg-terracotta px-2.5 py-1 text-[11px] font-semibold tracking-wide text-white shadow-sm">
              Save {Math.round(((Number(product.price) - Number(product.discount_price)) / Number(product.price)) * 100)}%
            </span>
          )}
          {product.is_featured && (
            <span className="rounded-full bg-forest/90 px-2.5 py-1 text-[11px] font-medium text-cream shadow-sm">
              Featured
            </span>
          )}
          {outOfStock && (
            <span className="rounded-full bg-ink/80 px-2.5 py-1 text-[11px] font-medium text-white">
              Out of Stock
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={handleWishlist}
          disabled={togglingWish}
          aria-label={wishlisted ? `Remove ${product.name} from wishlist` : `Save ${product.name} to wishlist`}
          className={`absolute top-3 right-3 flex h-9 w-9 items-center justify-center rounded-full border transition ${
            wishlisted
              ? 'border-terracotta bg-terracotta text-white shadow-sm'
              : 'border-white/70 bg-white/85 text-forest hover:bg-white'
          }`}
        >
          <Heart className={`h-4 w-4 ${wishlisted ? 'fill-current' : ''}`} />
        </button>
      </Link>

      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-center justify-between gap-2 text-xs text-muted">
          <span className="truncate font-medium uppercase tracking-wider text-forest/75">
            {product.category_name || 'Plants'}
          </span>
          {product.pet_safe && (
            <span className="inline-flex items-center gap-1 text-[11px] text-forest" title="Pet Friendly">
              <PawPrint className="h-3 w-3" />
              Pet safe
            </span>
          )}
        </div>

        <Link to={`/products/${product.slug}`} className="mt-1.5 block">
          <h3 className="font-display text-lg font-semibold leading-snug text-ink capitalize transition group-hover:text-forest">
            {product.name}
          </h3>
          {product.scientific_name && (
            <p className="mt-0.5 truncate text-xs italic text-muted">{product.scientific_name}</p>
          )}
        </Link>

        {product.seller_store_name && (
          <p className="mt-1 truncate text-xs font-medium text-forest/80">
            By {product.seller_store_name}
          </p>
        )}

        <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-muted">
          {product.sunlight && (
            <span className="inline-flex items-center gap-1">
              <Sun className="h-3.5 w-3.5 text-terracotta" />
              {getSunlightLabel(product.sunlight)}
            </span>
          )}
          {product.review_count > 0 && (
            <span className="inline-flex items-center gap-1 font-medium text-ink">
              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
              {product.average_rating} ({product.review_count})
            </span>
          )}
        </div>

        <div className="mt-auto pt-4">
          <div className="flex items-baseline gap-2">
            <span className="text-lg font-bold text-forest">{formatPrice(effectivePrice)}</span>
            {hasDiscount && (
              <span className="text-sm text-muted line-through">{formatPrice(product.price)}</span>
            )}
          </div>

          {errorMsg && <p className="mt-1.5 text-xs text-red-600">{errorMsg}</p>}

          <button
            type="button"
            onClick={handleAddToCart}
            disabled={outOfStock || adding}
            className={`mt-3 flex w-full items-center justify-center gap-2 rounded-full px-4 py-2.5 text-sm font-medium transition ${
              outOfStock
                ? 'cursor-not-allowed bg-cream-dark text-muted'
                : addedFeedback
                  ? 'bg-sage/40 text-forest-dark'
                  : 'bg-forest text-cream hover:bg-forest-dark'
            }`}
          >
            {addedFeedback ? (
              <>
                <Check className="h-4 w-4" />
                Added to Cart
              </>
            ) : (
              <>
                <ShoppingBag className="h-4 w-4" />
                {outOfStock ? 'Unavailable' : adding ? 'Adding...' : 'Add to Cart'}
              </>
            )}
          </button>
        </div>
      </div>
    </article>
  );
}
