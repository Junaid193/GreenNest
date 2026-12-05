import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Search, SlidersHorizontal, Sprout } from 'lucide-react';
import { catalogService } from '../api/catalogService';
import ProductCard from '../components/products/ProductCard';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';

export default function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState([]);
  const [products, setProducts] = useState([]);
  const [count, setCount] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrev, setHasPrev] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const selectedCategory = searchParams.get('category') || '';
  const searchQuery = searchParams.get('search') || '';
  const featuredOnly = searchParams.get('featured') === 'true';
  const currentPage = Number(searchParams.get('page') || 1);

  const [searchInput, setSearchInput] = useState(searchQuery);

  useEffect(() => {
    setSearchInput(searchQuery);
  }, [searchQuery]);

  useEffect(() => {
    catalogService
      .getCategories()
      .then((res) => setCategories(res.items))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    async function loadProducts() {
      setLoading(true);
      setError('');
      try {
        const params = { page: currentPage };
        if (selectedCategory) params.category = selectedCategory;
        if (searchQuery) params.search = searchQuery;
        if (featuredOnly) params.featured = 'true';

        const res = await catalogService.getProducts(params);
        if (!active) return;
        setProducts(res.items);
        setCount(res.count);
        setHasNext(Boolean(res.next));
        setHasPrev(Boolean(res.previous));
      } catch {
        if (!active) return;
        setError('Could not load plants. Please try again.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadProducts();
    return () => {
      active = false;
    };
  }, [selectedCategory, searchQuery, featuredOnly, currentPage]);

  const updateFilter = (updates) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(updates).forEach(([key, value]) => {
      if (value) {
        next.set(key, value);
      } else {
        next.delete(key);
      }
    });
    if (!('page' in updates)) {
      next.delete('page');
    }
    setSearchParams(next);
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    updateFilter({ search: searchInput.trim() });
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-col gap-4 border-b border-forest/10 pb-8 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Nursery Catalog</p>
          <h1 className="mt-1 font-display text-3xl font-semibold text-ink sm:text-4xl">
            All Plants
          </h1>
          <p className="mt-2 text-sm text-muted">
            {count} {count === 1 ? 'plant' : 'plants'} available
          </p>
        </div>

        <form onSubmit={handleSearchSubmit} className="flex w-full max-w-sm gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by name or botanical..."
              className="w-full rounded-full border border-forest/15 bg-white py-2.5 pr-4 pl-10 text-sm focus:border-forest focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="rounded-full bg-forest px-5 py-2.5 text-sm font-medium text-cream transition hover:bg-forest-dark"
          >
            Search
          </button>
        </form>
      </div>

      {/* Filters */}
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <span className="mr-1 inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted">
          <SlidersHorizontal className="h-3.5 w-3.5" />
          Filter:
        </span>
        <button
          type="button"
          onClick={() => updateFilter({ category: '' })}
          className={`rounded-full px-4 py-1.5 text-xs font-medium transition ${
            !selectedCategory
              ? 'bg-forest text-cream'
              : 'border border-forest/15 bg-white text-ink hover:border-forest/40'
          }`}
        >
          All Categories
        </button>
        {categories.map((cat) => (
          <button
            key={cat.id}
            type="button"
            onClick={() => updateFilter({ category: cat.slug })}
            className={`rounded-full px-4 py-1.5 text-xs font-medium capitalize transition ${
              selectedCategory === cat.slug
                ? 'bg-forest text-cream'
                : 'border border-forest/15 bg-white text-ink hover:border-forest/40'
            }`}
          >
            {cat.name}
          </button>
        ))}

        <button
          type="button"
          onClick={() => updateFilter({ featured: featuredOnly ? '' : 'true' })}
          className={`ml-auto rounded-full px-4 py-1.5 text-xs font-medium transition ${
            featuredOnly
              ? 'bg-terracotta text-white'
              : 'border border-terracotta/30 bg-white text-terracotta-dark hover:bg-terracotta/10'
          }`}
        >
          {featuredOnly ? '★ Featured Only' : 'Featured Picks'}
        </button>
      </div>

      {/* Results */}
      <div className="mt-8">
        {loading ? (
          <LoadingSpinner label="Finding plants for you..." />
        ) : error ? (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
            {error}
          </div>
        ) : products.length === 0 ? (
          <EmptyState
            icon={Sprout}
            title="No plants match these filters"
            description="Try clearing your search term or selecting another category."
            actionLabel="Reset Filters"
            actionTo="/products"
          />
        ) : (
          <>
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {products.map((product) => (
                <ProductCard key={product.id} product={product} />
              ))}
            </div>

            {(hasPrev || hasNext) && (
              <div className="mt-10 flex items-center justify-center gap-3">
                <button
                  type="button"
                  disabled={!hasPrev}
                  onClick={() => updateFilter({ page: String(currentPage - 1) })}
                  className="rounded-full border border-forest/20 bg-white px-5 py-2 text-sm font-medium text-forest disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Previous
                </button>
                <span className="text-sm text-muted">Page {currentPage}</span>
                <button
                  type="button"
                  disabled={!hasNext}
                  onClick={() => updateFilter({ page: String(currentPage + 1) })}
                  className="rounded-full border border-forest/20 bg-white px-5 py-2 text-sm font-medium text-forest disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
