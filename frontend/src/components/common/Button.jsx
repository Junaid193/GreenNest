import { Link } from 'react-router-dom';
import { Loader2 } from 'lucide-react';

const VARIANTS = {
  primary:
    'bg-[#123D25] text-white hover:bg-[#1B472A] focus-visible:ring-[#123D25]/30 shadow-xs',
  secondary:
    'border border-[#252B23]/20 bg-white text-[#252B23] hover:border-[#123D25] hover:text-[#123D25] focus-visible:ring-[#123D25]/20',
  soft:
    'bg-[#F3EFE6] text-[#123D25] hover:bg-[#EAE3D3] focus-visible:ring-[#123D25]/20',
  ghost:
    'bg-transparent text-[#252B23] hover:bg-[#F3EFE6] hover:text-[#123D25] focus-visible:ring-[#123D25]/20',
  gold:
    'bg-[#C89B55] text-white hover:bg-[#B08440] focus-visible:ring-[#C89B55]/30 shadow-xs',
  danger:
    'border border-red-200 bg-red-50 text-red-700 hover:bg-red-100 focus-visible:ring-red-200',
};

const SIZES = {
  sm: 'px-3.5 py-1.5 text-xs gap-1.5',
  md: 'px-5 py-2.5 text-sm gap-2',
  lg: 'px-7 py-3.5 text-sm gap-2',
  icon: 'h-9 w-9 p-0',
};

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled = false,
  to = null,
  type = 'button',
  className = '',
  ...props
}) {
  const baseClass =
    'inline-flex items-center justify-center rounded-full font-medium transition duration-200 focus:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-55';
  const resolvedClass = `${baseClass} ${VARIANTS[variant] || VARIANTS.primary} ${
    SIZES[size] || SIZES.md
  } ${className}`;

  if (to) {
    return (
      <Link to={to} className={resolvedClass} {...props}>
        {children}
      </Link>
    );
  }

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={resolvedClass}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
}
