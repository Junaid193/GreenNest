import { Suspense, lazy, useEffect, useState } from 'react';
import { Briefcase, Home, MapPin } from 'lucide-react';
import { validateMobileNumber } from '../../utils/formatters';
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
      phone_number: initialAddress.phone_number || '',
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
    phone_number: defaultPhone,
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

    const phoneCheck = validateMobileNumber(form.phone_number);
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
    'mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm text-ink focus:border-forest focus:bg-white focus:outline-none';
  const labelClass = 'block text-xs font-semibold uppercase tracking-wider text-muted';

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <Suspense
        fallback={
          <div className="rounded-2xl border border-forest/10 bg-cream/40 p-6">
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
          className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {validationError || error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="addr-full-name" className={labelClass}>
            Full Name *
          </label>
          <input
            id="addr-full-name"
            type="text"
            required
            maxLength={150}
            value={form.full_name}
            onChange={handleFieldChange('full_name')}
            placeholder="Recipient full name"
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-phone" className={labelClass}>
            Mobile Number *
          </label>
          <input
            id="addr-phone"
            type="tel"
            required
            maxLength={20}
            value={form.phone_number}
            onChange={handleFieldChange('phone_number')}
            placeholder="+91 9876543210"
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-house" className={labelClass}>
            Flat / House / Building Name *
          </label>
          <input
            id="addr-house"
            type="text"
            required
            maxLength={200}
            value={form.house_number}
            onChange={handleFieldChange('house_number')}
            placeholder="e.g. Apt 402, Fern Residency"
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-road" className={labelClass}>
            Road / Street / Area *
          </label>
          <input
            id="addr-road"
            type="text"
            required
            maxLength={200}
            value={form.road_name}
            onChange={handleFieldChange('road_name')}
            placeholder="e.g. MG Road, Indiranagar"
            className={inputClass}
          />
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="addr-landmark" className={labelClass}>
            Landmark (Optional)
          </label>
          <input
            id="addr-landmark"
            type="text"
            maxLength={200}
            value={form.landmark}
            onChange={handleFieldChange('landmark')}
            placeholder="Near metro station, park, or opposite..."
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-city" className={labelClass}>
            City *
          </label>
          <input
            id="addr-city"
            type="text"
            required
            maxLength={100}
            value={form.city}
            onChange={handleFieldChange('city')}
            placeholder="City"
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-state" className={labelClass}>
            State *
          </label>
          <input
            id="addr-state"
            type="text"
            required
            maxLength={100}
            value={form.state}
            onChange={handleFieldChange('state')}
            placeholder="State"
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-pincode" className={labelClass}>
            PIN Code *
          </label>
          <input
            id="addr-pincode"
            type="text"
            required
            maxLength={10}
            value={form.pincode}
            onChange={handleFieldChange('pincode')}
            placeholder="e.g. 560001"
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor="addr-country" className={labelClass}>
            Country *
          </label>
          <input
            id="addr-country"
            type="text"
            required
            maxLength={100}
            value={form.country}
            onChange={handleFieldChange('country')}
            className={inputClass}
          />
        </div>
      </div>

      {/* Address Type & Default */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-t border-forest/10 pt-5">
        <div>
          <span className={labelClass}>Address Type</span>
          <div className="mt-2 inline-flex gap-2">
            {ADDRESS_TYPES.map(({ value, label, icon: Icon }) => {
              const active = form.address_type === value;
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => setForm((prev) => ({ ...prev, address_type: value }))}
                  className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                    active
                      ? 'bg-forest text-cream shadow-xs'
                      : 'border border-forest/20 bg-white text-ink hover:border-forest/40'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              );
            })}
          </div>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2.5 text-sm font-medium text-ink">
          <input
            type="checkbox"
            checked={form.is_default}
            onChange={handleFieldChange('is_default')}
            className="h-4 w-4 rounded border-forest/30 accent-forest"
          />
          Set as default delivery address
        </label>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded-full border border-forest/20 bg-white px-5 py-2.5 text-sm font-medium text-ink hover:bg-cream-dark"
          >
            Cancel
          </button>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="rounded-full bg-forest px-7 py-2.5 text-sm font-semibold text-cream shadow-xs transition hover:bg-forest-dark disabled:opacity-60"
        >
          {submitting
            ? 'Saving Address...'
            : initialAddress
              ? 'Update Address'
              : 'Save Address'}
        </button>
      </div>
    </form>
  );
}
