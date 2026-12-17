import { validateIndianMobileNumber } from './formatters.js';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function formatCountdown(seconds) {
  const safeSeconds = Math.max(0, Number(seconds) || 0);
  const mins = Math.floor(safeSeconds / 60);
  const secs = safeSeconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function getOtpValidationError(value = '') {
  return /^\d{6}$/.test(String(value).trim())
    ? ''
    : 'Please enter the 6-digit numeric verification code.';
}

export function getResendRetryAfter(error) {
  const raw = error?.response?.data?.retry_after;
  if (raw === undefined || raw === null || raw === '') return null;
  const seconds = Number(raw);
  return Number.isFinite(seconds) && seconds > 0 ? Math.ceil(seconds) : null;
}

/**
 * Validate seller application input and build the exact API payload for either
 * onboarding path: an authenticated customer applying with their own account,
 * or a legacy new seller account that still needs OTP verification.
 */
export function buildSellerApplicationSubmission(form = {}, options = {}) {
  const {
    existingAccountApply = false,
    hasSellerApplication = false,
    isEmailVerified = false,
  } = options;

  const failure = (error) => ({ ok: false, error, payload: null, registeredEmail: '' });

  if (existingAccountApply && hasSellerApplication) {
    return failure('A seller application already exists for this account.');
  }

  const phoneCheck = validateIndianMobileNumber(form.phone_number);
  if (!phoneCheck.valid) return failure(phoneCheck.error);

  let normalizedBusinessPhone = '';
  if ((form.business_phone || '').trim()) {
    const businessPhoneCheck = validateIndianMobileNumber(form.business_phone);
    if (!businessPhoneCheck.valid) {
      return failure(`Store support phone: ${businessPhoneCheck.error}`);
    }
    normalizedBusinessPhone = businessPhoneCheck.normalized;
  }

  if (existingAccountApply) {
    if (!isEmailVerified) {
      return failure('Please verify your account email address before applying as a seller.');
    }
    return {
      ok: true,
      error: '',
      registeredEmail: '',
      payload: {
        seller_name: (form.seller_name || '').trim(),
        phone_number: phoneCheck.normalized,
        business_name: (form.business_name || '').trim(),
        business_description: form.business_description || '',
        business_address: form.business_address || '',
        city: form.city || '',
        state: form.state || '',
        pincode: form.pincode || '',
        business_email: (form.business_email || '').trim(),
        business_phone: normalizedBusinessPhone,
      },
    };
  }

  const email = (form.email || '').trim();
  if (!EMAIL_PATTERN.test(email)) {
    return failure('Please enter a valid email address.');
  }
  if ((form.password || '').length < 8) {
    return failure('Password must be at least 8 characters long.');
  }

  return {
    ok: true,
    error: '',
    registeredEmail: email.toLowerCase(),
    payload: {
      ...form,
      username: (form.username || '').trim(),
      email,
      phone_number: phoneCheck.normalized,
      business_phone: normalizedBusinessPhone,
    },
  };
}
