import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, MapPin, Sprout, Store } from 'lucide-react';
import { sellerService } from '../api/sellerService';
import ProductCard from '../components/products/ProductCard';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';

export default function SellerStorePage() {
  const { slug } = useParams();
  const [store, setStore] = useState(null);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    sellerService
      .getPublicStore(slug)
      .then((res) => {
        if (!active) return;
        setStore(res.store);
        setProducts(res.products || []);
      })
      .catch(() => {
        if (!active) return;
        setError('This nursery store could not be found.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [slug]);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Visiting nursery store..." />
      </div>
    );
  }

  if (error || !store) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <EmptyState
          icon={Store}
          title="Store unavailable"
          description={error}
          actionLabel="Explore All Plants"
          actionTo="/products"
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <Link
        to="/products"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-forest hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Marketplace
      </Link>

      <div className="mt-5 flex flex-col gap-5 rounded-3xl border border-forest/10 bg-white p-6 shadow-xs sm:flex-row sm:items-center sm:p-8">
        <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border border-forest/10 bg-cream-dark">
          {store.logo_url ? (
            <img src={store.logo_url} alt={store.business_name} className="h-full w-full object-cover" />
          ) : (
            <Store className="h-8 w-8 text-forest" />
          )}
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">
            Verified GreenNest Nursery
          </p>
          <h1 className="mt-1 font-display text-3xl font-semibold text-ink">
            {store.business_name}
          </h1>
          {(store.city || store.state) && (
            <p className="mt-1 inline-flex items-center gap-1 text-xs text-muted">
              <MapPin className="h-3.5 w-3.5 text-terracotta" />
              {[store.city, store.state].filter(Boolean).join(', ')}
            </p>
          )}
          {store.business_description && (
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">
              {store.business_description}
            </p>
          )}
        </div>
      </div>

      <div className="mt-8">
        <h2 className="font-display text-2xl font-semibold text-ink">
          Plants from {store.business_name} ({products.length})
        </h2>

        {products.length === 0 ? (
          <div className="mt-6">
            <EmptyState
              icon={Sprout}
              title="No active plants in this store yet"
              description="Check back soon or explore other nurseries on GreenNest."
              actionLabel="Browse All Plants"
              actionTo="/products"
            />
          </div>
        ) : (
          <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {products.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
