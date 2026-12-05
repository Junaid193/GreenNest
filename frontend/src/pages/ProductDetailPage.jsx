import { useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Check,
  Droplets,
  Heart,
  Home,
  Minus,
  PawPrint,
  Plus,
  Ruler,
  ShoppingBag,
  Sprout,
  Star,
  Sun,
} from 'lucide-react';
import { catalogService } from '../api/catalogService';
import { reviewsService } from '../api/reviewsService';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';
import { useWishlist } from '../context/WishlistContext';
import {
  formatPrice,
  getSuitabilityLabel,
  getSunlightLabel,
  parseApiError,
} from '../utils/formatters';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';
import PlantImage from '../components/common/PlantImage';

export default function ProductDetailPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated } = useAuth();
  const { addToCart } = useCart();
  const { isWishlisted, toggleWishlist } = useWishlist();

  const [product, setProduct] = useState(null);
  const [selectedImage, setSelectedImage] = useState('');
  const [quantity, setQuantity] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [adding, setAdding] = useState(false);
  const [added, setAdded] = useState(false);

  const [reviewsData, setReviewsData] = useState({
    average_rating: 0,
    review_count: 0,
    can_review: false,
    results: [],
  });
  const [reviewForm, setReviewForm] = useState({ rating: 5, title: '', comment: '' });
  const [submittingReview, setSubmittingReview] = useState(false);
  const [reviewFeedback, setReviewFeedback] = useState('');

  useEffect(() => {
    let active = true;
    async function loadProduct() {
      setLoading(true);
      setError('');
      try {
        const data = await catalogService.getProductBySlug(slug);
        if (!active) return;
        setProduct(data);
        const initialImg =
          data.image_url ||
          data.images?.find((img) => img.is_primary)?.image_url ||
          data.images?.[0]?.image_url ||
          '';
        setSelectedImage(initialImg);
        setQuantity(1);
        reviewsService
          .getProductReviews(data.id)
          .then((rev) => {
            if (active) setReviewsData(rev);
          })
          .catch(() => {});
      } catch {
        if (!active) return;
        setError('This plant could not be found.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadProduct();
    return () => {
      active = false;
    };
  }, [slug]);

  const gallery = useMemo(() => {
    if (!product) return [];
    const urls = [];
    if (product.image_url) urls.push(product.image_url);
    if (Array.isArray(product.images)) {
      product.images.forEach((img) => {
        if (img.image_url && !urls.includes(img.image_url)) {
          urls.push(img.image_url);
        }
      });
    }
    return urls;
  }, [product]);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading plant details..." />
      </div>
    );
  }

  if (error || !product) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <EmptyState
          icon={Sprout}
          title="Plant not found"
          description={error}
          actionLabel="Explore All Plants"
          actionTo="/products"
        />
      </div>
    );
  }

  const outOfStock = product.stock_quantity <= 0;
  const effectivePrice = product.discount_price || product.price;
  const hasDiscount =
    Boolean(product.discount_price) && Number(product.discount_price) < Number(product.price);
  const wishlisted = isWishlisted(product.id);

  const handleAddToCart = async () => {
    setActionError('');
    if (!isAuthenticated) {
      navigate('/login', { state: { from: location } });
      return;
    }

    setAdding(true);
    try {
      await addToCart(product.id, quantity);
      setAdded(true);
      setTimeout(() => setAdded(false), 2000);
    } catch (err) {
      setActionError(parseApiError(err, 'Unable to add item to cart.'));
    } finally {
      setAdding(false);
    }
  };

  const handleWishlist = async () => {
    if (!isAuthenticated) {
      navigate('/login', { state: { from: location } });
      return;
    }
    await toggleWishlist(product.id);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <Link
        to="/products"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-forest hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Plants
      </Link>

      <div className="mt-6 grid gap-10 lg:grid-cols-12">
        {/* Gallery */}
        <div className="lg:col-span-6">
          <div className="aspect-square overflow-hidden rounded-3xl border border-forest/10 bg-white shadow-sm">
            <PlantImage src={selectedImage} alt={product.name} className="h-full w-full" />
          </div>
          {gallery.length > 1 && (
            <div className="mt-4 flex gap-3 overflow-x-auto pb-1">
              {gallery.map((url) => (
                <button
                  key={url}
                  type="button"
                  onClick={() => setSelectedImage(url)}
                  className={`h-20 w-20 shrink-0 overflow-hidden rounded-xl border-2 transition ${
                    selectedImage === url ? 'border-forest' : 'border-transparent opacity-75 hover:opacity-100'
                  }`}
                >
                  <PlantImage src={url} alt={product.name} className="h-full w-full" />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Details */}
        <div className="lg:col-span-6">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-sage/25 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-forest">
              {product.category_name}
            </span>
            {product.is_featured && (
              <span className="rounded-full bg-terracotta/15 px-3 py-1 text-xs font-semibold text-terracotta-dark">
                Featured Pick
              </span>
            )}
            <span
              className={`rounded-full px-3 py-1 text-xs font-medium ${
                outOfStock ? 'bg-red-100 text-red-700' : 'bg-emerald-50 text-emerald-800'
              }`}
            >
              {outOfStock ? 'Out of stock' : `${product.stock_quantity} in stock`}
            </span>
          </div>

          <h1 className="mt-4 font-display text-3xl font-semibold text-ink capitalize sm:text-4xl">
            {product.name}
          </h1>
          {product.scientific_name && (
            <p className="mt-1 text-sm italic text-muted">{product.scientific_name}</p>
          )}
          {product.seller_store_name && (
            <p className="mt-1.5 text-xs font-medium text-forest">
              Sold by{' '}
              {product.seller_store_slug ? (
                <Link
                  to={`/stores/${product.seller_store_slug}`}
                  className="font-semibold underline decoration-sage underline-offset-2 hover:text-forest-dark"
                >
                  {product.seller_store_name}
                </Link>
              ) : (
                <span className="font-semibold">{product.seller_store_name}</span>
              )}
            </p>
          )}

          <div className="mt-5 flex items-baseline gap-3">
            <span className="text-3xl font-bold text-forest">{formatPrice(effectivePrice)}</span>
            {hasDiscount && (
              <span className="text-lg text-muted line-through">{formatPrice(product.price)}</span>
            )}
          </div>

          {product.short_description && (
            <p className="mt-4 text-sm font-medium text-ink">{product.short_description}</p>
          )}
          <p className="mt-3 text-sm leading-relaxed text-ink/85 sm:text-base">
            {product.description}
          </p>

          {/* Quantity & Actions */}
          <div className="mt-7 flex flex-wrap items-center gap-4">
            <div className="inline-flex items-center rounded-full border border-forest/20 bg-white px-2 py-1">
              <button
                type="button"
                aria-label="Decrease quantity"
                disabled={outOfStock || quantity <= 1}
                onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                className="flex h-8 w-8 items-center justify-center rounded-full text-ink hover:bg-cream-dark disabled:opacity-40"
              >
                <Minus className="h-4 w-4" />
              </button>
              <span className="w-10 text-center text-sm font-semibold">{quantity}</span>
              <button
                type="button"
                aria-label="Increase quantity"
                disabled={outOfStock || quantity >= product.stock_quantity}
                onClick={() => setQuantity((q) => Math.min(product.stock_quantity, q + 1))}
                className="flex h-8 w-8 items-center justify-center rounded-full text-ink hover:bg-cream-dark disabled:opacity-40"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>

            <button
              type="button"
              onClick={handleAddToCart}
              disabled={outOfStock || adding}
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-forest px-7 py-3.5 text-sm font-semibold text-cream shadow-sm transition hover:bg-forest-dark disabled:cursor-not-allowed disabled:bg-muted/40"
            >
              {added ? (
                <>
                  <Check className="h-4 w-4" />
                  Added to Cart
                </>
              ) : (
                <>
                  <ShoppingBag className="h-4 w-4" />
                  {outOfStock ? 'Out of Stock' : adding ? 'Adding...' : 'Add to Cart'}
                </>
              )}
            </button>

            <button
              type="button"
              onClick={handleWishlist}
              aria-label={wishlisted ? 'Remove from wishlist' : 'Save to wishlist'}
              className={`flex h-12 w-12 items-center justify-center rounded-full border transition ${
                wishlisted
                  ? 'border-terracotta bg-terracotta text-white'
                  : 'border-forest/20 bg-white text-forest hover:border-forest'
              }`}
            >
              <Heart className={`h-5 w-5 ${wishlisted ? 'fill-current' : ''}`} />
            </button>
          </div>

          {actionError && (
            <p className="mt-3 rounded-xl bg-red-50 px-4 py-2.5 text-sm text-red-700">{actionError}</p>
          )}

          {/* Plant Care Specifications */}
          <div className="mt-9 rounded-2xl border border-forest/10 bg-white p-5">
            <h2 className="font-display text-lg font-semibold text-ink">Plant Care &amp; Specs</h2>
            <dl className="mt-4 grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
              {product.sunlight && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="flex items-center gap-1.5 text-xs text-muted">
                    <Sun className="h-3.5 w-3.5 text-terracotta" />
                    Sunlight
                  </dt>
                  <dd className="mt-1 font-medium text-ink">{getSunlightLabel(product.sunlight)}</dd>
                </div>
              )}
              {product.watering_frequency && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="flex items-center gap-1.5 text-xs text-muted">
                    <Droplets className="h-3.5 w-3.5 text-forest" />
                    Watering
                  </dt>
                  <dd className="mt-1 font-medium text-ink">{product.watering_frequency}</dd>
                </div>
              )}
              {product.suitability && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="flex items-center gap-1.5 text-xs text-muted">
                    <Home className="h-3.5 w-3.5 text-forest" />
                    Placement
                  </dt>
                  <dd className="mt-1 font-medium text-ink">{getSuitabilityLabel(product.suitability)}</dd>
                </div>
              )}
              {product.height && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="flex items-center gap-1.5 text-xs text-muted">
                    <Ruler className="h-3.5 w-3.5 text-forest" />
                    Height
                  </dt>
                  <dd className="mt-1 font-medium text-ink">{product.height}</dd>
                </div>
              )}
              {product.pot_size && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="flex items-center gap-1.5 text-xs text-muted">
                    <Sprout className="h-3.5 w-3.5 text-forest" />
                    Pot Size
                  </dt>
                  <dd className="mt-1 font-medium text-ink">{product.pot_size}</dd>
                </div>
              )}
              {product.pet_safe !== null && product.pet_safe !== undefined && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="flex items-center gap-1.5 text-xs text-muted">
                    <PawPrint className="h-3.5 w-3.5 text-terracotta" />
                    Pet Safety
                  </dt>
                  <dd className="mt-1 font-medium text-ink">
                    {product.pet_safe ? 'Pet Friendly' : 'Keep away from pets'}
                  </dd>
                </div>
              )}
              {product.soil_type && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="text-xs text-muted">Soil Type</dt>
                  <dd className="mt-1 font-medium text-ink">{product.soil_type}</dd>
                </div>
              )}
              {product.humidity_requirements && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="text-xs text-muted">Humidity</dt>
                  <dd className="mt-1 font-medium text-ink">{product.humidity_requirements}</dd>
                </div>
              )}
              {product.temperature_range && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="text-xs text-muted">Temperature</dt>
                  <dd className="mt-1 font-medium text-ink">{product.temperature_range}</dd>
                </div>
              )}
              {product.difficulty_level && (
                <div className="rounded-xl bg-cream p-3">
                  <dt className="text-xs text-muted">Care Level</dt>
                  <dd className="mt-1 font-medium text-ink">{product.difficulty_level}</dd>
                </div>
              )}
            </dl>

            {(product.watering_instructions ||
              product.fertilizer_requirements ||
              product.maintenance_instructions ||
              product.propagation_instructions) && (
              <div className="mt-4 space-y-2 border-t border-forest/10 pt-4 text-xs leading-relaxed text-muted">
                {product.watering_instructions && (
                  <p><strong className="text-ink">Watering Guide:</strong> {product.watering_instructions}</p>
                )}
                {product.fertilizer_requirements && (
                  <p><strong className="text-ink">Fertilizer:</strong> {product.fertilizer_requirements}</p>
                )}
                {product.maintenance_instructions && (
                  <p><strong className="text-ink">Maintenance:</strong> {product.maintenance_instructions}</p>
                )}
                {product.propagation_instructions && (
                  <p><strong className="text-ink">Propagation:</strong> {product.propagation_instructions}</p>
                )}
              </div>
            )}

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-forest/10 pt-3 text-xs text-muted">
              <span>SKU: {product.sku}</span>
              <span>
                Dispatches in {product.estimated_dispatch_days ?? 2} day(s) •{' '}
                {product.return_eligible ? 'Return eligible' : 'Non-returnable'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Verified Customer Reviews */}
      <section className="mt-12 rounded-3xl border border-forest/10 bg-white p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-forest/10 pb-5">
          <div>
            <h2 className="font-display text-2xl font-semibold text-ink">Customer Reviews</h2>
            <div className="mt-1 flex items-center gap-2 text-sm text-muted">
              <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
              <span className="font-semibold text-ink">
                {reviewsData.average_rating || 'No ratings yet'}
              </span>
              <span>({reviewsData.review_count} verified review(s))</span>
            </div>
          </div>
        </div>

        {reviewsData.can_review && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setSubmittingReview(true);
              setReviewFeedback('');
              try {
                await reviewsService.submitProductReview(product.id, reviewForm);
                const fresh = await reviewsService.getProductReviews(product.id);
                setReviewsData(fresh);
                setReviewForm({ rating: 5, title: '', comment: '' });
                setReviewFeedback('Thank you! Your verified review has been saved.');
              } catch (err) {
                setReviewFeedback(parseApiError(err, 'Could not submit review.'));
              } finally {
                setSubmittingReview(false);
              }
            }}
            className="mt-6 space-y-4 rounded-2xl border border-forest/10 bg-cream/40 p-5"
          >
            <h3 className="text-sm font-semibold text-ink">Write a Verified Purchase Review</h3>
            {reviewFeedback && <p className="text-xs font-medium text-forest">{reviewFeedback}</p>}
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Rating</label>
                <select
                  value={reviewForm.rating}
                  onChange={(e) => setReviewForm({ ...reviewForm, rating: Number(e.target.value) })}
                  className="mt-1 w-full rounded-xl border border-forest/15 bg-white px-3 py-2 text-sm"
                >
                  {[5, 4, 3, 2, 1].map((n) => (
                    <option key={n} value={n}>{n} Star{n > 1 ? 's' : ''}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Title</label>
                <input
                  type="text"
                  value={reviewForm.title}
                  onChange={(e) => setReviewForm({ ...reviewForm, title: e.target.value })}
                  placeholder="Headline for your review"
                  className="mt-1 w-full rounded-xl border border-forest/15 bg-white px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Review *</label>
              <textarea
                rows={2}
                required
                value={reviewForm.comment}
                onChange={(e) => setReviewForm({ ...reviewForm, comment: e.target.value })}
                placeholder="Share how the plant arrived and how it is growing..."
                className="mt-1 w-full rounded-xl border border-forest/15 bg-white px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={submittingReview}
              className="rounded-full bg-forest px-5 py-2 text-xs font-semibold text-cream hover:bg-forest-dark disabled:opacity-60"
            >
              {submittingReview ? 'Submitting...' : 'Submit Review'}
            </button>
          </form>
        )}

        <div className="mt-6 space-y-4">
          {reviewsData.results.length === 0 ? (
            <p className="text-sm text-muted">No reviews yet. Verified purchasers can review this plant after ordering.</p>
          ) : (
            reviewsData.results.map((rev) => (
              <div key={rev.id} className="rounded-2xl border border-forest/10 bg-cream/25 p-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-ink">{rev.username}</span>
                    {rev.is_verified_purchase && (
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-900">
                        Verified Purchase
                      </span>
                    )}
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-ink">
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                    {rev.rating}/5
                  </span>
                </div>
                {rev.title && <p className="mt-1.5 text-sm font-semibold text-ink">{rev.title}</p>}
                <p className="mt-1 text-sm text-ink/85">{rev.comment}</p>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
