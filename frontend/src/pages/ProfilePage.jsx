import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Clock,
  Heart,
  MapPin,
  Package,
  ShieldAlert,
  ShoppingBag,
  Store,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Input from '../components/common/Input';
import PhoneNumberInput from '../components/common/PhoneNumberInput';
import {
  extractIndianMobileDigits,
  parseApiError,
  validateIndianMobileNumber,
} from '../utils/formatters';

const SELLER_STATUS_META = {
  PENDING: {
    label: 'Pending approval',
    tone: 'border-amber-200/80 bg-amber-50/70 text-amber-900',
    icon: Clock,
  },
  APPROVED: {
    label: 'Approved',
    tone: 'border-emerald-200/80 bg-emerald-50/70 text-emerald-900',
    icon: CheckCircle2,
  },
  REJECTED: {
    label: 'Rejected',
    tone: 'border-red-200/80 bg-red-50/70 text-red-800',
    icon: XCircle,
  },
  SUSPENDED: {
    label: 'Suspended',
    tone: 'border-stone-200 bg-stone-50 text-stone-800',
    icon: ShieldAlert,
  },
};

export default function ProfilePage() {
  const { user, updateProfile, logout } = useAuth();
  const [form, setForm] = useState({
    email: user?.email || '',
    phone_number: extractIndianMobileDigits(user?.phone_number || ''),
  });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setForm({
      email: user?.email || '',
      phone_number: extractIndianMobileDigits(user?.phone_number || ''),
    });
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage('');
    setError('');

    const phoneCheck = validateIndianMobileNumber(form.phone_number);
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
      setMessage('Profile details saved.');
    } catch (err) {
      setError(parseApiError(err, 'Could not update profile.'));
    } finally {
      setSaving(false);
    }
  };

  const sellerStatusMeta =
    user?.role === 'SELLER' && user?.seller_status
      ? SELLER_STATUS_META[user.seller_status]
      : null;
  const SellerStatusIcon = sellerStatusMeta?.icon;

  const shortcutClass =
    'group flex items-center gap-4 px-5 py-4 transition-colors hover:bg-[#F5F0E5]/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#123D25]/15';
  const shortcutIconWrapClass =
    'flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#F5F0E5] text-[#78966A] transition-colors group-hover:bg-[#EAE3D3] group-hover:text-[#123D25]';
  const shortcutIconClass = 'h-[18px] w-[18px]';

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <header className="border-b border-[#252B23]/10 pb-7">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#77736A]">
              My Account
            </p>
            <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-[#252B23] sm:text-[2rem]">
              Hello, {user?.username}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-[#77736A]">
              Manage your personal details and keep your GreenNest shopping experience seamless.
            </p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center rounded-full border border-[#252B23]/15 bg-white px-5 py-2.5 text-sm font-medium text-[#252B23] transition-colors hover:border-[#123D25]/35 hover:text-[#123D25] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/15"
          >
            Sign out
          </button>
        </div>
      </header>

      <div className="mt-8 grid gap-6 lg:grid-cols-12 lg:gap-8">
        <section className="rounded-2xl border border-[#252B23]/10 bg-white p-6 sm:p-7 lg:col-span-7">
          <div className="border-b border-[#252B23]/8 pb-5">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
              Personal information
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-[#252B23]">
              Profile details
            </h2>
            <p className="mt-1.5 text-sm text-[#77736A]">
              Your contact information is used for order updates and delivery coordination.
            </p>
          </div>

          {!validateIndianMobileNumber(user?.phone_number || '').valid && (
            <div
              role="status"
              className="mt-5 rounded-xl border border-amber-200/80 bg-amber-50/70 px-4 py-3 text-sm leading-relaxed text-amber-900"
            >
              Add a valid mobile number to complete your profile and place orders smoothly.
            </div>
          )}

          {message && (
            <div
              role="status"
              className="mt-5 rounded-xl border border-emerald-200/80 bg-emerald-50/70 px-4 py-3 text-sm text-emerald-800"
            >
              {message}
            </div>
          )}
          {error && (
            <div
              role="alert"
              className="mt-5 rounded-xl border border-red-200/80 bg-red-50/70 px-4 py-3 text-sm text-red-700"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-5">
            <Input
              label="Username"
              id="profile-username"
              type="text"
              disabled
              value={user?.username || ''}
              helperText="Your username is used to identify your account."
              className="cursor-not-allowed bg-[#F5F0E5]/60"
            />
            <Input
              label="Email address"
              id="profile-email"
              type="email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              autoComplete="email"
              placeholder="you@example.com"
            />
            <PhoneNumberInput
              label="Mobile number"
              id="profile-phone"
              required
              value={form.phone_number}
              onChange={(digits) => setForm({ ...form, phone_number: digits })}
              placeholder="9876543210"
              helperText="Enter your 10-digit mobile number for order and delivery updates."
            />

            <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#252B23]/8 pt-5">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center justify-center rounded-full bg-[#123D25] px-6 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1B472A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {saving ? 'Saving changes...' : 'Save changes'}
              </button>
            </div>
          </form>
        </section>

        <div className="space-y-6 lg:col-span-5">
          <section className="rounded-2xl border border-[#252B23]/10 bg-white p-6">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
              Account overview
            </p>
            <dl className="mt-4 space-y-3 text-sm">
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-[#77736A]">Signed in as</dt>
                <dd className="font-medium text-[#252B23]">{user?.username}</dd>
              </div>
              <div className="flex items-baseline justify-between gap-4">
                <dt className="text-[#77736A]">Account type</dt>
                <dd className="font-medium text-[#252B23]">
                  {user?.role === 'SELLER' ? 'Seller' : user?.role === 'ADMIN' || user?.is_admin ? 'Admin' : 'Customer'}
                </dd>
              </div>
            </dl>
          </section>

          {sellerStatusMeta && SellerStatusIcon && (
            <Link
              to="/seller/dashboard"
              className={`flex items-start gap-3 rounded-2xl border p-5 transition-colors hover:brightness-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/15 ${sellerStatusMeta.tone}`}
            >
              <SellerStatusIcon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <p className="text-sm font-semibold">Seller application: {sellerStatusMeta.label}</p>
                <p className="mt-1 text-xs leading-relaxed opacity-90">
                  {user?.business_name ? `${user.business_name} — ` : ''}
                  Open Seller Hub to review your store details and application status.
                </p>
              </div>
            </Link>
          )}

          <section>
            <div className="px-1">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
                Quick links
              </p>
              <p className="mt-1 text-sm text-[#77736A]">Shortcuts to your shopping activity.</p>
            </div>
            <nav
              aria-label="Account shortcuts"
              className="mt-4 divide-y divide-[#252B23]/8 overflow-hidden rounded-2xl border border-[#252B23]/10 bg-white"
            >
              {user?.role === 'CUSTOMER' && (
                <Link to="/seller/register" className={shortcutClass}>
                  <span className={shortcutIconWrapClass}>
                    <Store className={shortcutIconClass} aria-hidden="true" />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold text-[#252B23]">Become a seller</span>
                    <span className="block text-xs text-[#77736A]">Apply to open your nursery store.</span>
                  </span>
                </Link>
              )}

              <Link to="/cart" className={shortcutClass}>
                <span className={shortcutIconWrapClass}>
                  <ShoppingBag className={shortcutIconClass} aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-[#252B23]">Shopping cart</span>
                  <span className="block text-xs text-[#77736A]">Review items ready for checkout.</span>
                </span>
              </Link>

              <Link to="/wishlist" className={shortcutClass}>
                <span className={shortcutIconWrapClass}>
                  <Heart className={shortcutIconClass} aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-[#252B23]">Saved wishlist</span>
                  <span className="block text-xs text-[#77736A]">Plants you have saved for later.</span>
                </span>
              </Link>

              <Link to="/orders" className={shortcutClass}>
                <span className={shortcutIconWrapClass}>
                  <Package className={shortcutIconClass} aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-[#252B23]">My orders</span>
                  <span className="block text-xs text-[#77736A]">Track deliveries and order history.</span>
                </span>
              </Link>

              <Link to="/addresses" className={shortcutClass}>
                <span className={shortcutIconWrapClass}>
                  <MapPin className={shortcutIconClass} aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-[#252B23]">Delivery addresses</span>
                  <span className="block text-xs text-[#77736A]">Manage where your plants are delivered.</span>
                </span>
              </Link>
            </nav>
          </section>
        </div>
      </div>
    </div>
  );
}
