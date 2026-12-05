import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { catalogService } from '../api/catalogService';
import LoadingSpinner from '../components/common/LoadingSpinner';
import PlantImage from '../components/common/PlantImage';

export default function CategoriesPage() {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    catalogService
      .getCategories()
      .then((res) => setCategories(res.items))
      .catch(() => setError('Failed to load categories.'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="border-b border-forest/10 pb-6">
        <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Collections</p>
        <h1 className="mt-1 font-display text-3xl font-semibold text-ink sm:text-4xl">
          Plant Categories
        </h1>
        <p className="mt-2 text-sm text-muted">
          Explore curated groups of greenery tailored for different spaces and light conditions.
        </p>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading categories..." />
      ) : error ? (
        <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
          {error}
        </div>
      ) : (
        <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {categories.map((cat) => (
            <Link
              key={cat.id}
              to={`/categories/${cat.slug}`}
              className="group overflow-hidden rounded-2xl border border-forest/10 bg-white transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <div className="aspect-[16/10] overflow-hidden bg-cream-dark">
                <PlantImage
                  src={cat.image}
                  alt={cat.name}
                  className="h-full w-full transition duration-500 group-hover:scale-105"
                />
              </div>
              <div className="p-5">
                <div className="flex items-center justify-between">
                  <h2 className="font-display text-xl font-semibold text-ink capitalize group-hover:text-forest">
                    {cat.name}
                  </h2>
                  <span className="rounded-full bg-cream-dark px-3 py-1 text-xs font-medium text-forest">
                    {cat.product_count} {cat.product_count === 1 ? 'plant' : 'plants'}
                  </span>
                </div>
                {cat.description && (
                  <p className="mt-2 line-clamp-2 text-sm text-muted">{cat.description}</p>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
