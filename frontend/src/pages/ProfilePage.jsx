import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, MapPin, Package, ShoppingBag, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { parseApiError, validateMobileNumber } from '../utils/formatters';

export default function ProfilePage() {
  const { user, updateProfile, logout } = useAuth();
  const [form, setForm] = useState({
    email: user?.email || '',
    phone_number: user?.phone_number || '',
  });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setForm({
      email: user?.email || '',
      phone_number: user?.phone_number || '',
    });
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage('');
    setError('');

    const phoneCheck = validateMobileNumber(form.phone_number);
    if (!phoneCheck.valid) {
      setError(phoneCheck.error);
      return;
    }

    setSaving(true);
    try {
      await updateProfile({
        email: form.email.trim(),
        phone_number: phoneCheck.normalized,
      });
      setMessage('Profile updated successfully.');
    } catch (err) {
      setError(parseApiError(err, 'Could not update profile.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-forest/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Account</p>
          <h1 className="mt-1 font-display text-3xl font-semibold text-ink">
            Hello, {user?.username}
          </h1>
        </div>
        <button
          type="button"
          onClick={logout}
          className="rounded-full border border-forest/20 bg-white px-5 py-2 text-sm font-medium text-ink hover:border-terracotta hover:text-terracotta-dark"
        >
          Sign Out
        </button>
      </div>

      <div className="mt-8 grid gap-8 md:grid-cols-12">
        <div className="rounded-2xl border border-forest/10 bg-white p-6 shadow-sm md:col-span-7">
          <div className="flex items-center gap-2 text-forest">
            <User className="h-5 w-5" />
            <h2 className="font-display text-xl font-semibold text-ink">Profile Details</h2>
          </div>

          {!validateMobileNumber(user?.phone_number || '').valid && (
            <div role="alert" className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              Your account does not have a valid mobile number yet. Please add a valid mobile number to complete your profile and place orders.
            </div>
          )}

          {message && (
            <div className="mt-4 rounded-xl bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
              {message}
            </div>
          )}
          {error && (
            <div role="alert" className="mt-4 rounded-xl bg-red-50 px-4 py-2.5 text-sm text-red-700">{error}</div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                Username
              </label>
              <input
                type="text"
                disabled
                value={user?.username || ''}
                className="mt-1.5 w-full cursor-not-allowed rounded-xl border border-forest/10 bg-cream px-4 py-2.5 text-sm text-muted"
              />
            </div>

            <div>
              <label htmlFor="profile-email" className="block text-xs font-semibold uppercase tracking-wider text-muted">
                Email
              </label>
              <input
                id="profile-email"
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="mt-1.5 w-full rounded-xl border border-forest/15 bg-white px-4 py-2.5 text-sm focus:border-forest focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="profile-phone" className="block text-xs font-semibold uppercase tracking-wider text-muted">
                Mobile Number *
              </label>
              <input
                id="profile-phone"
                type="tel"
                required
                maxLength={20}
                placeholder="+91 9876543210"
                value={form.phone_number}
                onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                className="mt-1.5 w-full rounded-xl border border-forest/15 bg-white px-4 py-2.5 text-sm focus:border-forest focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={saving}
              className="rounded-full bg-forest px-6 py-2.5 text-sm font-semibold text-cream transition hover:bg-forest-dark disabled:opacity-60"
            >
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </form>
        </div>

        <div className="space-y-4 md:col-span-5">
          <Link
            to="/cart"
            className="flex items-center gap-3 rounded-2xl border border-forest/10 bg-white p-5 transition hover:border-forest/30"
          >
            <ShoppingBag className="h-5 w-5 text-forest" />
            <div>
              <p className="font-semibold text-ink">Shopping Cart</p>
              <p className="text-xs text-muted">Review items ready for checkout</p>
            </div>
          </Link>

          <Link
            to="/wishlist"
            className="flex items-center gap-3 rounded-2xl border border-forest/10 bg-white p-5 transition hover:border-forest/30"
          >
            <Heart className="h-5 w-5 text-terracotta" />
            <div>
              <p className="font-semibold text-ink">Saved Wishlist</p>
              <p className="text-xs text-muted">View plants you saved for later</p>
            </div>
          </Link>

          <Link
            to="/orders"
            className="flex items-center gap-3 rounded-2xl border border-forest/10 bg-white p-5 transition hover:border-forest/30"
          >
            <Package className="h-5 w-5 text-forest" />
            <div>
              <p className="font-semibold text-ink">My Orders</p>
              <p className="text-xs text-muted">Track shipments &amp; order history</p>
            </div>
          </Link>

          <Link
            to="/addresses"
            className="flex items-center gap-3 rounded-2xl border border-forest/10 bg-white p-5 transition hover:border-forest/30"
          >
            <MapPin className="h-5 w-5 text-forest" />
            <div>
              <p className="font-semibold text-ink">Delivery Addresses</p>
              <p className="text-xs text-muted">Pin locations on the map &amp; manage saved addresses</p>
            </div>
          </Link>
        </div>
      </div>
    </div>
  );
}
