import { useState } from 'react';
import { Leaf } from 'lucide-react';

export default function PlantImage({ src, alt, className = '', showPlaceholderLabel = true }) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={`flex flex-col items-center justify-center bg-[#EFECE3] text-[#123D25]/70 ${className}`}
        aria-label={alt || 'Botanical plant placeholder'}
      >
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-white/80 shadow-xs">
          <Leaf className="h-6 w-6 text-[#123D25]" />
        </div>
        {showPlaceholderLabel && (
          <span className="mt-2 line-clamp-1 px-3 text-center text-[11px] font-medium tracking-wide text-[#77736A]">
            {alt || 'GreenNest Plant'}
          </span>
        )}
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      onError={() => setFailed(true)}
      className={`object-cover ${className}`}
      loading="lazy"
    />
  );
}
