import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Droplets, ShieldCheck, Sparkles, Sun, Truck } from 'lucide-react';
import { catalogService } from '../api/catalogService';
import ProductCard from '../components/products/ProductCard';
import LoadingSpinner from '../components/common/LoadingSpinner';
import PlantImage from '../components/common/PlantImage';

export default function HomePage() {
  const [categories, setCategories] = useState([]);
  const [featuredProducts, setFeaturedProducts] = useState([]);
  const [latestProducts, setLatestProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    async function loadHomeData() {
      setLoading(true);
      setError('');
      try {
        const [catData, featData, allData] = await Promise.all([
          catalogService.getCategories(),
          catalogService.getProducts({ featured: 'true' }),
          catalogService.getProducts(),
        ]);
        if (!active) return;
        setCategories(catData.items);
        setFeaturedProducts(featData.items);
        setLatestProducts(allData.items.slice(0, 8));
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

  const showcaseProducts = featuredProducts.length > 0 ? featuredProducts : latestProducts;

  return (
    <div>
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-forest/10 bg-gradient-to-br from-cream via-[#F2F4EC] to-[#E4ECE1]">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-16 sm:px-6 md:py-24 lg:grid-cols-12 lg:px-8">
          <div className="lg:col-span-7">
            <span className="inline-flex items-center gap-2 rounded-full border border-forest/15 bg-white/80 px-3.5 py-1.5 text-xs font-semibold uppercase tracking-widest text-forest">
              <Sparkles className="h-3.5 w-3.5 text-terracotta" />
              Fresh from our nursery
            </span>
            <h1 className="mt-5 font-display text-4xl leading-tight font-semibold tracking-tight text-ink sm:text-5xl lg:text-6xl">
              Bring calm, living greenery into every room.
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-muted sm:text-lg">
              Hand-nurtured indoor and outdoor plants paired with clear light, watering, and pet-safety guidance—delivered safely to your doorstep.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                to="/products"
                className="inline-flex items-center gap-2 rounded-full bg-forest px-7 py-3.5 text-sm font-semibold text-cream shadow-sm transition hover:bg-forest-dark"
              >
                Shop All Plants
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/categories"
                className="inline-flex items-center gap-2 rounded-full border border-forest/25 bg-white/80 px-7 py-3.5 text-sm font-semibold text-forest transition hover:border-forest hover:bg-white"
              >
                Browse Categories
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="relative mx-auto max-w-md rounded-3xl border border-forest/10 bg-white/90 p-6 shadow-lg">
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-2xl bg-cream p-4">
                  <Sun className="h-6 w-6 text-terracotta" />
                  <p className="mt-3 font-display text-base font-semibold text-ink">Light Matched</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">
                    Low-light corners to sunny balconies.
                  </p>
                </div>
                <div className="rounded-2xl bg-cream p-4">
                  <Droplets className="h-6 w-6 text-forest" />
                  <p className="mt-3 font-display text-base font-semibold text-ink">Care Notes</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">
                    Clear watering schedules on every plant.
                  </p>
                </div>
                <div className="rounded-2xl bg-cream p-4">
                  <ShieldCheck className="h-6 w-6 text-forest" />
                  <p className="mt-3 font-display text-base font-semibold text-ink">Pet-Safe Filter</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">
                    Verified non-toxic options for pets.
                  </p>
                </div>
                <div className="rounded-2xl bg-cream p-4">
                  <Truck className="h-6 w-6 text-terracotta" />
                  <p className="mt-3 font-display text-base font-semibold text-ink">Safe Delivery</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted">
                    Cushioned nursery pots right to your door.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Categories Strip */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Collections</p>
            <h2 className="mt-1 font-display text-2xl font-semibold text-ink sm:text-3xl">
              Shop by Category
            </h2>
          </div>
          <Link to="/categories" className="text-sm font-semibold text-forest hover:underline">
            View all →
          </Link>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading botanical collections..." />
        ) : error ? (
          <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
            {error}
          </div>
        ) : (
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {categories.map((cat) => (
              <Link
                key={cat.id}
                to={`/categories/${cat.slug}`}
                className="group flex items-center gap-4 rounded-2xl border border-forest/10 bg-white p-4 transition hover:border-forest/30 hover:shadow-sm"
              >
                <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-cream-dark">
                  <PlantImage src={cat.image} alt={cat.name} className="h-full w-full" />
                </div>
                <div className="min-w-0 flex-1">
                  <h3 className="font-display text-lg font-semibold text-ink capitalize group-hover:text-forest">
                    {cat.name}
                  </h3>
                  {cat.description && (
                    <p className="mt-0.5 line-clamp-2 text-xs text-muted">{cat.description}</p>
                  )}
                  <p className="mt-1.5 text-xs font-medium text-forest">
                    {cat.product_count} {cat.product_count === 1 ? 'plant' : 'plants'}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Featured / Latest Plants */}
      <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">
              {featuredProducts.length > 0 ? 'Curated Selection' : 'Fresh Arrivals'}
            </p>
            <h2 className="mt-1 font-display text-2xl font-semibold text-ink sm:text-3xl">
              {featuredProducts.length > 0 ? 'Featured Plants' : 'Explore Our Plants'}
            </h2>
          </div>
          <Link to="/products" className="text-sm font-semibold text-forest hover:underline">
            Explore all →
          </Link>
        </div>

        {!loading && !error && (
          <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {showcaseProducts.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
