import { useState } from 'react';
import { Leaf } from 'lucide-react';

export default function PlantImage({ src, alt, className = '' }) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={`flex flex-col items-center justify-center bg-gradient-to-br from-[#EAEFE6] via-[#DCE6D7] to-[#CBD9C4] text-forest/70 ${className}`}
        aria-label={alt || 'Botanical plant placeholder'}
      >
        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-white/70 shadow-sm">
          <Leaf className="h-7 w-7 text-forest" />
        </div>
        <span className="mt-2 px-3 text-center text-xs font-medium tracking-wide text-forest/75">
          {alt || 'GreenNest Plant'}
        </span>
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
