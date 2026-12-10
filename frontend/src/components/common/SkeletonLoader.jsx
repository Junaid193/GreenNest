export function SkeletonBox({ className = '' }) {
  return <div className={`animate-pulse rounded-xl bg-[#EAE3D3]/75 ${className}`} />;
}

export function ProductCardSkeleton() {
  return (
    <div className="overflow-hidden rounded-2xl border border-[#252B23]/8 bg-white">
      <SkeletonBox className="aspect-[4/3.5] w-full rounded-none" />
      <div className="space-y-2.5 p-4">
        <SkeletonBox className="h-4 w-3/4 rounded-md" />
        <SkeletonBox className="h-3 w-1/2 rounded-md" />
        <div className="flex items-center justify-between pt-2">
          <SkeletonBox className="h-5 w-20 rounded-md" />
          <SkeletonBox className="h-9 w-9 rounded-lg" />
        </div>
      </div>
    </div>
  );
}

export function CategoryCardSkeleton({ variant = 'pill' }) {
  if (variant === 'card') {
    return (
      <div className="overflow-hidden rounded-2xl border border-[#252B23]/8 bg-white">
        <SkeletonBox className="aspect-[16/10] w-full rounded-none" />
        <div className="space-y-2 p-5">
          <SkeletonBox className="h-5 w-1/2 rounded-md" />
          <SkeletonBox className="h-3.5 w-full rounded-md" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-3 rounded-2xl border border-[#252B23]/8 bg-[#F3EFE6]/70 p-2.5">
      <SkeletonBox className="h-14 w-14 shrink-0 rounded-xl" />
      <div className="flex-1 space-y-1.5">
        <SkeletonBox className="h-3.5 w-20 rounded-md" />
        <SkeletonBox className="h-3 w-14 rounded-md" />
      </div>
    </div>
  );
}

export function ProductDetailSkeleton() {
  return (
    <div className="grid gap-10 lg:grid-cols-12">
      <div className="lg:col-span-6">
        <SkeletonBox className="aspect-square w-full rounded-3xl" />
      </div>
      <div className="space-y-5 lg:col-span-6">
        <SkeletonBox className="h-6 w-32 rounded-full" />
        <SkeletonBox className="h-10 w-3/4 rounded-xl" />
        <SkeletonBox className="h-4 w-1/3 rounded-md" />
        <SkeletonBox className="h-8 w-28 rounded-lg" />
        <SkeletonBox className="h-24 w-full rounded-2xl" />
        <div className="flex gap-3 pt-2">
          <SkeletonBox className="h-12 w-32 rounded-full" />
          <SkeletonBox className="h-12 flex-1 rounded-full" />
        </div>
      </div>
    </div>
  );
}

export default function SkeletonLoader({ count = 4, type = 'product', className = '' }) {
  const items = Array.from({ length: count });

  if (type === 'category-pill') {
    return (
      <div className={`grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-7 ${className}`}>
        {items.map((_, idx) => (
          <CategoryCardSkeleton key={idx} variant="pill" />
        ))}
      </div>
    );
  }

  if (type === 'category-card') {
    return (
      <div className={`grid gap-6 sm:grid-cols-2 lg:grid-cols-3 ${className}`}>
        {items.map((_, idx) => (
          <CategoryCardSkeleton key={idx} variant="card" />
        ))}
      </div>
    );
  }

  if (type === 'detail') {
    return <ProductDetailSkeleton />;
  }

  return (
    <div className={`grid gap-5 sm:grid-cols-2 lg:grid-cols-4 ${className}`}>
      {items.map((_, idx) => (
        <ProductCardSkeleton key={idx} />
      ))}
    </div>
  );
}
