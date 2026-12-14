import { Suspense, lazy, useEffect, useState } from 'react';
import { Briefcase, Home, MapPin } from 'lucide-react';
import PhoneNumberInput from '../common/PhoneNumberInput';
import { extractIndianMobileDigits, validateIndianMobileNumber } from '../../utils/formatters';
import LoadingSpinner from '../common/LoadingSpinner';

const SmartAddressMap = lazy(() => import('./SmartAddressMap'));

const ADDRESS_TYPES = [
  { value: 'HOME', label: 'Home', icon: Home },
  { value: 'WORK', label: 'Work', icon: Briefcase },
  { value: 'OTHER', label: 'Other', icon: MapPin },
];

function buildInitialForm(initialAddress, defaultName = '', defaultPhone = '') {
  if (initialAddress) {
    return {
      full_name: initialAddress.full_name || '',
      phone_number: extractIndianMobileDigits(initialAddress.phone_number || ''),
      house_number: initialAddress.house_number || '',
      road_name: initialAddress.road_name || '',
      landmark: initialAddress.landmark || '',
      city: initialAddress.city || '',
      state: initialAddress.state || '',
      pincode: initialAddress.pincode || '',
      country: initialAddress.country || 'India',
      latitude: initialAddress.latitude ?? '',
      longitude: initialAddress.longitude ?? '',
      address_type: initialAddress.address_type || 'HOME',
      is_default: Boolean(initialAddress.is_default),
    };
  }

  return {
    full_name: defaultName,
    phone_number: extractIndianMobileDigits(defaultPhone),
    house_number: '',
    road_name: '',
    landmark: '',
    city: '',
    state: '',
    pincode: '',
    country: 'India',
    latitude: '',
    longitude: '',
    address_type: 'HOME',
    is_default: false,
  };
}

export default function AddressForm({
  initialAddress = null,
  defaultName = '',
  defaultPhone = '',
  submitting = false,
  error = '',
  onSubmit,
  onCancel,
}) {
  const [form, setForm] = useState(() =>
    buildInitialForm(initialAddress, defaultName, defaultPhone)
  );
  const [validationError, setValidationError] = useState('');

  useEffect(() => {
    setForm(buildInitialForm(initialAddress, defaultName, defaultPhone));
    setValidationError('');
  }, [initialAddress, defaultName, defaultPhone]);

  const handleFieldChange = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleLocationSelect = (lat, lng) => {
    setForm((prev) => ({
      ...prev,
      latitude: lat,
      longitude: lng,
    }));
  };

  const handleReverseGeocode = (geo) => {
    setForm((prev) => ({
      ...prev,
      road_name: geo.road_name || prev.road_name,
      landmark: geo.landmark || prev.landmark,
      city: geo.city || prev.city,
      state: geo.state || prev.state,
      pincode: geo.pincode || prev.pincode,
      country: geo.country || prev.country || 'India',
    }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    setValidationError('');

    const phoneCheck = validateIndianMobileNumber(form.phone_number);
    if (!phoneCheck.valid) {
      setValidationError(phoneCheck.error);
      return;
    }

    const payload = {
      full_name: form.full_name.trim(),
      phone_number: phoneCheck.normalized,
      house_number: form.house_number.trim(),
      road_name: form.road_name.trim(),
      landmark: form.landmark.trim(),
      city: form.city.trim(),
      state: form.state.trim(),
      pincode: form.pincode.trim(),
      country: form.country.trim() || 'India',
      address_type: form.address_type,
      is_default: Boolean(form.is_default),
      latitude:
        form.latitude !== '' && form.latitude !== null
          ? Number(Number(form.latitude).toFixed(6))
          : null,
      longitude:
        form.longitude !== '' && form.longitude !== null
          ? Number(Number(form.longitude).toFixed(6))
          : null,
    };

    onSubmit(payload);
  };

  const inputClass =
    'mt-2 block w-full rounded-lg border border-[#252B23]/15 bg-white px-3.5 py-2.5 text-sm text-[#252B23] placeholder:text-[#77736A]/65 transition-colors focus:border-[#123D25] focus:outline-none focus:ring-2 focus:ring-[#123D25]/10 disabled:cursor-not-allowed disabled:bg-[#F5F0E5]/60';
  const labelClass = 'block text-xs font-semibold uppercase tracking-[0.14em] text-[#77736A]';

  return (
    <form onSubmit={handleSubmit} className="space-y-7">
      <Suspense
        fallback={
          <div className="rounded-xl border border-[#252B23]/10 bg-[#F5F0E5]/40 p-6">
            <LoadingSpinner label="Loading map..." />
          </div>
        }
      >
        <SmartAddressMap
          latitude={form.latitude}
          longitude={form.longitude}
          onLocationSelect={handleLocationSelect}
          onReverseGeocode={handleReverseGeocode}
        />
      </Suspense>

      {(validationError || error) && (
        <div
          role="alert"
          className="rounded-xl border border-red-200/80 bg-red-50/70 px-4 py-3 text-sm text-red-700"
        >
          {validationError || error}
        </div>
      )}

      <div className="space-y-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
            Contact details
          </p>
          <div className="mt-4 grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="addr-full-name" className={labelClass}>
                Full name <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-full-name"
                type="text"
                required
                maxLength={150}
                value={form.full_name}
                onChange={handleFieldChange('full_name')}
                placeholder="Recipient full name"
                autoComplete="name"
                className={inputClass}
              />
            </div>

            <div>
              <PhoneNumberInput
                label="Mobile number"
                id="addr-phone"
                required
                value={form.phone_number}
                onChange={(digits) => setForm((prev) => ({ ...prev, phone_number: digits }))}
                placeholder="9876543210"
                labelClassName={labelClass}
                className="mt-2"
              />
            </div>
          </div>
        </div>

        <div className="border-t border-[#252B23]/8 pt-6">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
            Address
          </p>
          <div className="mt-4 grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="addr-house" className={labelClass}>
                Flat / house / building <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-house"
                type="text"
                required
                maxLength={200}
                value={form.house_number}
                onChange={handleFieldChange('house_number')}
                placeholder="e.g. Apt 402, Fern Residency"
                autoComplete="address-line1"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="addr-road" className={labelClass}>
                Road / street / area <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-road"
                type="text"
                required
                maxLength={200}
                value={form.road_name}
                onChange={handleFieldChange('road_name')}
                placeholder="e.g. MG Road, Indiranagar"
                autoComplete="address-line2"
                className={inputClass}
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="addr-landmark" className={labelClass}>
                Landmark <span className="font-normal normal-case tracking-normal text-[#77736A]/80">(optional)</span>
              </label>
              <input
                id="addr-landmark"
                type="text"
                maxLength={200}
                value={form.landmark}
                onChange={handleFieldChange('landmark')}
                placeholder="Near metro station, park, or a recognizable point"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="addr-city" className={labelClass}>
                City <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-city"
                type="text"
                required
                maxLength={100}
                value={form.city}
                onChange={handleFieldChange('city')}
                placeholder="City"
                autoComplete="address-level2"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="addr-state" className={labelClass}>
                State <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-state"
                type="text"
                required
                maxLength={100}
                value={form.state}
                onChange={handleFieldChange('state')}
                placeholder="State"
                autoComplete="address-level1"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="addr-pincode" className={labelClass}>
                PIN code <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-pincode"
                type="text"
                required
                maxLength={10}
                value={form.pincode}
                onChange={handleFieldChange('pincode')}
                placeholder="e.g. 560001"
                autoComplete="postal-code"
                inputMode="numeric"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="addr-country" className={labelClass}>
                Country <span className="text-[#C89B55]">*</span>
              </label>
              <input
                id="addr-country"
                type="text"
                required
                maxLength={100}
                value={form.country}
                onChange={handleFieldChange('country')}
                autoComplete="country-name"
                className={inputClass}
              />
            </div>
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-5 border-t border-[#252B23]/8 pt-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className={labelClass}>Address type</span>
          <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Address type">
            {ADDRESS_TYPES.map(({ value, label, icon: Icon }) => {
              const active = form.address_type === value;
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => setForm((prev) => ({ ...prev, address_type: value }))}
                  aria-pressed={active}
                  className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 ${
                    active
                      ? 'bg-[#123D25] text-white'
                      : 'border border-[#252B23]/15 bg-white text-[#252B23] hover:border-[#123D25]/35 hover:text-[#123D25]'
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  {label}
                </button>
              );
            })}
          </div>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-3 text-sm text-[#252B23]">
          <input
            type="checkbox"
            checked={form.is_default}
            onChange={handleFieldChange('is_default')}
            className="h-4 w-4 rounded border-[#252B23]/25 text-[#123D25] accent-[#123D25] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20"
          />
          <span>Set as default delivery address</span>
        </label>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#252B23]/8 pt-6">
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="inline-flex items-center justify-center rounded-full border border-[#252B23]/15 bg-white px-5 py-2.5 text-sm font-medium text-[#252B23] transition-colors hover:bg-[#F5F0E5]/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/15"
          >
            Cancel
          </button>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center justify-center rounded-full bg-[#123D25] px-6 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1B472A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting
            ? 'Saving...'
            : initialAddress
              ? 'Update address'
              : 'Save address'}
        </button>
      </div>
    </form>
  );
}
