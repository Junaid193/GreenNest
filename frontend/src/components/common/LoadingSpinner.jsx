import { Sprout } from 'lucide-react';

export default function LoadingSpinner({ label = 'Loading...', compact = false }) {
  return (
    <div
      className={`flex flex-col items-center justify-center gap-3 text-center ${
        compact ? 'py-6' : 'py-14'
      }`}
    >
      <div className="relative flex h-12 w-12 items-center justify-center rounded-full border border-[#78966A]/30 bg-white text-[#123D25] shadow-xs">
        <Sprout className="h-5 w-5 animate-pulse" />
      </div>
      {label && <p className="text-sm font-medium text-[#77736A]">{label}</p>}
    </div>
  );
}
