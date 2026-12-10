import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

const VARIANT_STYLES = {
  success: {
    container: 'border-[#123D25]/15 bg-white text-[#252B23]',
    iconWrap: 'bg-[#123D25]/10 text-[#123D25]',
    Icon: CheckCircle2,
  },
  error: {
    container: 'border-red-200 bg-white text-[#252B23]',
    iconWrap: 'bg-red-50 text-red-600',
    Icon: AlertCircle,
  },
  info: {
    container: 'border-[#C89B55]/30 bg-white text-[#252B23]',
    iconWrap: 'bg-[#C89B55]/15 text-[#B08440]',
    Icon: Info,
  },
};

export default function ToastContainer({ toasts = [], onDismiss }) {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2.5 sm:right-6 sm:bottom-6"
    >
      {toasts.map((toast) => {
        const style = VARIANT_STYLES[toast.type] || VARIANT_STYLES.info;
        const { Icon } = style;
        return (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto flex items-start gap-3 rounded-2xl border p-3.5 shadow-[0_10px_30px_rgba(18,61,37,0.12)] transition-all ${style.container}`}
          >
            <span
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${style.iconWrap}`}
            >
              <Icon className="h-4 w-4" />
            </span>
            <div className="min-w-0 flex-1 pt-0.5">
              {toast.title && (
                <p className="text-sm font-semibold leading-snug text-[#252B23]">{toast.title}</p>
              )}
              {toast.message && (
                <p className="mt-0.5 text-xs leading-relaxed text-[#77736A]">{toast.message}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Dismiss notification"
              className="rounded-full p-1 text-[#77736A] transition hover:bg-[#F5F0E5] hover:text-[#252B23]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
