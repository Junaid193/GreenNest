import { Sprout } from 'lucide-react';

export default function LoadingSpinner({ label = 'Loading...' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-12 text-center">
      <div className="flex h-11 w-11 items-center justify-center rounded-full bg-sage/25 text-forest animate-pulse">
        <Sprout className="h-5 w-5" />
      </div>
      <p className="text-sm font-medium text-muted">{label}</p>
    </div>
  );
}
