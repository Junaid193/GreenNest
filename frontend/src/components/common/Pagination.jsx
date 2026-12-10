import { ChevronLeft, ChevronRight } from 'lucide-react';

export default function Pagination({
  currentPage = 1,
  totalPages = null,
  hasPrev = false,
  hasNext = false,
  onPageChange,
  className = '',
}) {
  if (!hasPrev && !hasNext && (!totalPages || totalPages <= 1)) {
    return null;
  }

  return (
    <nav
      aria-label="Pagination"
      className={`flex items-center justify-center gap-3 ${className}`}
    >
      <button
        type="button"
        disabled={!hasPrev}
        onClick={() => onPageChange?.(currentPage - 1)}
        className="inline-flex items-center gap-1.5 rounded-full border border-[#252B23]/15 bg-white px-4 py-2 text-sm font-medium text-[#252B23] transition hover:border-[#123D25] hover:text-[#123D25] disabled:cursor-not-allowed disabled:opacity-40"
      >
        <ChevronLeft className="h-4 w-4" />
        Previous
      </button>

      <span className="rounded-full bg-[#F3EFE6] px-4 py-1.5 text-xs font-semibold text-[#123D25]">
        {totalPages ? `Page ${currentPage} of ${totalPages}` : `Page ${currentPage}`}
      </span>

      <button
        type="button"
        disabled={!hasNext}
        onClick={() => onPageChange?.(currentPage + 1)}
        className="inline-flex items-center gap-1.5 rounded-full border border-[#252B23]/15 bg-white px-4 py-2 text-sm font-medium text-[#252B23] transition hover:border-[#123D25] hover:text-[#123D25] disabled:cursor-not-allowed disabled:opacity-40"
      >
        Next
        <ChevronRight className="h-4 w-4" />
      </button>
    </nav>
  );
}
