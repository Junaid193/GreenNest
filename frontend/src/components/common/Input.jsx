import { forwardRef } from 'react';

const baseFieldClass =
  'w-full rounded-lg border bg-white px-4 py-2.5 text-sm text-[#252B23] placeholder:text-[#77736A]/70 transition focus:outline-none focus:ring-2';

function getStateBorder(error) {
  return error
    ? 'border-red-300 focus:border-red-500 focus:ring-red-200'
    : 'border-[#252B23]/15 focus:border-[#123D25] focus:ring-[#123D25]/15';
}

export const Input = forwardRef(function Input(
  { label, id, error, helperText, icon: Icon, className = '', wrapperClassName = '', ...props },
  ref
) {
  return (
    <div className={wrapperClassName}>
      {label && (
        <label
          htmlFor={id}
          className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#77736A]"
        >
          {label}
        </label>
      )}
      <div className="relative">
        {Icon && (
          <Icon className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#77736A]" />
        )}
        <input
          ref={ref}
          id={id}
          aria-invalid={Boolean(error)}
          className={`${baseFieldClass} ${getStateBorder(error)} ${
            Icon ? 'pl-10' : ''
          } disabled:cursor-not-allowed disabled:bg-[#F5F0E5]/70 disabled:text-[#77736A] ${className}`}
          {...props}
        />
      </div>
      {error && (
        <p role="alert" className="mt-1 text-xs text-red-600">
          {error}
        </p>
      )}
      {!error && helperText && <p className="mt-1 text-xs text-[#77736A]">{helperText}</p>}
    </div>
  );
});

export const Textarea = forwardRef(function Textarea(
  { label, id, error, helperText, className = '', wrapperClassName = '', rows = 3, ...props },
  ref
) {
  return (
    <div className={wrapperClassName}>
      {label && (
        <label
          htmlFor={id}
          className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#77736A]"
        >
          {label}
        </label>
      )}
      <textarea
        ref={ref}
        id={id}
        rows={rows}
        aria-invalid={Boolean(error)}
        className={`${baseFieldClass} ${getStateBorder(error)} ${className}`}
        {...props}
      />
      {error && (
        <p role="alert" className="mt-1 text-xs text-red-600">
          {error}
        </p>
      )}
      {!error && helperText && <p className="mt-1 text-xs text-[#77736A]">{helperText}</p>}
    </div>
  );
});

export const Select = forwardRef(function Select(
  { label, id, error, helperText, className = '', wrapperClassName = '', children, ...props },
  ref
) {
  return (
    <div className={wrapperClassName}>
      {label && (
        <label
          htmlFor={id}
          className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#77736A]"
        >
          {label}
        </label>
      )}
      <select
        ref={ref}
        id={id}
        aria-invalid={Boolean(error)}
        className={`${baseFieldClass} ${getStateBorder(error)} ${className}`}
        {...props}
      >
        {children}
      </select>
      {error && (
        <p role="alert" className="mt-1 text-xs text-red-600">
          {error}
        </p>
      )}
      {!error && helperText && <p className="mt-1 text-xs text-[#77736A]">{helperText}</p>}
    </div>
  );
});

export default Input;
