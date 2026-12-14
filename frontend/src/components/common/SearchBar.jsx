import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, X } from 'lucide-react';

export default function SearchBar({
  value,
  onChange,
  onSubmit,
  placeholder = 'Search plants, categories...',
  className = '',
  autoNavigate = true,
  size = 'md',
}) {
  const navigate = useNavigate();
  const [internalQuery, setInternalQuery] = useState('');

  const isControlled = value !== undefined;
  const query = isControlled ? value : internalQuery;

  const setQuery = (next) => {
    if (isControlled) {
      onChange?.(next);
    } else {
      setInternalQuery(next);
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (onSubmit) {
      onSubmit(trimmed);
      return;
    }
    if (autoNavigate && trimmed) {
      navigate(`/search?q=${encodeURIComponent(trimmed)}`);
    }
  };

  const paddingClass =
    size === 'sm'
      ? 'py-2 pr-9 pl-9 text-sm max-sm:pr-3 max-sm:pl-9'
      : 'py-2.5 pr-10 pl-10 text-sm';

  return (
    <form onSubmit={handleFormSubmit} className={`relative w-full ${className}`}>
      <Search
        className="pointer-events-none absolute top-1/2 left-3.5 h-[18px] w-[18px] -translate-y-1/2 text-[#77736A]"
        aria-hidden="true"
      />
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className={`w-full rounded-full border border-[#252B23]/12 bg-white text-[#252B23] placeholder:text-[#77736A]/75 transition-colors focus:border-[#123D25] focus:outline-none focus:ring-2 focus:ring-[#123D25]/10 ${paddingClass}`}
      />
      {query && (
        <button
          type="button"
          onClick={() => setQuery('')}
          aria-label="Clear search"
          className="absolute top-1/2 right-2.5 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full text-[#77736A] transition-colors hover:bg-[#F5F0E5] hover:text-[#252B23] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </form>
  );
}
