import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Sprout } from 'lucide-react';
import { catalogService } from '../api/catalogService';
import ProductCard from '../components/products/ProductCard';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';

export default function CategoryDetailPage() {
  const { slug } = useParams();
  const [category, setCategory] = useState(null);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const [catData, prodData] = await Promise.all([
          catalogService.getCategoryBySlug(slug),
          catalogService.getProducts({ category: slug }),
        ]);
        if (!active) return;
        setCategory(catData);
        setProducts(prodData.items);
      } catch {
        if (!active) return;
        setError('Category not found or could not be loaded.');
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [slug]);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading category..." />
      </div>
    );
  }

  if (error || !category) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <EmptyState
          icon={Sprout}
          title="Category unavailable"
          description={error}
          actionLabel="All Categories"
          actionTo="/categories"
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <Link
        to="/categories"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-forest hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Categories
      </Link>

      <div className="mt-4 border-b border-forest/10 pb-8">
        <h1 className="font-display text-3xl font-semibold text-ink capitalize sm:text-4xl">
          {category.name}
        </h1>
        {category.description && (
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">{category.description}</p>
        )}
      </div>

      {products.length === 0 ? (
        <div className="mt-10">
          <EmptyState
            icon={Sprout}
            title="No plants in this category yet"
            description="Check back soon or browse our full nursery catalog."
            actionLabel="Browse All Plants"
            actionTo="/products"
          />
        </div>
      ) : (
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </div>
  );
}
