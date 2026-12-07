import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, Leaf, Mail, RefreshCw, ShieldCheck } from 'lucide-react';
import { authService } from '../api/authService';
import { useAuth } from '../context/AuthContext';
import { parseApiError, validateMobileNumber } from '../utils/formatters';

function formatCountdown(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function RegisterPage() {
  const { register, login } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState('register'); // 'register' | 'verify'
  const [form, setForm] = useState({
    username: '',
    email: '',
    phone_number: '',
    password: '',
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

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMessage('');

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(form.email.trim())) {
      setError('Please enter a valid email address.');
      return;
    }

    const phoneCheck = validateMobileNumber(form.phone_number);
    if (!phoneCheck.valid) {
      setError(phoneCheck.error);
      return;
    }

    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    setSubmitting(true);
    try {
      const data = await register({
        ...form,
        email: form.email.trim(),
        username: form.username.trim(),
        phone_number: phoneCheck.normalized,
      });
      setRegisteredEmail(data.email || form.email.trim().toLowerCase());
      setExpirySeconds(data.expires_in_seconds ?? 300);
      setResendCooldown(data.resend_cooldown_seconds ?? 60);
      setOtp('');
      setInfoMessage(data.message || 'Verification code sent to your email.');
      setStep('verify');
    } catch (err) {
      setError(parseApiError(err, 'Registration failed. Please check your details.'));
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
      navigate('/', { replace: true });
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
      setInfoMessage(data.message || 'A new verification code has been sent.');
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

  if (step === 'verify') {
    return (
      <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-14 sm:px-6">
        <div className="rounded-3xl border border-forest/10 bg-white p-8 shadow-sm">
          <div className="flex flex-col items-center text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-full bg-forest text-cream">
              <Mail className="h-6 w-6" />
            </span>
            <h1 className="mt-4 font-display text-2xl font-semibold text-ink">
              Verify your email
            </h1>
            <p className="mt-1.5 text-sm text-muted">
              We sent a 6-digit verification code to{' '}
              <span className="font-semibold text-ink">{registeredEmail}</span>.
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
                <label
                  htmlFor="verify-otp"
                  className="block text-xs font-semibold uppercase tracking-wider text-muted"
                >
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
                id="verify-otp"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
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
              className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-forest py-3 text-sm font-semibold text-cream transition hover:bg-forest-dark disabled:cursor-not-allowed disabled:opacity-60"
            >
              <ShieldCheck className="h-4 w-4" />
              {submitting ? 'Verifying...' : 'Verify & Activate Account'}
            </button>
          </form>

          <div className="mt-6 flex flex-col items-center gap-2 border-t border-forest/10 pt-5 text-center">
            <p className="text-xs text-muted">Didn&apos;t receive the email?</p>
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
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-14 sm:px-6">
      <div className="rounded-3xl border border-forest/10 bg-white p-8 shadow-sm">
        <div className="flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-forest text-cream">
            <Leaf className="h-6 w-6" />
          </span>
          <h1 className="mt-4 font-display text-2xl font-semibold text-ink">Create your account</h1>
          <p className="mt-1 text-sm text-muted">
            Join GreenNest for effortless plant shopping. We&apos;ll verify your email with a 6-digit code.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleRegisterSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="reg-username" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Username
            </label>
            <input
              id="reg-username"
              type="text"
              required
              autoComplete="username"
              value={form.username}
              onChange={(e) => setForm({ ...form, username: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Email
            </label>
            <input
              id="reg-email"
              type="email"
              required
              autoComplete="email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="reg-phone" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Mobile Number *
            </label>
            <input
              id="reg-phone"
              type="tel"
              required
              maxLength={20}
              autoComplete="tel"
              placeholder="+91 9876543210"
              value={form.phone_number}
              onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Password (min 8 characters)
            </label>
            <input
              id="reg-password"
              type="password"
              required
              minLength={8}
              autoComplete="new-password"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-full bg-forest py-3 text-sm font-semibold text-cream transition hover:bg-forest-dark disabled:opacity-60"
          >
            {submitting ? 'Creating account...' : 'Continue & Send OTP'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-forest hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
