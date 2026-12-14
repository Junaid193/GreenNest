import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Droplets,
  PawPrint,
  ShieldCheck,
  Sparkles,
  Sprout,
  Store,
  Sun,
  Tag,
  Truck,
} from 'lucide-react';
import heroPlantsImg from '../assets/hero-plants.jpg';
import { catalogService } from '../api/catalogService';
import ProductCard from '../components/products/ProductCard';
import CategoryCard from '../components/products/CategoryCard';
import SkeletonLoader from '../components/common/SkeletonLoader';
import HorizontalSlider from '../components/common/HorizontalSlider';
import EmptyState from '../components/common/EmptyState';
import Button from '../components/common/Button';

const FEATURED_TABS = [
  { id: 'best-sellers', label: 'Best Sellers' },
  { id: 'new-arrivals', label: 'New Arrivals' },
  { id: 'offers', label: 'Offers' },
];

export default function HomePage() {
  const [categories, setCategories] = useState([]);
  const [featuredProducts, setFeaturedProducts] = useState([]);
  const [allProducts, setAllProducts] = useState([]);
  const [activeTab, setActiveTab] = useState('best-sellers');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    async function loadHomeData() {
      setLoading(true);
      setError('');
      try {
        const [catData, featData, page1Data] = await Promise.all([
          catalogService.getCategories(),
          catalogService.getProducts({ featured: 'true' }),
          catalogService.getProducts({ page: 1 }),
        ]);

        let combined = page1Data.items || [];
        if (page1Data.next) {
          try {
            const page2Data = await catalogService.getProducts({ page: 2 });
            combined = [...combined, ...(page2Data.items || [])];
          } catch {
            // Keep page 1 items if second page fails
          }
        }

        if (!active) return;
        setCategories(catData.items || []);
        setFeaturedProducts(featData.items || []);
        setAllProducts(combined);
      } catch {
        if (!active) return;
        setError('Unable to load plants right now. Please make sure the backend server is running.');
      } finally {
        if (active) setLoading(false);
      }
    }

    loadHomeData();
    return () => {
      active = false;
    };
  }, []);

  const mergedCatalog = useMemo(() => {
    const byId = new Map();
    [...featuredProducts, ...allProducts].forEach((item) => {
      if (item?.id && !byId.has(item.id)) {
        byId.set(item.id, item);
      }
    });
    return Array.from(byId.values());
  }, [featuredProducts, allProducts]);

  const bestSellers = useMemo(() => {
    const sorted = [...mergedCatalog].sort((a, b) => {
      const reviewDiff = (b.review_count || 0) - (a.review_count || 0);
      if (reviewDiff !== 0) return reviewDiff;
      const ratingDiff = Number(b.average_rating || 0) - Number(a.average_rating || 0);
      if (ratingDiff !== 0) return ratingDiff;
      return Number(Boolean(b.is_featured)) - Number(Boolean(a.is_featured));
    });
    return sorted.slice(0, 5);
  }, [mergedCatalog]);

  const newArrivals = useMemo(() => {
    return [...allProducts]
      .sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0))
      .slice(0, 5);
  }, [allProducts]);

  const offerProducts = useMemo(() => {
    return mergedCatalog
      .filter((p) => Boolean(p.discount_price) && Number(p.discount_price) < Number(p.price))
      .slice(0, 5);
  }, [mergedCatalog]);

  const displayedTabProducts = useMemo(() => {
    if (activeTab === 'new-arrivals') return newArrivals;
    if (activeTab === 'offers') return offerProducts;
    return bestSellers;
  }, [activeTab, bestSellers, newArrivals, offerProducts]);

  return (
    <div className="bg-[#FAF8F3]">
      {/* Hero Section */}
      <section className="relative w-full overflow-hidden border-b border-[#252B23]/8 bg-[#F5F0E5] xl:min-h-[495px]">
        {/* Subtle decorative botanical glow on far left */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-12 -left-16 h-64 w-64 rounded-full bg-[#78966A]/10 blur-3xl"
        />

        <div className="flex min-h-[inherit] items-stretch">
          {/* Left: copy + trust, always beside the image */}
          <div className="relative z-10 flex w-[48%] shrink-0 flex-col justify-center md:w-[45%]">
            {/* Copy: eyebrow, heading, description, actions */}
            <div className="w-full px-4 pt-8 pb-6 md:pr-4 md:pb-0 md:pl-6 lg:pt-10 lg:pb-0 lg:pr-6 lg:pl-8 xl:pl-[max(2rem,calc((100vw-94rem)/2+2rem))]">
              <div className="inline-flex items-center gap-1.5 md:gap-3">
                <span className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#77736A] md:text-[11px] md:tracking-[0.22em]">
                  Bring Nature Home
                </span>
                <span className="hidden h-px w-4 bg-[#77736A]/35 sm:block md:w-12" />
              </div>

              <h1 className="mt-3 font-display text-[clamp(20px,4.8vw,32px)] leading-[1.1] font-semibold tracking-tight text-[#252B23] md:text-[clamp(32px,4.2vw,40px)] lg:text-[44px] xl:text-[52px]">
                Healthy Plants
                <br />
                for a <span className="italic text-[#1B472A]">Happier Home</span>
              </h1>

              <p className="mt-3 max-w-md text-xs leading-relaxed text-[#77736A] md:mt-3 md:text-[13px] lg:mt-4 lg:text-base xl:max-w-lg">
                Discover a wide range of indoor, outdoor and low-maintenance plants for your space.
              </p>

              <div className="mt-5 flex flex-wrap items-center gap-2 md:gap-2.5 lg:mt-7 lg:gap-3">
                <Link
                  to="/products"
                  className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl bg-[#123D25] px-3.5 py-2.5 text-[12px] font-medium text-white shadow-xs transition hover:bg-[#1B472A] md:gap-2 md:px-3.5 md:py-2.5 md:text-[13px] lg:px-6 lg:py-3.5 lg:text-sm"
                >
                  Shop Plants
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/categories"
                  className="inline-flex items-center justify-center whitespace-nowrap rounded-xl border border-[#252B23]/25 bg-white/80 px-3.5 py-2.5 text-[12px] font-medium text-[#252B23] transition hover:border-[#123D25] hover:bg-white hover:text-[#123D25] md:px-3.5 md:py-2.5 md:text-[13px] lg:px-6 lg:py-3.5 lg:text-sm"
                >
                  Explore Categories
                </Link>
              </div>
            </div>

            {/* Trust Indicators grouped under the copy */}
            <div className="w-full px-4 pb-6 md:pr-4 md:pl-6 md:pb-0 lg:pr-6 lg:pl-8 lg:pb-10 xl:pl-[max(2rem,calc((100vw-94rem)/2+2rem))]">
              <div className="grid max-w-lg grid-cols-1 gap-2 border-t border-[#252B23]/8 pt-4 sm:grid-cols-3 sm:gap-3 md:mt-6 md:gap-2.5 md:pt-5 lg:mt-8 lg:gap-5 lg:pt-6">
                <div className="flex items-center gap-2">
                  <Sprout className="h-4 w-4 shrink-0 text-[#123D25] md:h-3.5 md:w-3.5 lg:h-5 lg:w-5" strokeWidth={1.7} />
                  <span className="text-[11px] leading-snug font-medium text-[#252B23]/85 md:text-[10px] lg:text-xs">
                    Healthy &amp;
                    <br />
                    Certified Plants
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <Truck className="h-4 w-4 shrink-0 text-[#123D25] md:h-3.5 md:w-3.5 lg:h-5 lg:w-5" strokeWidth={1.7} />
                  <span className="text-[11px] leading-snug font-medium text-[#252B23]/85 md:text-[10px] lg:text-xs">
                    Safe &amp; Fast
                    <br />
                    Delivery
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-[#123D25] md:h-3.5 md:w-3.5 lg:h-5 lg:w-5" strokeWidth={1.7} />
                  <span className="text-[11px] leading-snug font-medium text-[#252B23]/85 md:text-[10px] lg:text-xs">
                    Secure
                    <br />
                    Payments
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Image: right column at every width, scaled fluidly */}
          <div className="w-[52%] shrink-0 md:w-[55%]">
            <div className="relative h-full min-h-[340px] overflow-hidden rounded-l-[clamp(48px,21vw,260px)] bg-[#EAE3D3] md:min-h-[320px] lg:min-h-[410px]">
              <img
                src={heroPlantsImg}
                alt="Curated indoor plants including Monstera deliciosa, Boston fern, golden pothos, and snake plant in ceramic pots"
                className="h-full w-full object-cover object-[58%_58%]"
                width="1280"
                height="720"
                fetchPriority="high"
                decoding="async"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Shop by Category */}
      <section className="mx-auto max-w-[94rem] px-4 py-10 sm:px-6 lg:px-8 lg:py-12">
        <div className="flex flex-wrap items-baseline justify-between gap-4">
          <h2 className="font-display text-2xl font-semibold tracking-tight text-[#252B23] sm:text-3xl">
            Shop by Category
          </h2>
          <Link
            to="/categories"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-[#252B23] transition hover:text-[#123D25]"
          >
            View All Categories
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {loading ? (
          <div className="mt-6">
            <SkeletonLoader type="category-card" count={3} />
          </div>
        ) : error ? (
          <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
            {error}
          </div>
        ) : categories.length === 0 ? (
          <div className="mt-6 rounded-2xl border border-[#252B23]/10 bg-white p-6 text-sm text-[#77736A]">
            No plant categories available yet.
          </div>
        ) : (
          <HorizontalSlider
            className="mt-6"
            itemClassName="w-[16rem] sm:w-[17rem] lg:w-[18rem]"
            label="categories"
          >
            {categories.map((cat) => (
              <CategoryCard key={cat.id} category={cat} variant="card" />
            ))}
          </HorizontalSlider>
        )}
      </section>

      {/* Featured Plants (Best Sellers / New Arrivals / Offers) */}
      <section className="mx-auto max-w-[94rem] px-4 pb-16 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 className="font-display text-2xl font-semibold tracking-tight text-[#252B23] sm:text-3xl">
            Featured Plants
          </h2>

          <div
            role="tablist"
            aria-label="Filter featured plants"
            className="flex flex-wrap items-center gap-2"
          >
            {FEATURED_TABS.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveTab(tab.id)}
                  className={`rounded-full px-4 py-1.5 text-xs font-medium transition sm:px-5 sm:py-2 sm:text-sm ${
                    active
                      ? 'bg-[#123D25] text-white shadow-xs'
                      : 'border border-[#252B23]/15 bg-white text-[#252B23] hover:border-[#123D25] hover:text-[#123D25]'
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="mt-7">
          {loading ? (
            <SkeletonLoader type="product" count={5} className="xl:grid-cols-5" />
          ) : error ? (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
              {error}
            </div>
          ) : displayedTabProducts.length === 0 ? (
            <EmptyState
              icon={activeTab === 'offers' ? Tag : Sprout}
              title={
                activeTab === 'offers'
                  ? 'No seasonal offers active right now'
                  : 'No plants available in this view'
              }
              description="Explore our full curated nursery catalog or switch to Best Sellers."
              actionLabel="Browse All Plants"
              actionTo="/products"
            />
          ) : (
            <HorizontalSlider
              itemClassName="w-[15rem] sm:w-[16rem] lg:w-[17rem]"
              label="featured plants"
            >
              {displayedTabProducts.map((product) => (
                <ProductCard
                  key={product.id}
                  product={product}
                  badgeLabel={
                    activeTab === 'best-sellers' && product.is_featured
                      ? 'Bestseller'
                      : activeTab === 'new-arrivals'
                        ? 'New'
                        : ''
                  }
                />
              ))}
            </HorizontalSlider>
          )}
        </div>

        {!loading && !error && displayedTabProducts.length > 0 && (
          <div className="mt-9 flex justify-center">
            <Button to="/products" variant="secondary" size="md">
              Explore All Plants
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        )}
      </section>

      {/* New Arrivals & Special Offers Highlight (when catalog has items) */}
      {!loading && !error && (newArrivals.length > 0 || offerProducts.length > 0) && (
        <section className="border-t border-[#252B23]/8 bg-[#F5F0E5] py-14">
          <div className="mx-auto max-w-[94rem] px-4 sm:px-6 lg:px-8">
            <div className="grid gap-6 lg:grid-cols-12">
              {/* Botanical Care Promise */}
              <div className="flex flex-col justify-between rounded-3xl border border-[#252B23]/8 bg-white p-7 shadow-[0_2px_14px_rgba(18,61,37,0.04)] lg:col-span-5 lg:p-9">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F3EFE6] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#123D25]">
                    <Sparkles className="h-3.5 w-3.5 text-[#C89B55]" />
                    Mindful Plant Care
                  </span>
                  <h2 className="mt-4 font-display text-2xl font-semibold leading-snug text-[#252B23] sm:text-3xl">
                    Every plant arrives with tailored growing guidance
                  </h2>
                  <p className="mt-3 text-sm leading-relaxed text-[#77736A]">
                    From low-light bedroom corners to sunny balconies, filter plants by light, suitability, and pet safety before ordering.
                  </p>
                </div>

                <div className="mt-7 grid grid-cols-3 gap-3">
                  <Link
                    to="/products?sunlight=LOW"
                    className="rounded-2xl bg-[#F5F0E5] p-3.5 text-center transition hover:bg-[#EAE3D3]"
                  >
                    <Sun className="mx-auto h-5 w-5 text-[#C89B55]" />
                    <p className="mt-2 text-xs font-semibold text-[#252B23]">Light Matched</p>
                  </Link>
                  <Link
                    to="/products?pet_safe=true"
                    className="rounded-2xl bg-[#F5F0E5] p-3.5 text-center transition hover:bg-[#EAE3D3]"
                  >
                    <PawPrint className="mx-auto h-5 w-5 text-[#123D25]" />
                    <p className="mt-2 text-xs font-semibold text-[#252B23]">Pet Friendly</p>
                  </Link>
                  <Link
                    to="/products"
                    className="rounded-2xl bg-[#F5F0E5] p-3.5 text-center transition hover:bg-[#EAE3D3]"
                  >
                    <Droplets className="mx-auto h-5 w-5 text-[#78966A]" />
                    <p className="mt-2 text-xs font-semibold text-[#252B23]">Care Guides</p>
                  </Link>
                </div>
              </div>

              {/* Fresh New Arrivals Preview */}
              <div className="rounded-3xl border border-[#252B23]/8 bg-white p-7 shadow-[0_2px_14px_rgba(18,61,37,0.04)] lg:col-span-7 lg:p-9">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
                      Fresh from Nurseries
                    </p>
                    <h3 className="mt-1 font-display text-2xl font-semibold text-[#252B23]">
                      {offerProducts.length > 0 ? 'Special Nursery Offers' : 'New Arrivals'}
                    </h3>
                  </div>
                  <Link
                    to="/products"
                    className="inline-flex items-center gap-1 text-sm font-medium text-[#123D25] hover:underline"
                  >
                    View all
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>

                <div className="mt-6 grid gap-4 sm:grid-cols-2">
                  {(offerProducts.length > 0 ? offerProducts : newArrivals)
                    .slice(0, 2)
                    .map((product) => (
                      <ProductCard
                        key={`promo-${product.id}`}
                        product={product}
                        badgeLabel={offerProducts.length > 0 ? '' : 'New Arrival'}
                      />
                    ))}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Partner Nursery CTA */}
      <section className="border-t border-[#252B23]/8 bg-[#FAF8F3] py-12">
        <div className="mx-auto max-w-[94rem] px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col items-start justify-between gap-6 rounded-3xl bg-[#123D25] px-7 py-9 text-white sm:flex-row sm:items-center sm:px-10">
            <div className="max-w-xl">
              <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-[#C89B55]">
                <Store className="h-4 w-4" />
                Nursery Partners
              </div>
              <h2 className="mt-2 font-display text-2xl font-semibold text-white sm:text-3xl">
                Grow with GreenNest
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[#F5F0E5]/80">
                Own a local nursery or botanical studio? Apply to list your plants, manage inventory, and reach plant lovers across India.
              </p>
            </div>
            <Link
              to="/seller/register"
              className="inline-flex shrink-0 items-center gap-2 rounded-full bg-[#C89B55] px-6 py-3 text-sm font-semibold text-white transition hover:bg-[#B08440]"
            >
              Become a Seller
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
