import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import PlantImage from '../common/PlantImage';

export default function CategoryCard({ category, variant = 'pill' }) {
  if (!category) return null;

  if (variant === 'card') {
    return (
      <Link
        to={`/categories/${category.slug}`}
        className="group flex h-full flex-col overflow-hidden rounded-2xl border border-[#252B23]/8 bg-white shadow-[0_2px_12px_rgba(18,61,37,0.04)] transition duration-300 hover:-translate-y-0.5 hover:border-[#123D25]/25 hover:shadow-[0_10px_28px_rgba(18,61,37,0.08)]"
      >
        <div className="relative aspect-[16/9] overflow-hidden bg-[#EFECE3]">
          <PlantImage
            src={category.image}
            alt={category.name}
            className="h-full w-full transition duration-500 group-hover:scale-105"
          />
        </div>
        <div className="flex flex-1 flex-col p-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-[17px] font-semibold text-[#252B23] capitalize transition group-hover:text-[#123D25]">
              {category.name}
            </h3>
            <span className="shrink-0 rounded-full bg-[#F5F0E5] px-2.5 py-1 text-[11px] font-semibold text-[#123D25]">
              {category.product_count} {category.product_count === 1 ? 'plant' : 'plants'}
            </span>
          </div>
          <div className="mt-1.5 min-h-[2.25rem]">
            {category.description && (
              <p className="line-clamp-2 text-[13px] leading-relaxed text-[#77736A]">
                {category.description}
              </p>
            )}
          </div>
          <span className="mt-auto inline-flex items-center gap-1.5 pt-3 text-xs font-semibold text-[#123D25] transition group-hover:gap-2">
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
      className="group flex items-center gap-4 rounded-2xl border border-[#252B23]/10 bg-white p-3.5 shadow-[0_2px_12px_rgba(18,61,37,0.04)] transition duration-200 hover:-translate-y-0.5 hover:border-[#123D25]/30 hover:shadow-[0_10px_26px_rgba(18,61,37,0.08)] sm:p-4"
    >
      <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-[#EFECE3] sm:h-24 sm:w-24">
        <PlantImage
          src={category.image}
          alt={category.name}
          showPlaceholderLabel={false}
          className="h-full w-full transition duration-300 group-hover:scale-105"
        />
      </div>
      <div className="min-w-0 flex-1">
        <h3 className="font-display text-lg font-semibold leading-snug text-[#252B23] capitalize transition group-hover:text-[#123D25]">
          {category.name}
        </h3>
        {category.description && (
          <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[#77736A]">
            {category.description}
          </p>
        )}
        {typeof category.product_count === 'number' && (
          <p className="mt-1.5 text-xs font-semibold text-[#123D25]">
            {category.product_count} {category.product_count === 1 ? 'plant' : 'plants'}
          </p>
        )}
      </div>
    </Link>
  );
}
