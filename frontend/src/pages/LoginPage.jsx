import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { CheckCircle2, Leaf } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { parseApiError } from '../utils/formatters';
import { canAccessPath, getDashboardPath } from '../utils/userRoles';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || '/';
  const verifiedMessage = location.state?.verifiedMessage || '';

  const [form, setForm] = useState({ username: '', password: '' });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [unverifiedEmail, setUnverifiedEmail] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setUnverifiedEmail('');
    setSubmitting(true);
    try {
      const profile = await login(form);
      const requestedPath = location.state?.from?.pathname;
      if (requestedPath && canAccessPath(profile, requestedPath)) {
        navigate(redirectTo, { replace: true });
      } else {
        navigate(getDashboardPath(profile), { replace: true });
      }
    } catch (err) {
      const data = err?.response?.data;
      if (data?.code === 'email_not_verified' && data?.email) {
        setUnverifiedEmail(data.email);
      }
      setError(parseApiError(err, 'Invalid username or password.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-16 sm:px-6">
      <div className="rounded-3xl border border-forest/10 bg-white p-8 shadow-sm">
        <div className="flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-forest text-cream">
            <Leaf className="h-6 w-6" />
          </span>
          <h1 className="mt-4 font-display text-2xl font-semibold text-ink">Welcome back</h1>
          <p className="mt-1 text-sm text-muted">Sign in to manage your plants, cart, and addresses.</p>
        </div>

        {verifiedMessage && (
          <div className="mt-5 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
            <span>{verifiedMessage}</span>
          </div>
        )}

                {error && (
          <div
            role="alert"
            className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            <p>{error}</p>
            {unverifiedEmail && (
              <Link
                to={`/verify-email?email=${encodeURIComponent(unverifiedEmail)}`}
                className="mt-2 inline-block font-semibold text-forest underline"
              >
                Verify {unverifiedEmail} now
              </Link>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="login-username" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Username or Email
            </label>
            <input
              id="login-username"
              type="text"
              required
              autoComplete="username"
              value={form.username}
              onChange={(e) => setForm({ ...form, username: e.target.value })}
              placeholder="e.g. yourname or you@example.com"
              className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/40 px-4 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="login-password" className="block text-xs font-semibold uppercase tracking-wider text-muted">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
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
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-muted">
          New to GreenNest?{' '}
          <Link to="/register" className="font-semibold text-forest hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
