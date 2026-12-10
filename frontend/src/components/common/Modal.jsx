import { useEffect } from 'react';
import { X } from 'lucide-react';

const MAX_WIDTHS = {
  sm: 'max-w-md',
  md: 'max-w-lg',
  lg: 'max-w-2xl',
  xl: 'max-w-4xl',
};

export default function Modal({
  open,
  onClose,
  title,
  subtitle = '',
  size = 'md',
  children,
  footer = null,
}) {
  useEffect(() => {
    if (!open) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        onClose?.();
      }
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={title ? 'gn-modal-title' : undefined}
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        className="fixed inset-0 bg-[#252B23]/45 backdrop-blur-xs transition-opacity"
        onClick={onClose}
      />

      <div
        className={`relative z-10 flex max-h-[90vh] w-full flex-col overflow-hidden rounded-3xl border border-[#252B23]/10 bg-white shadow-[0_24px_60px_rgba(18,61,37,0.18)] ${
          MAX_WIDTHS[size] || MAX_WIDTHS.md
        }`}
      >
        {(title || onClose) && (
          <div className="flex items-start justify-between gap-4 border-b border-[#252B23]/10 px-6 py-4">
            <div>
              {title && (
                <h2 id="gn-modal-title" className="font-display text-xl font-semibold text-[#252B23]">
                  {title}
                </h2>
              )}
              {subtitle && <p className="mt-0.5 text-xs text-[#77736A]">{subtitle}</p>}
            </div>
            {onClose && (
              <button
                type="button"
                onClick={onClose}
                aria-label="Close modal"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[#77736A] transition hover:bg-[#F5F0E5] hover:text-[#252B23]"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        )}

        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>

        {footer && (
          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#252B23]/10 bg-[#F5F0E5]/50 px-6 py-4">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
