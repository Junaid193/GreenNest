import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import { catalogService } from '../api/catalogService';
import ProductCard from '../components/products/ProductCard';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';

export default function SearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = searchParams.get('q') || '';
  const [input, setInput] = useState(query);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setInput(query);
    if (!query.trim()) {
      setResults([]);
      return;
    }

    let active = true;
    setLoading(true);
    catalogService
      .getProducts({ search: query.trim() })
      .then((res) => {
        if (active) setResults(res.items);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [query]);

  const handleSubmit = (e) => {
    e.preventDefault();
    setSearchParams(input.trim() ? { q: input.trim() } : {});
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="border-b border-forest/10 pb-6">
        <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Search</p>
        <h1 className="mt-1 font-display text-3xl font-semibold text-ink">
          {query ? `Results for "${query}"` : 'Search Plants'}
        </h1>

        <form onSubmit={handleSubmit} className="mt-5 flex max-w-lg gap-2">
          <input
            type="search"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Search by plant name, scientific name, or care..."
            className="flex-1 rounded-full border border-forest/15 bg-white px-5 py-2.5 text-sm focus:border-forest focus:outline-none"
          />
          <button
            type="submit"
            className="rounded-full bg-forest px-6 py-2.5 text-sm font-medium text-cream hover:bg-forest-dark"
          >
            Search
          </button>
        </form>
      </div>

      <div className="mt-8">
        {loading ? (
          <LoadingSpinner label="Searching nursery..." />
        ) : !query.trim() ? (
          <EmptyState
            icon={Search}
            title="Start typing to search"
            description="Search for indoor plants, low-light favorites, or botanical names."
          />
        ) : results.length === 0 ? (
          <EmptyState
            icon={Search}
            title={`No results for "${query}"`}
            description="Try another keyword or browse our full catalog."
            actionLabel="Browse All Plants"
            actionTo="/products"
          />
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {results.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
