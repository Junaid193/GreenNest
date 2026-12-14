import { forwardRef } from 'react';
import { extractIndianMobileDigits } from '../../utils/formatters';

/**
 * Mobile number input with a fixed, non-editable +91 country-code prefix.
 * Stores/surfaces only the 10-digit national number via onChange.
 */
const PhoneNumberInput = forwardRef(function PhoneNumberInput(
  {
    label,
    id,
    value = '',
    onChange,
    error = '',
    helperText = '',
    required = false,
    disabled = false,
    placeholder = '9876543210',
    className = '',
    wrapperClassName = '',
    inputClassName = '',
    labelClassName = 'mb-1.5 block text-xs font-semibold uppercase tracking-[0.14em] text-[#77736A]',
    prefix = '+91',
    name,
    autoComplete = 'tel',
    ...props
  },
  ref
) {
  const digits = extractIndianMobileDigits(value);

  const handleChange = (e) => {
    const nextDigits = extractIndianMobileDigits(e.target.value);
    onChange?.(nextDigits);
  };

  const borderClass = error
    ? 'border-red-300 focus-within:border-red-400 focus-within:ring-red-100'
    : 'border-[#252B23]/15 focus-within:border-[#123D25] focus-within:ring-[#123D25]/10';

  const disabledClass = disabled ? 'bg-[#F5F0E5]/60 cursor-not-allowed' : 'bg-white';

  return (
    <div className={wrapperClassName}>
      {label && (
        <label htmlFor={id} className={labelClassName}>
          {label} {required && <span className="text-[#C89B55]">*</span>}
        </label>
      )}
      <div
        className={`mt-2 flex w-full items-stretch overflow-hidden rounded-lg border transition-colors focus-within:outline-none focus-within:ring-2 ${borderClass} ${disabledClass} ${className}`}
      >
        <span
          className="inline-flex select-none items-center border-r border-[#252B23]/10 bg-[#F5F0E5]/70 px-3.5 text-sm font-medium text-[#252B23]"
          aria-hidden="true"
        >
          {prefix}
        </span>
        <span className="sr-only">Country code {prefix}</span>
        <input
          ref={ref}
          id={id}
          name={name}
          type="tel"
          inputMode="numeric"
          autoComplete={autoComplete}
          pattern="[6-9][0-9]{9}"
          maxLength={10}
          required={required}
          disabled={disabled}
          value={digits}
          onChange={handleChange}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : helperText ? `${id}-help` : undefined}
          className={`min-w-0 flex-1 bg-transparent px-3.5 py-2.5 text-sm text-[#252B23] placeholder:text-[#77736A]/65 focus:outline-none disabled:cursor-not-allowed ${inputClassName}`}
          {...props}
        />
      </div>
      {error ? (
        <p id={id ? `${id}-error` : undefined} role="alert" className="mt-1.5 text-xs text-red-600">
          {error}
        </p>
      ) : helperText ? (
        <p id={id ? `${id}-help` : undefined} className="mt-1.5 text-xs text-[#77736A]">
          {helperText}
        </p>
      ) : null}
    </div>
  );
});

export default PhoneNumberInput;
