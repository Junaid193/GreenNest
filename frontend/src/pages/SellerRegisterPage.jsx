import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, Mail, RefreshCw, ShieldCheck, Store } from 'lucide-react';
import { authService } from '../api/authService';
import { sellerService } from '../api/sellerService';
import { useAuth } from '../context/AuthContext';
import PhoneNumberInput from '../components/common/PhoneNumberInput';
import { extractIndianMobileDigits, parseApiError, validateIndianMobileNumber } from '../utils/formatters';

function formatCountdown(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function SellerRegisterPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState('register'); // 'register' | 'verify'
  const [form, setForm] = useState({
    username: '',
    seller_name: '',
    email: '',
    phone_number: '',
    password: '',
    business_name: '',
    business_description: '',
    business_address: '',
    city: '',
    state: '',
    pincode: '',
    business_email: '',
    business_phone: '',
  });
  const [registeredEmail, setRegisteredEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [expirySeconds, setExpirySeconds] = useState(300);
  const [resendCooldown, setResendCooldown] = useState(60);

  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [error, setError] = useState('');
  const [infoMessage, setInfoMessage] = useState('');

  useEffect(() => {
    if (step !== 'verify') return undefined;
    const timer = setInterval(() => {
      setExpirySeconds((prev) => (prev > 0 ? prev - 1 : 0));
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [step]);

  const handleFieldChange = (field) => (e) => {
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
  };

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMessage('');

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(form.email.trim())) {
      setError('Please enter a valid email address.');
      return;
    }

    const phoneCheck = validateIndianMobileNumber(form.phone_number);
    if (!phoneCheck.valid) {
      setError(phoneCheck.error);
      return;
    }

    let normalizedBusinessPhone = '';
    if ((form.business_phone || '').trim()) {
      const bizPhoneCheck = validateIndianMobileNumber(form.business_phone);
      if (!bizPhoneCheck.valid) {
        setError(`Store support phone: ${bizPhoneCheck.error}`);
        return;
      }
      normalizedBusinessPhone = bizPhoneCheck.normalized;
    }

    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    setSubmitting(true);
    try {
      const data = await sellerService.registerSeller({
        ...form,
        username: form.username.trim(),
        email: form.email.trim(),
        phone_number: phoneCheck.normalized,
        business_phone: normalizedBusinessPhone,
      });
      setRegisteredEmail(data.email || form.email.trim().toLowerCase());
      setExpirySeconds(data.expires_in_seconds ?? 300);
      setResendCooldown(data.resend_cooldown_seconds ?? 60);
      setOtp('');
      setInfoMessage(data.message || 'Verification code sent to your email.');
      setStep('verify');
    } catch (err) {
      setError(parseApiError(err, 'Seller registration failed. Please check your details.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifySubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMessage('');

    if (!/^\d{6}$/.test(otp.trim())) {
      setError('Please enter the 6-digit numeric verification code.');
      return;
    }

    setSubmitting(true);
    try {
      await authService.verifyEmail({
        email: registeredEmail,
        otp: otp.trim(),
      });
      await login({
        username: form.username.trim(),
        password: form.password,
      });
      navigate('/seller/dashboard', { replace: true });
    } catch (err) {
      setError(parseApiError(err, 'Verification failed. Please check your OTP.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendOtp = async () => {
    if (resendCooldown > 0 || resending) return;
    setError('');
    setInfoMessage('');
    setResending(true);
    try {
      const data = await authService.resendOtp({ email: registeredEmail });
      setExpirySeconds(data.expires_in_seconds ?? 300);
      setResendCooldown(data.resend_cooldown_seconds ?? 60);
      setOtp('');
      setInfoMessage(data.message || 'A new 6-digit OTP has been sent.');
    } catch (err) {
      const retryAfter = err?.response?.data?.retry_after;
      if (retryAfter) {
        setResendCooldown(Number(retryAfter));
      }
      setError(parseApiError(err, 'Could not resend verification code.'));
    } finally {
      setResending(false);
    }
  };

  const inputClass =
    'mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm text-ink focus:border-forest focus:bg-white focus:outline-none';
  const labelClass = 'block text-xs font-semibold uppercase tracking-wider text-muted';

  if (step === 'verify') {
    return (
      <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-14 sm:px-6">
        <div className="rounded-3xl border border-forest/10 bg-white p-8 shadow-sm">
          <div className="flex flex-col items-center text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-full bg-forest text-cream">
              <Mail className="h-6 w-6" />
            </span>
            <h1 className="mt-4 font-display text-2xl font-semibold text-ink">
              Verify seller email
            </h1>
            <p className="mt-1.5 text-sm text-muted">
              Enter the 6-digit OTP sent to{' '}
              <span className="font-semibold text-ink">{registeredEmail}</span> to activate your
              seller account for admin review.
            </p>
          </div>

          {infoMessage && (
            <div className="mt-5 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
              <span>{infoMessage}</span>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleVerifySubmit} className="mt-6 space-y-5">
            <div>
              <div className="flex items-center justify-between">
                <label htmlFor="seller-verify-otp" className={labelClass}>
                  6-Digit OTP
                </label>
                <span
                  className={`text-xs font-medium ${
                    expirySeconds === 0 ? 'text-red-600' : 'text-forest'
                  }`}
                >
                  {expirySeconds > 0
                    ? `Expires in ${formatCountdown(expirySeconds)}`
                    : 'OTP expired'}
                </span>
              </div>
              <input
                id="seller-verify-otp"
                type="text"
                inputMode="numeric"
                maxLength={6}
                required
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                placeholder="000000"
                className="mt-2 w-full rounded-xl border border-forest/20 bg-cream/40 px-4 py-3 text-center font-mono text-2xl font-semibold tracking-[0.45em] text-ink focus:border-forest focus:bg-white focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={submitting || expirySeconds === 0}
              className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-forest py-3 text-sm font-semibold text-cream transition hover:bg-forest-dark disabled:opacity-60"
            >
              <ShieldCheck className="h-4 w-4" />
              {submitting ? 'Verifying...' : 'Verify & Open Seller Hub'}
            </button>
          </form>

          <div className="mt-6 flex flex-col items-center gap-2 border-t border-forest/10 pt-5 text-center">
            <button
              type="button"
              onClick={handleResendOtp}
              disabled={resendCooldown > 0 || resending}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-forest hover:underline disabled:cursor-not-allowed disabled:text-muted disabled:no-underline"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${resending ? 'animate-spin' : ''}`} />
              {resending
                ? 'Sending...'
                : resendCooldown > 0
                  ? `Resend OTP in ${resendCooldown}s`
                  : 'Resend OTP'}
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
      <div className="rounded-3xl border border-forest/10 bg-white p-8 shadow-sm">
        <div className="flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-forest text-cream">
            <Store className="h-6 w-6" />
          </span>
          <h1 className="mt-4 font-display text-3xl font-semibold text-ink">
            Partner with GreenNest
          </h1>
          <p className="mt-1.5 max-w-lg text-sm text-muted">
            Open your botanical store on GreenNest. Once you verify your email, our admin team will
            review and approve your nursery so you can start listing plants.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-6 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleRegisterSubmit} className="mt-7 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="seller-name" className={labelClass}>
                Seller Full Name *
              </label>
              <input
                id="seller-name"
                type="text"
                required
                value={form.seller_name}
                onChange={handleFieldChange('seller_name')}
                placeholder="e.g. Aarav Mehta"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="seller-username" className={labelClass}>
                Username *
              </label>
              <input
                id="seller-username"
                type="text"
                required
                value={form.username}
                onChange={handleFieldChange('username')}
                placeholder="e.g. leafhaven_nursery"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="seller-email" className={labelClass}>
                Email *
              </label>
              <input
                id="seller-email"
                type="email"
                required
                value={form.email}
                onChange={handleFieldChange('email')}
                placeholder="nursery@example.com"
                className={inputClass}
              />
            </div>

            <div>
              <PhoneNumberInput
                label="Phone Number"
                id="seller-phone"
                name="phone_number"
                required
                value={form.phone_number}
                onChange={(digits) => setForm((prev) => ({ ...prev, phone_number: digits }))}
                placeholder="9876543210"
                labelClassName={labelClass}
                className="mt-1.5"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="seller-password" className={labelClass}>
                Password (min 8 characters) *
              </label>
              <input
                id="seller-password"
                type="password"
                required
                minLength={8}
                value={form.password}
                onChange={handleFieldChange('password')}
                className={inputClass}
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="seller-business-name" className={labelClass}>
                Business / Store Name *
              </label>
              <input
                id="seller-business-name"
                type="text"
                required
                value={form.business_name}
                onChange={handleFieldChange('business_name')}
                placeholder="e.g. LeafHaven Botanicals"
                className={inputClass}
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="seller-business-desc" className={labelClass}>
                Business Description
              </label>
              <textarea
                id="seller-business-desc"
                rows={3}
                value={form.business_description}
                onChange={handleFieldChange('business_description')}
                placeholder="Tell customers about your nursery specialties, sustainable potting, and plant care..."
                className={inputClass}
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="seller-business-addr" className={labelClass}>
                Business / Nursery Address *
              </label>
              <textarea
                id="seller-business-addr"
                rows={2}
                required
                value={form.business_address}
                onChange={handleFieldChange('business_address')}
                placeholder="Street, locality, landmark"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="seller-city" className={labelClass}>
                City *
              </label>
              <input
                id="seller-city"
                type="text"
                required
                value={form.city}
                onChange={handleFieldChange('city')}
                placeholder="e.g. Bengaluru"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="seller-state" className={labelClass}>
                State *
              </label>
              <input
                id="seller-state"
                type="text"
                required
                value={form.state}
                onChange={handleFieldChange('state')}
                placeholder="e.g. Karnataka"
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="seller-pincode" className={labelClass}>
                PIN Code *
              </label>
              <input
                id="seller-pincode"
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
                <PhoneNumberInput
                  label="Store Support Phone (optional)"
                  id="seller-biz-phone"
                  name="business_phone"
                  required={false}
                  value={form.business_phone}
                  onChange={(digits) => setForm((prev) => ({ ...prev, business_phone: digits }))}
                  placeholder="9876543210"
                  labelClassName={labelClass}
                  className="mt-1.5"
                />
              </div>

            <div className="sm:col-span-2">
              <label htmlFor="seller-biz-email" className={labelClass}>
                Store Contact Email (optional)
              </label>
              <input
                id="seller-biz-email"
                type="email"
                value={form.business_email}
                onChange={handleFieldChange('business_email')}
                placeholder="Defaults to account email"
                className={inputClass}
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-full bg-forest py-3.5 text-sm font-semibold text-cream shadow-xs transition hover:bg-forest-dark disabled:opacity-60"
          >
            {submitting ? 'Submitting application...' : 'Apply as Seller & Send OTP'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          Already registered as a seller?{' '}
          <Link to="/login" className="font-semibold text-forest hover:underline">
            Sign in to Seller Hub
          </Link>
        </p>
      </div>
    </div>
  );
}
