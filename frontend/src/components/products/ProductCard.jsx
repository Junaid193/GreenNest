import { memo, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Check, Heart, ShoppingCart, Star } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useWishlist } from '../../context/WishlistContext';
import { useToast } from '../../context/ToastContext';
import { formatPrice, getPrimaryImage, parseApiError } from '../../utils/formatters';
import PlantImage from '../common/PlantImage';

function ProductCard({ product, badgeLabel = '' }) {
  const { isAuthenticated } = useAuth();
  const { addToCart } = useCart();
  const { isWishlisted, toggleWishlist } = useWishlist();
  const toast = useToast();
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
  const discountPercent = hasDiscount
    ? Math.round(((Number(product.price) - Number(product.discount_price)) / Number(product.price)) * 100)
    : 0;

  let pillText = badgeLabel;
  let pillTone = 'bg-[#123D25] text-white';
  if (outOfStock) {
    pillText = 'Out of Stock';
    pillTone = 'bg-[#252B23]/85 text-white';
  } else if (hasDiscount && discountPercent > 0) {
    pillText = `${discountPercent}% Off`;
    pillTone = 'bg-[#1B472A] text-white';
  } else if (!pillText && product.is_featured) {
    pillText = 'Featured';
    pillTone = 'bg-[#123D25] text-white';
  } else if (!pillText && product.review_count >= 3) {
    pillText = 'Popular';
    pillTone = 'bg-[#1B472A] text-white';
  }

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
      toast.success('Added to cart', product.name);
      setTimeout(() => setAddedFeedback(false), 1800);
    } catch (err) {
      const msg = parseApiError(err, 'Could not add to cart.');
      setErrorMsg(msg);
      toast.error('Could not add to cart', msg);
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
      const saved = await toggleWishlist(product.id);
      toast.info(saved ? 'Saved to wishlist' : 'Removed from wishlist', product.name);
    } catch (err) {
      toast.error('Wishlist update failed', parseApiError(err));
    } finally {
      setTogglingWish(false);
    }
  };

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-[#252B23]/8 bg-white shadow-[0_2px_12px_rgba(18,61,37,0.04)] transition duration-300 hover:-translate-y-0.5 hover:shadow-[0_12px_28px_rgba(18,61,37,0.08)]">
      <Link
        to={`/products/${product.slug}`}
        className="relative block aspect-[4/3.5] overflow-hidden bg-[#EFECE3]"
      >
        <PlantImage
          src={imageSrc}
          alt={product.name}
          className="h-full w-full transition duration-500 group-hover:scale-105"
        />

        {pillText && (
          <span
            className={`absolute top-3 left-3 rounded-full px-2.5 py-1 text-[11px] font-semibold tracking-wide shadow-xs ${pillTone}`}
          >
            {pillText}
          </span>
        )}

        <button
          type="button"
          onClick={handleWishlist}
          disabled={togglingWish}
          aria-label={wishlisted ? `Remove ${product.name} from wishlist` : `Save ${product.name} to wishlist`}
          className={`absolute top-3 right-3 inline-flex h-9 w-9 items-center justify-center rounded-full border shadow-[0_2px_8px_rgba(18,61,37,0.08)] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/25 ${
            wishlisted
              ? 'border-[#C89B55] bg-[#C89B55] text-white'
              : 'border-white/80 bg-white/95 text-[#252B23] hover:bg-white hover:text-[#123D25]'
          }`}
        >
          <Heart className={`h-[18px] w-[18px] ${wishlisted ? 'fill-current' : ''}`} aria-hidden="true" />
        </button>
      </Link>

      <div className="flex flex-1 flex-col p-3.5 sm:p-4">
        <Link to={`/products/${product.slug}`} className="block">
          <h3 className="line-clamp-1 font-sans text-[15px] font-semibold leading-snug text-[#252B23] capitalize transition-colors group-hover:text-[#123D25]">
            {product.name}
          </h3>
          <p className="mt-0.5 min-h-4 truncate text-xs italic text-[#77736A]">
            {product.scientific_name || product.category_name || 'Botanical specimen'}
          </p>
        </Link>

        {errorMsg && <p className="mt-1.5 text-[11px] text-red-600">{errorMsg}</p>}

        <div className="mt-auto flex items-center justify-between gap-3 pt-4">
          <div className="min-w-0 flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
            <span className="text-[15px] font-bold text-[#252B23]">
              {formatPrice(effectivePrice)}
            </span>
            {hasDiscount && (
              <span className="text-xs text-[#77736A] line-through">
                {formatPrice(product.price)}
              </span>
            )}
            {product.review_count > 0 && (
              <span className="inline-flex items-center gap-1 text-xs text-[#77736A]">
                <Star className="h-3.5 w-3.5 fill-[#C89B55] text-[#C89B55]" aria-hidden="true" />
                <span className="font-medium text-[#252B23]">{product.average_rating}</span>
                <span>({product.review_count})</span>
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={handleAddToCart}
            disabled={outOfStock || adding}
            aria-label={outOfStock ? `${product.name} unavailable` : `Add ${product.name} to cart`}
            title={outOfStock ? 'Out of stock' : 'Add to cart'}
            className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/25 ${
              outOfStock
                ? 'cursor-not-allowed bg-[#EAE3D3] text-[#77736A]'
                : addedFeedback
                  ? 'bg-[#78966A] text-white'
                  : 'bg-[#123D25] text-white hover:bg-[#1B472A]'
            }`}
          >
            {addedFeedback ? (
              <Check className="h-[18px] w-[18px]" aria-hidden="true" />
            ) : (
              <ShoppingCart className="h-[18px] w-[18px]" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>
    </article>
  );
}

export default memo(ProductCard);
