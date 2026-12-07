export function formatPrice(value) {
  const num = Number(value ?? 0);
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(Number.isNaN(num) ? 0 : num);
}

export function getPrimaryImage(product) {
  if (!product) return null;
  if (product.image_url) return product.image_url;
  if (Array.isArray(product.images) && product.images.length > 0) {
    const primary = product.images.find((img) => img.is_primary);
    return (primary || product.images[0]).image_url;
  }
  return null;
}

export function getSunlightLabel(code) {
  const map = {
    LOW: 'Low Light',
    INDIRECT: 'Indirect Sunlight',
    DIRECT: 'Direct Sunlight',
    FULL: 'Full Sunlight',
  };
  return map[code] || code || 'Adaptable';
}

export function getSuitabilityLabel(code) {
  const map = {
    INDOOR: 'Indoor',
    OUTDOOR: 'Outdoor',
    BOTH: 'Indoor & Outdoor',
  };
  return map[code] || code || 'Indoor';
}

export function parseApiError(error, fallback = 'Something went wrong. Please try again.') {
  const data = error?.response?.data;
  if (!data) {
    return error?.message || fallback;
  }
  if (typeof data === 'string') {
    return data;
  }
  if (data.detail) {
    return data.detail;
  }
  if (data.error) {
    return data.error;
  }
  if (data.message) {
    return data.message;
  }
  // Flatten DRF field validation errors
  const fieldMessages = Object.entries(data).map(([field, messages]) => {
    const text = Array.isArray(messages) ? messages.join(', ') : String(messages);
    return field === 'non_field_errors' ? text : `${field.replace(/_/g, ' ')}: ${text}`;
  });
  return fieldMessages.length > 0 ? fieldMessages.join(' | ') : fallback;
}

export function normalizeMobileNumber(value = '') {
  let cleaned = String(value).trim().replace(/[\s().-]+/g, '');
  if (cleaned.startsWith('00') && cleaned.length > 12) {
    cleaned = `+${cleaned.slice(2)}`;
  } else if (cleaned.length === 11 && cleaned.startsWith('0') && cleaned[1] !== '0') {
    cleaned = cleaned.slice(1);
  }
  return cleaned;
}

export function validateMobileNumber(value = '') {
  const normalized = normalizeMobileNumber(value);
  if (!normalized) {
    return { valid: false, normalized: '', error: 'Mobile number is required.' };
  }
  const digits = normalized.startsWith('+') ? normalized.slice(1) : normalized;
  const uniqueDigits = new Set(digits.split(''));
  if (!/^\+?[1-9]\d{9,14}$/.test(normalized) || normalized.length > 15 || uniqueDigits.size === 1) {
    return {
      valid: false,
      normalized,
      error: 'Please enter a valid 10 to 15 digit mobile number (e.g., 9876543210 or +919876543210).',
    };
  }
  return { valid: true, normalized, error: '' };
}
