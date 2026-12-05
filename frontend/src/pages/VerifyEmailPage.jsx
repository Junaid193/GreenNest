import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Mail, RefreshCw, ShieldCheck } from 'lucide-react';
import { authService } from '../api/authService';
import { parseApiError } from '../utils/formatters';

function formatCountdown(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export default function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [email, setEmail] = useState(searchParams.get('email') || '');
  const [otp, setOtp] = useState('');
  const [expirySeconds, setExpirySeconds] = useState(300);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [error, setError] = useState('');
  const [infoMessage, setInfoMessage] = useState('');

  useEffect(() => {
    const timer = setInterval(() => {
      setExpirySeconds((prev) => (prev > 0 ? prev - 1 : 0));
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const handleVerify = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMessage('');

    if (!email.trim()) {
      setError('Please enter your registered email address.');
      return;
    }
    if (!/^\d{6}$/.test(otp.trim())) {
      setError('Please enter a valid 6-digit numeric OTP.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await authService.verifyEmail({
        email: email.trim(),
        otp: otp.trim(),
      });
      navigate('/login', {
        replace: true,
        state: {
          verifiedMessage:
            res.message || 'Email verified successfully. You can now sign in.',
        },
      });
    } catch (err) {
      setError(parseApiError(err, 'Verification failed. Please check your code.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    if (!email.trim()) {
      setError('Enter your registered email address first.');
      return;
    }
    if (resendCooldown > 0 || resending) return;

    setError('');
    setInfoMessage('');
    setResending(true);
    try {
      const data = await authService.resendOtp({ email: email.trim() });
      setExpirySeconds(data.expires_in_seconds ?? 300);
      setResendCooldown(data.resend_cooldown_seconds ?? 60);
      setOtp('');
      setInfoMessage(data.message || 'A new 6-digit OTP has been sent to your email.');
    } catch (err) {
      const retryAfter = err?.response?.data?.retry_after;
      if (retryAfter) {
        setResendCooldown(Number(retryAfter));
      }
      setError(parseApiError(err, 'Could not resend OTP.'));
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-14 sm:px-6">
      <div className="rounded-3xl border border-forest/10 bg-white p-8 shadow-sm">
        <div className="flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-forest text-cream">
            <Mail className="h-6 w-6" />
          </span>
          <h1 className="mt-4 font-display text-2xl font-semibold text-ink">Verify your email</h1>
          <p className="mt-1 text-sm text-muted">
            Enter the 6-digit verification code sent to your registered email address.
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

        <form onSubmit={handleVerify} className="mt-6 space-y-4">
          <div>
            <label htmlFor="standalone-email" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Registered Email
            </label>
            <input
              id="standalone-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label htmlFor="standalone-otp" className="block text-xs font-semibold uppercase tracking-wider text-muted">
                6-Digit OTP
              </label>
              <span className="text-xs font-medium text-forest">
                {expirySeconds > 0 ? `Expires in ${formatCountdown(expirySeconds)}` : 'Code expired'}
              </span>
            </div>
            <input
              id="standalone-otp"
              type="text"
              inputMode="numeric"
              maxLength={6}
              required
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
              placeholder="000000"
              className="mt-1.5 w-full rounded-xl border border-forest/20 bg-cream/40 px-4 py-3 text-center font-mono text-2xl font-semibold tracking-[0.45em] text-ink focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex w-full items-center justify-center gap-2 rounded-full bg-forest py-3 text-sm font-semibold text-cream transition hover:bg-forest-dark disabled:opacity-60"
          >
            <ShieldCheck className="h-4 w-4" />
            {submitting ? 'Verifying...' : 'Verify Email'}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-between border-t border-forest/10 pt-5 text-sm">
          <button
            type="button"
            onClick={handleResend}
            disabled={resendCooldown > 0 || resending}
            className="inline-flex items-center gap-1.5 font-semibold text-forest hover:underline disabled:cursor-not-allowed disabled:text-muted disabled:no-underline"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${resending ? 'animate-spin' : ''}`} />
            {resending
              ? 'Sending...'
              : resendCooldown > 0
                ? `Resend in ${resendCooldown}s`
                : 'Resend OTP'}
          </button>
          <Link to="/login" className="text-muted hover:text-forest hover:underline">
            Back to Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
