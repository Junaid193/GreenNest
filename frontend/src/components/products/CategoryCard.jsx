import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import PlantImage from '../common/PlantImage';

export default function CategoryCard({ category, variant = 'pill' }) {
  if (!category) return null;

  if (variant === 'card') {
    return (
      <Link
        to={`/categories/${category.slug}`}
        className="group flex flex-col overflow-hidden rounded-2xl border border-[#252B23]/8 bg-white shadow-[0_2px_12px_rgba(18,61,37,0.04)] transition duration-300 hover:-translate-y-0.5 hover:border-[#123D25]/25 hover:shadow-[0_10px_28px_rgba(18,61,37,0.08)]"
      >
        <div className="relative aspect-[16/10] overflow-hidden bg-[#EFECE3]">
          <PlantImage
            src={category.image}
            alt={category.name}
            className="h-full w-full transition duration-500 group-hover:scale-105"
          />
        </div>
        <div className="flex flex-1 flex-col p-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-xl font-semibold text-[#252B23] capitalize transition group-hover:text-[#123D25]">
              {category.name}
            </h3>
            <span className="shrink-0 rounded-full bg-[#F5F0E5] px-3 py-1 text-xs font-semibold text-[#123D25]">
              {category.product_count} {category.product_count === 1 ? 'plant' : 'plants'}
            </span>
          </div>
          {category.description && (
            <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-[#77736A]">
              {category.description}
            </p>
          )}
          <span className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#123D25] transition group-hover:gap-2">
            Explore collection
            <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </div>
      </Link>
    );
  }

  return (
    <Link
      to={`/categories/${category.slug}`}
      className="group flex items-center gap-3 rounded-2xl border border-[#252B23]/8 bg-[#F3EFE6] p-2.5 pr-4 transition duration-200 hover:-translate-y-0.5 hover:border-[#123D25]/25 hover:bg-white hover:shadow-[0_6px_20px_rgba(18,61,37,0.06)]"
    >
      <div className="h-14 w-14 shrink-0 overflow-hidden rounded-xl bg-white">
        <PlantImage
          src={category.image}
          alt={category.name}
          showPlaceholderLabel={false}
          className="h-full w-full transition duration-300 group-hover:scale-105"
        />
      </div>
      <div className="min-w-0 flex-1">
        <h3 className="line-clamp-2 text-sm font-semibold leading-tight text-[#252B23] capitalize transition group-hover:text-[#123D25]">
          {category.name}
        </h3>
        {typeof category.product_count === 'number' && (
          <p className="mt-0.5 text-[11px] text-[#77736A]">
            {category.product_count} {category.product_count === 1 ? 'plant' : 'plants'}
          </p>
        )}
      </div>
    </Link>
  );
}
