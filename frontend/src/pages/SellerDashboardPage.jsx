import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  BarChart3,
  Bell,
  Boxes,
  CheckCircle2,
  Clock,
  Copy,
  CreditCard,
  Edit3,
  ExternalLink,
  Image as ImageIcon,
  MessageSquare,
  Package,
  Plus,
  RefreshCcw,
  Send,
  Settings,
  ShoppingBag,
  Sprout,
  Store,
  Trash2,
  Upload,
} from 'lucide-react';
import { catalogService } from '../api/catalogService';
import { sellerService } from '../api/sellerService';
import SellerProductForm from '../components/seller/SellerProductForm';
import LoadingSpinner from '../components/common/LoadingSpinner';
import PlantImage from '../components/common/PlantImage';
import PhoneNumberInput from '../components/common/PhoneNumberInput';
import { extractIndianMobileDigits, formatPrice, getPrimaryImage, parseApiError, validateIndianMobileNumber } from '../utils/formatters';
import {
  countUnreadNotices,
  formatNoticeDate,
  normalizeSellerNotices,
  noticeTypeClasses,
  noticeTypeLabel,
} from '../utils/sellerNotifications';
import {
  formatSellerReviewDate as formatReviewDate,
  getNoticeDisplayState,
  getNoticeSummary,
  getSellerApprovalCopy,
  getVisibleSellerTabIds,
} from '../utils/sellerDashboard';

function StatusBadge({ status }) {
  const styles = {
    APPROVED: 'bg-emerald-100 text-emerald-900',
    PENDING: 'bg-amber-100 text-amber-900',
    DRAFT: 'bg-sky-100 text-sky-900',
    REJECTED: 'bg-red-100 text-red-800',
    INACTIVE: 'bg-stone-200 text-stone-800',
    SUSPENDED: 'bg-stone-200 text-stone-800',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
        styles[status] || 'bg-cream-dark text-ink'
      }`}
    >
      {status}
    </span>
  );
}

const SIDEBAR_SECTIONS = [
  { id: 'overview', label: 'Overview', icon: Sprout },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'store', label: 'My Store', icon: Store },
  { id: 'add-product', label: 'Add Product', icon: Plus },
  { id: 'products', label: 'My Products', icon: Package },
  { id: 'images', label: 'Product Images', icon: ImageIcon },
  { id: 'inventory', label: 'Inventory Management', icon: Boxes },
  { id: 'orders', label: 'Orders', icon: ShoppingBag },
  { id: 'payments', label: 'Payments', icon: CreditCard },
  { id: 'analytics', label: 'Sales Analytics', icon: BarChart3 },
  { id: 'reviews', label: 'Customer Reviews', icon: MessageSquare },
  { id: 'settings', label: 'Profile & Settings', icon: Settings },
];

export default function SellerDashboardPage() {
  const [activeTab, setActiveTab] = useState('overview');
  const [dashboard, setDashboard] = useState(null);
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [orders, setOrders] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [reviews, setReviews] = useState({ product_reviews: [], store_reviews: [] });
  const [notices, setNotices] = useState([]);
  const [noticesLoading, setNoticesLoading] = useState(false);
  const [noticesError, setNoticesError] = useState('');
  const [noticeActionId, setNoticeActionId] = useState(null);
  const [trackingDraft, setTrackingDraft] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');

  const [editingProduct, setEditingProduct] = useState(null);
  const [selectedImageProductId, setSelectedImageProductId] = useState('');
  const [uploadingLogo, setUploadingLogo] = useState(false);

  const [profileForm, setProfileForm] = useState({
    seller_name: '',
    phone_number: '',
    business_name: '',
    business_description: '',
    business_address: '',
    city: '',
    state: '',
    pincode: '',
    business_email: '',
    business_phone: '',
  });
  const [savingProfile, setSavingProfile] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [dashData, prodRes, catRes, ordRes, anaRes, revRes] = await Promise.all([
        sellerService.getDashboard(),
        sellerService.getProducts(),
        catalogService.getCategories(),
        sellerService.getOrders(),
        sellerService.getAnalytics(),
        sellerService.getReviews(),
      ]);
      setDashboard(dashData);
      setProducts(prodRes.items);
      setCategories(catRes.items);
      setOrders(ordRes.items);
      setAnalytics(anaRes);
      setReviews(revRes);
      if (prodRes.items.length > 0 && !selectedImageProductId) {
        setSelectedImageProductId(String(prodRes.items[0].id));
      }

      const p = dashData.profile;
      setProfileForm({
        seller_name: p.seller_name || '',
        phone_number: extractIndianMobileDigits(p.phone_number || ''),
        business_name: p.business_name || '',
        business_description: p.business_description || '',
        business_address: p.business_address || '',
        city: p.city || '',
        state: p.state || '',
        pincode: p.pincode || '',
        business_email: p.business_email || '',
        business_phone: extractIndianMobileDigits(p.business_phone || ''),
      });
    } catch (err) {
      setError(parseApiError(err, 'Could not load Seller Dashboard.'));
    } finally {
      setLoading(false);
    }
  }, [selectedImageProductId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const loadNotices = useCallback(async () => {
    setNoticesLoading(true);
    setNoticesError('');
    try {
      const res = await sellerService.getNotices();
      setNotices(normalizeSellerNotices(res.items));
    } catch (err) {
      setNoticesError(parseApiError(err, 'Could not load notifications.'));
    } finally {
      setNoticesLoading(false);
    }
  }, []);

  useEffect(() => {
    loadNotices();
  }, [loadNotices]);

  const profile = dashboard?.profile;
  const stats = dashboard?.stats;
  const isApproved = profile?.approval_status === 'APPROVED';
  const unreadNoticeCount = countUnreadNotices(notices);
  const visibleSectionIds = getVisibleSellerTabIds(profile);
  const visibleSections = SIDEBAR_SECTIONS.filter((section) =>
    visibleSectionIds.includes(section.id)
  );
  const approvalCopy = getSellerApprovalCopy(profile);
  const noticeSummary = getNoticeSummary(notices);
  const noticeState = getNoticeDisplayState({
    notices,
    loading: noticesLoading,
    error: noticesError,
  });

  useEffect(() => {
    if (!isApproved && !visibleSectionIds.includes(activeTab)) {
      setActiveTab('overview');
    }
  }, [isApproved, visibleSectionIds, activeTab]);

  const handleQuickStock = async (product, nextQty) => {
    if (nextQty < 0) return;
    setError('');
    try {
      await sellerService.updateProduct(product.id, { stock_quantity: nextQty });
      await loadAll();
      setBanner(`Updated stock for "${product.name}" to ${nextQty}.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not update stock.'));
    }
  };

  const handleToggleActive = async (product) => {
    setError('');
    try {
      await sellerService.updateProduct(product.id, { is_active: !product.is_active });
      await loadAll();
      setBanner(`"${product.name}" ${product.is_active ? 'deactivated' : 'activated'}.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not toggle listing status.'));
    }
  };

  const handleDuplicateProduct = async (product) => {
    setError('');
    try {
      await sellerService.duplicateProduct(product.id);
      await loadAll();
      setBanner(`Duplicated "${product.name}" as a new Draft.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not duplicate product.'));
    }
  };

  const handleSubmitDraft = async (product) => {
    setError('');
    try {
      await sellerService.submitProduct(product.id);
      await loadAll();
      setBanner(`Submitted "${product.name}" for admin approval.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not submit product.'));
    }
  };

  const handleDeleteProduct = async (product) => {
    setError('');
    setBanner('');
    try {
      await sellerService.deleteProduct(product.id);
      await loadAll();
      setBanner(`Deleted "${product.name}".`);
    } catch (err) {
      setError(parseApiError(err, 'Could not delete product.'));
    }
  };

  const handleLogoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setBanner('');
    setUploadingLogo(true);
    try {
      await sellerService.uploadLogo(file);
      await loadAll();
      setBanner('Store logo updated.');
    } catch (err) {
      setError(parseApiError(err, 'Could not upload store logo.'));
    } finally {
      setUploadingLogo(false);
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    const phoneCheck = validateIndianMobileNumber(profileForm.phone_number);
    if (!phoneCheck.valid) {
      setError(phoneCheck.error);
      return;
    }
    setSavingProfile(true);
    setError('');
    setBanner('');
    try {
      const bizRaw = (profileForm.business_phone || '').trim();
      const bizPhoneCheck = bizRaw ? validateIndianMobileNumber(profileForm.business_phone) : { valid: true, normalized: '' };
      if (!bizPhoneCheck.valid) {
        setError(bizPhoneCheck.error);
        return;
      }
      await sellerService.updateProfile({
        ...profileForm,
        phone_number: phoneCheck.normalized,
        business_phone: bizPhoneCheck.normalized,
      });
      await loadAll();
      setBanner('Store details updated.');
    } catch (err) {
      setError(parseApiError(err, 'Could not update store details.'));
    } finally {
      setSavingProfile(false);
    }
  };

  const handleMarkNoticeRead = async (notice) => {
    setError('');
    setBanner('');
    setNoticesError('');
    setNoticeActionId(notice.id);
    try {
      await sellerService.markNoticeRead(notice.id);
      await loadNotices();
      setBanner(`Marked "${notice.title}" as read.`);
    } catch (err) {
      setNoticesError(parseApiError(err, 'Could not mark this notice as read.'));
    } finally {
      setNoticeActionId(null);
    }
  };

  const selectedImageProduct =
    products.find((p) => String(p.id) === String(selectedImageProductId)) || products[0] || null;

  if (loading && !dashboard) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading Seller Hub..." />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-forest/10 pb-6">
        <div className="flex items-center gap-4">
          <div className="flex h-14 w-14 items-center justify-center overflow-hidden rounded-2xl border border-forest/15 bg-white">
            {profile?.logo_url ? (
              <img src={profile.logo_url} alt={profile.business_name} className="h-full w-full object-cover" />
            ) : (
              <Store className="h-6 w-6 text-forest" />
            )}
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">
              Seller Dashboard
            </p>
            <h1 className="font-display text-3xl font-semibold text-ink">
              {profile?.business_name || 'Your Nursery Store'}
            </h1>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
              <StatusBadge status={profile?.approval_status} />
              <span>Owner: {profile?.seller_name}</span>
              {profile?.city && <span>â€¢ {profile.city}, {profile.state}</span>}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isApproved && profile?.business_slug && (
            <Link
              to={`/stores/${profile.business_slug}`}
              className="inline-flex items-center gap-2 rounded-full border border-forest/20 bg-white px-5 py-2.5 text-sm font-semibold text-forest transition hover:bg-cream"
            >
              <ExternalLink className="h-4 w-4" />
              View Public Store
            </Link>
          )}
          {isApproved && (
            <button
              type="button"
              onClick={() => {
                setEditingProduct(null);
                setActiveTab('add-product');
              }}
              className="inline-flex items-center gap-2 rounded-full bg-forest px-5 py-2.5 text-sm font-semibold text-cream shadow-xs transition hover:bg-forest-dark"
            >
              <Plus className="h-4 w-4" />
              Add Product
            </button>
          )}
        </div>
      </div>

      {/* Approval Status Banner */}
      {profile && !isApproved && (
        <div
          role="status"
          className="mt-6 flex items-start gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
        >
          <Clock className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
          <div>
            <p className="font-semibold">
              {profile.approval_status === 'PENDING' && 'Store Application Pending Admin Approval'}
              {profile.approval_status === 'REJECTED' && 'Store Application Rejected'}
              {profile.approval_status === 'SUSPENDED' && 'Store Account Suspended'}
            </p>
            <p className="mt-0.5 text-xs leading-relaxed">
              {profile.approval_status === 'PENDING'
                ? 'You can configure your store profile while our team reviews your application. Product publishing unlocks once approved.'
                : profile.rejection_reason || 'Please update your store details or contact support.'}
            </p>
          </div>
        </div>
      )}

      {banner && (
        <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
          <span>{banner}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-5 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        {/* Sidebar Navigation */}
        <aside className="lg:col-span-3">
          <nav className="flex flex-row gap-1.5 overflow-x-auto rounded-2xl border border-forest/10 bg-white p-2 lg:flex-col">
            {visibleSections.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => {
                  if (id === 'add-product') setEditingProduct(null);
                  setActiveTab(id);
                }}
                className={`flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-left text-sm font-medium transition ${
                  activeTab === id
                    ? 'bg-forest text-cream shadow-xs'
                    : 'text-ink/80 hover:bg-cream hover:text-forest'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
                {id === 'notifications' && unreadNoticeCount > 0 && (
                  <span className="ml-auto inline-flex min-w-6 items-center justify-center rounded-full bg-terracotta px-1.5 py-0.5 text-[10px] font-bold text-white">
                    {unreadNoticeCount}
                  </span>
                )}
              </button>
            ))}
          </nav>
        </aside>

        {/* Main Content */}
        <div className="lg:col-span-9">
          {/* 1. Overview */}
          {activeTab === 'overview' && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {[
                  { label: 'Total Products', value: stats?.total_products ?? 0 },
                  { label: 'Active Approved', value: stats?.active_products ?? 0 },
                  { label: 'Pending Approval', value: stats?.pending_products ?? 0 },
                  { label: 'Rejected Products', value: stats?.rejected_products ?? 0 },
                  { label: 'Total Orders', value: stats?.orders_count ?? 0 },
                  { label: 'Pending Orders', value: stats?.pending_orders ?? 0 },
                  { label: 'Completed Orders', value: stats?.completed_orders ?? 0 },
                  { label: 'Total Sales', value: formatPrice(stats?.total_sales ?? 0) },
                ].map((card) => (
                  <div key={card.label} className="rounded-2xl border border-forest/10 bg-white p-5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                      {card.label}
                    </p>
                    <p className="mt-2 font-display text-2xl font-semibold text-forest">
                      {card.value}
                    </p>
                  </div>
                ))}
              </div>

              {!isApproved && (
                <div
                  role="status"
                  className="rounded-2xl border border-amber-300 bg-amber-50 p-6 text-amber-950"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Clock className="h-5 w-5 text-amber-700" />
                    <h2 className="font-display text-xl font-semibold text-amber-950">
                      {approvalCopy.title}
                    </h2>
                    <StatusBadge status={profile?.approval_status} />
                  </div>
                  <p className="mt-2 text-sm leading-relaxed">
                    {approvalCopy.body}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-amber-900">
                    {formatReviewDate(profile?.created_at) && (
                      <span>Submitted: {formatReviewDate(profile.created_at)}</span>
                    )}
                    {formatReviewDate(profile?.reviewed_at) && (
                      <span>Last reviewed: {formatReviewDate(profile.reviewed_at)}</span>
                    )}
                  </div>
                  {profile?.rejection_reason && (
                    <p className="mt-3 rounded-xl border border-red-200 bg-white/70 px-3 py-2 text-sm text-red-800">
                      <strong>Admin note:</strong> {profile.rejection_reason}
                    </p>
                  )}
                  {profile?.approval_status === 'PENDING' && (
                    <p className="mt-3 text-xs text-amber-900">
                      You can update your store profile and logo now. Product creation, inventory,
                      orders, and analytics unlock automatically once an admin approves your store.
                    </p>
                  )}
                </div>
              )}

              <div className="rounded-2xl border border-forest/10 bg-white p-6">
                <h2 className="font-display text-xl font-semibold text-ink">
                  Available Stock &amp; Recent Activity
                </h2>
                <p className="mt-1 text-sm text-muted">
                  <strong>{stats?.total_stock_units ?? 0}</strong> total units across{' '}
                  <strong>{stats?.total_products ?? 0}</strong> listings â€¢{' '}
                  <strong>{stats?.low_stock_products ?? 0}</strong> low-stock alerts.
                </p>

                {dashboard?.recent_products?.length > 0 && (
                  <div className="mt-4 divide-y divide-forest/10">
                    {dashboard.recent_products.map((rp) => (
                      <div key={rp.id} className="flex items-center justify-between py-2.5 text-sm">
                        <span className="font-medium text-ink capitalize">{rp.name}</span>
                        <div className="flex items-center gap-3">
                          <span className="text-xs text-muted">Stock: {rp.stock_quantity}</span>
                          <StatusBadge status={rp.approval_status} />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 2. My Store & 11. Profile/Settings */}
          {(activeTab === 'store' || activeTab === 'settings') && (
            <div className="rounded-3xl border border-forest/10 bg-white p-6 shadow-xs sm:p-8">
              <h2 className="font-display text-2xl font-semibold text-ink">
                {activeTab === 'store' ? 'My Store Profile & Logo' : 'Seller Profile & Settings'}
              </h2>

              <div className="mt-5 flex flex-wrap items-center gap-5 rounded-2xl border border-forest/10 bg-cream/40 p-4">
                <div className="flex h-16 w-16 items-center justify-center overflow-hidden rounded-2xl border border-forest/15 bg-white">
                  {profile?.logo_url ? (
                    <img src={profile.logo_url} alt="Store Logo" className="h-full w-full object-cover" />
                  ) : (
                    <Store className="h-7 w-7 text-forest" />
                  )}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-semibold text-ink">Store Logo (Cloudinary)</p>
                  <p className="text-xs text-muted">JPG, PNG, or WEBP up to 5 MB</p>
                </div>
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-forest/25 bg-white px-4 py-2 text-xs font-semibold text-forest hover:bg-forest hover:text-cream">
                  <Upload className="h-3.5 w-3.5" />
                  {uploadingLogo ? 'Uploading...' : 'Upload Logo'}
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={handleLogoUpload} className="hidden" />
                </label>
              </div>

              <form onSubmit={handleSaveProfile} className="mt-6 space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Seller Full Name</label>
                    <input type="text" required value={profileForm.seller_name} onChange={(e) => setProfileForm({ ...profileForm, seller_name: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                  </div>
                  <div>
                    <PhoneNumberInput
                      label="Phone Number"
                      id="seller-profile-phone"
                      required
                      value={profileForm.phone_number}
                      onChange={(digits) => setProfileForm({ ...profileForm, phone_number: digits })}
                      placeholder="9876543210"
                      labelClassName="block text-xs font-semibold uppercase tracking-wider text-muted"
                      className="mt-1.5"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Business / Store Name</label>
                    <input type="text" required value={profileForm.business_name} onChange={(e) => setProfileForm({ ...profileForm, business_name: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Business Contact Email</label>
                    <input type="email" value={profileForm.business_email} onChange={(e) => setProfileForm({ ...profileForm, business_email: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                  </div>
                  <div>
                    <PhoneNumberInput
                      label="Business Contact Phone"
                      id="seller-business-phone"
                      value={profileForm.business_phone}
                      onChange={(digits) => setProfileForm({ ...profileForm, business_phone: digits })}
                      placeholder="9876543210"
                      labelClassName="block text-xs font-semibold uppercase tracking-wider text-muted"
                      className="mt-1.5"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">City</label>
                    <input type="text" value={profileForm.city} onChange={(e) => setProfileForm({ ...profileForm, city: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">State</label>
                    <input type="text" value={profileForm.state} onChange={(e) => setProfileForm({ ...profileForm, state: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">PIN Code</label>
                    <input type="text" value={profileForm.pincode} onChange={(e) => setProfileForm({ ...profileForm, pincode: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Business Description</label>
                  <textarea rows={3} value={profileForm.business_description} onChange={(e) => setProfileForm({ ...profileForm, business_description: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Business Address</label>
                  <textarea rows={2} required value={profileForm.business_address} onChange={(e) => setProfileForm({ ...profileForm, business_address: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2.5 text-sm focus:border-forest focus:bg-white focus:outline-none" />
                </div>
                <button type="submit" disabled={savingProfile} className="rounded-full bg-forest px-6 py-2.5 text-sm font-semibold text-cream hover:bg-forest-dark disabled:opacity-60">
                  {savingProfile ? 'Saving...' : 'Save Store Changes'}
                </button>
              </form>
            </div>
          )}

          {/* 3. Add / Edit Product */}
          {activeTab === 'add-product' && (
            <div className="rounded-3xl border border-forest/10 bg-white p-6 shadow-xs sm:p-8">
              <h2 className="mb-6 border-b border-forest/10 pb-4 font-display text-2xl font-semibold text-ink">
                {editingProduct ? `Edit "${editingProduct.name}"` : 'Add New Plant Listing'}
              </h2>
              {!isApproved ? (
                <p className="text-sm text-muted">
                  Your store must be approved by an administrator before creating or editing plant listings.
                </p>
              ) : (
                <SellerProductForm
                  product={editingProduct}
                  categories={categories}
                  onSaved={async (submitted) => {
                    await loadAll();
                    setEditingProduct(null);
                    setActiveTab('products');
                    setBanner(
                      submitted
                        ? 'Product saved and submitted for admin approval.'
                        : 'Product saved as draft.'
                    );
                  }}
                  onCancel={() => {
                    setEditingProduct(null);
                    setActiveTab('products');
                  }}
                />
              )}
            </div>
          )}

          {/* 4. My Products */}
          {activeTab === 'products' && (
            <div className="space-y-4">
              {products.length === 0 ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-10 text-center">
                  <Sprout className="mx-auto h-10 w-10 text-forest/70" />
                  <h2 className="mt-3 font-display text-xl font-semibold text-ink">No plants listed yet</h2>
                  {isApproved && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditingProduct(null);
                        setActiveTab('add-product');
                      }}
                      className="mt-4 inline-flex items-center gap-2 rounded-full bg-forest px-6 py-2.5 text-sm font-semibold text-cream"
                    >
                      <Plus className="h-4 w-4" />
                      Add First Plant
                    </button>
                  )}
                </div>
              ) : (
                products.map((prod) => (
                  <div
                    key={prod.id}
                    className="flex flex-col gap-4 rounded-2xl border border-forest/10 bg-white p-4 sm:flex-row sm:items-center"
                  >
                    <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-cream-dark">
                      <PlantImage src={getPrimaryImage(prod)} alt={prod.name} className="h-full w-full" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-display text-lg font-semibold text-ink capitalize">{prod.name}</h3>
                        <StatusBadge status={prod.approval_status} />
                        {!prod.is_active && (
                          <span className="rounded-full bg-stone-200 px-2 py-0.5 text-xs text-stone-700">Inactive</span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-muted">
                        {prod.category_name} â€¢ SKU: {prod.sku} â€¢ Stock: {prod.stock_quantity} ({prod.stock_status})
                      </p>
                      <p className="mt-1 text-sm font-semibold text-forest">
                        {formatPrice(prod.final_price || prod.price)}
                        {prod.discount_percentage > 0 && (
                          <span className="ml-2 text-xs text-terracotta">-{prod.discount_percentage}%</span>
                        )}
                      </p>
                      {prod.approval_status === 'REJECTED' && prod.rejection_reason && (
                        <p className="mt-1 text-xs text-red-700">Reason: {prod.rejection_reason}</p>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {(prod.approval_status === 'DRAFT' || prod.approval_status === 'REJECTED') && (
                        <button
                          type="button"
                          disabled={!isApproved}
                          onClick={() => handleSubmitDraft(prod)}
                          className="inline-flex items-center gap-1 rounded-full bg-forest px-3 py-1.5 text-xs font-semibold text-cream disabled:opacity-40"
                        >
                          <Send className="h-3 w-3" />
                          Submit
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={!isApproved}
                        onClick={() => {
                          setEditingProduct(prod);
                          setActiveTab('add-product');
                        }}
                        className="inline-flex items-center gap-1 rounded-full border border-forest/20 px-3 py-1.5 text-xs font-medium hover:bg-cream disabled:opacity-40"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Edit
                      </button>
                      <button
                        type="button"
                        disabled={!isApproved}
                        onClick={() => handleDuplicateProduct(prod)}
                        className="inline-flex items-center gap-1 rounded-full border border-forest/20 px-3 py-1.5 text-xs font-medium hover:bg-cream disabled:opacity-40"
                      >
                        <Copy className="h-3.5 w-3.5" />
                        Duplicate
                      </button>
                      <button
                        type="button"
                        disabled={!isApproved}
                        onClick={() => handleToggleActive(prod)}
                        className="rounded-full border border-forest/20 px-3 py-1.5 text-xs font-medium hover:bg-cream disabled:opacity-40"
                      >
                        {prod.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                      <button
                        type="button"
                        disabled={!isApproved}
                        onClick={() => handleDeleteProduct(prod)}
                        className="inline-flex items-center gap-1 rounded-full px-2.5 py-1.5 text-xs text-muted hover:bg-red-50 hover:text-red-600 disabled:opacity-40"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* 5. Product Images Manager */}
          {activeTab === 'images' && (
            <div className="rounded-2xl border border-forest/10 bg-white p-6">
              <h2 className="font-display text-xl font-semibold text-ink">Product Images Manager</h2>
              {products.length === 0 ? (
                <p className="mt-3 text-sm text-muted">Create a product first to manage its Cloudinary gallery.</p>
              ) : (
                <div className="mt-4 space-y-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                      Select Product
                    </label>
                    <select
                      value={selectedImageProduct?.id || ''}
                      onChange={(e) => setSelectedImageProductId(e.target.value)}
                      className="mt-1.5 w-full max-w-md rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2 text-sm"
                    >
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.images?.length || 0} images)
                        </option>
                      ))}
                    </select>
                  </div>
                  {selectedImageProduct && (
                    <div className="flex items-center justify-between rounded-xl border border-forest/10 bg-cream/40 p-4">
                      <p className="text-sm text-ink">
                        Open <strong>{selectedImageProduct.name}</strong> in the editor to upload, reorder, edit alt text, or pick the primary photo.
                      </p>
                      <button
                        type="button"
                        disabled={!isApproved}
                        onClick={() => {
                          setEditingProduct(selectedImageProduct);
                          setActiveTab('add-product');
                        }}
                        className="rounded-full bg-forest px-4 py-2 text-xs font-semibold text-cream disabled:opacity-40"
                      >
                        Manage Gallery
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* 6. Inventory Management */}
          {activeTab === 'inventory' && (
            <div className="overflow-x-auto rounded-2xl border border-forest/10 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-forest/10 bg-cream/60 text-xs uppercase tracking-wider text-muted">
                  <tr>
                    <th className="px-4 py-3">Plant</th>
                    <th className="px-4 py-3">SKU</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Threshold</th>
                    <th className="px-4 py-3">Stock</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-forest/10">
                  {products.map((p) => (
                    <tr key={p.id}>
                      <td className="px-4 py-3 font-medium text-ink capitalize">{p.name}</td>
                      <td className="px-4 py-3 text-xs text-muted">{p.sku}</td>
                      <td className="px-4 py-3 text-xs font-semibold">
                        <span
                          className={
                            p.stock_status === 'OUT_OF_STOCK'
                              ? 'text-red-600'
                              : p.stock_status === 'LOW_STOCK'
                                ? 'text-amber-700'
                                : 'text-forest'
                          }
                        >
                          {p.stock_status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-muted">{p.low_stock_threshold}</td>
                      <td className="px-4 py-3">
                        <div className="inline-flex items-center gap-2 rounded-full border border-forest/15 px-2.5 py-1 text-xs">
                          <button type="button" disabled={!isApproved || p.stock_quantity <= 0} onClick={() => handleQuickStock(p, p.stock_quantity - 1)} className="font-bold disabled:opacity-30">-</button>
                          <span className="min-w-6 text-center font-semibold">{p.stock_quantity}</span>
                          <button type="button" disabled={!isApproved} onClick={() => handleQuickStock(p, p.stock_quantity + 1)} className="font-bold disabled:opacity-30">+</button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* 7. Orders */}
          {activeTab === 'orders' && (
            <div className="space-y-4">
              {orders.length === 0 ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center">
                  <ShoppingBag className="mx-auto h-10 w-10 text-forest/70" />
                  <h2 className="mt-3 font-display text-xl font-semibold text-ink">Seller Orders</h2>
                  <p className="mt-2 text-sm text-muted">
                    No customer orders containing your plants yet.
                  </p>
                </div>
              ) : (
                orders.map((sub) => (
                  <div key={sub.id} className="rounded-2xl border border-forest/10 bg-white p-5">
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forest/10 pb-3">
                      <div>
                        <p className="font-mono text-sm font-bold text-forest">{sub.suborder_number}</p>
                        <p className="text-xs text-muted">
                          Deliver to: {sub.shipping_full_name} ({sub.shipping_city}, {sub.shipping_state} - {sub.shipping_pincode}) â€¢ {sub.payment_method} ({sub.payment_status})
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge status={sub.fulfillment_status} />
                        <span className="font-semibold text-ink">{formatPrice(sub.total_amount)}</span>
                      </div>
                    </div>

                    <div className="mt-3 space-y-2 text-sm">
                      {sub.items?.map((item) => (
                        <div key={item.id} className="flex justify-between">
                          <span>{item.product_name} Ã— {item.quantity}</span>
                          <span className="font-medium">{formatPrice(item.line_total)}</span>
                        </div>
                      ))}
                    </div>

                    {isApproved && sub.fulfillment_status !== 'CANCELLED' && (
                      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-forest/10 pt-3">
                        <input
                          type="text"
                          placeholder="Tracking number"
                          value={trackingDraft[sub.id] ?? sub.tracking_number ?? ''}
                          onChange={(e) =>
                            setTrackingDraft((prev) => ({ ...prev, [sub.id]: e.target.value }))
                          }
                          className="rounded-xl border border-forest/15 bg-cream/35 px-3 py-1.5 text-xs"
                        />
                        {['CONFIRMED', 'PACKED', 'SHIPPED', 'DELIVERED'].map((st) => (
                          <button
                            key={st}
                            type="button"
                            onClick={async () => {
                              setError('');
                              try {
                                await sellerService.updateOrderStatus(sub.id, {
                                  fulfillment_status: st,
                                  tracking_number: trackingDraft[sub.id] ?? sub.tracking_number ?? '',
                                });
                                await loadAll();
                                setBanner(`Sub-order ${sub.suborder_number} marked ${st}.`);
                              } catch (err) {
                                setError(parseApiError(err, 'Could not update order status.'));
                              }
                            }}
                            className={`rounded-full px-3 py-1 text-xs font-semibold ${
                              sub.fulfillment_status === st
                                ? 'bg-forest text-cream'
                                : 'border border-forest/20 bg-white text-ink hover:bg-cream'
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {/* 8. Payments */}
          {activeTab === 'payments' && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-2xl border border-forest/10 bg-white p-6">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted">Paid Revenue</p>
                <p className="mt-2 font-display text-3xl font-semibold text-forest">
                  {formatPrice(analytics?.paid_revenue ?? 0)}
                </p>
                <p className="mt-1 text-xs text-muted">Completed Razorpay &amp; delivered COD orders</p>
              </div>
              <div className="rounded-2xl border border-forest/10 bg-white p-6">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted">Pending COD Collection</p>
                <p className="mt-2 font-display text-3xl font-semibold text-terracotta">
                  {formatPrice(analytics?.cod_pending_revenue ?? 0)}
                </p>
                <p className="mt-1 text-xs text-muted">Collectible upon delivery completion</p>
              </div>
            </div>
          )}

          {/* 9. Sales Analytics */}
          {activeTab === 'analytics' && (
            <div className="rounded-2xl border border-forest/10 bg-white p-6">
              <h2 className="font-display text-xl font-semibold text-ink">Top Selling Plants</h2>
              {!analytics?.top_products?.length ? (
                <p className="mt-3 text-sm text-muted">Sales metrics will appear once orders are placed.</p>
              ) : (
                <div className="mt-4 divide-y divide-forest/10">
                  {analytics.top_products.map((tp) => (
                    <div key={tp.product_id} className="flex items-center justify-between py-3 text-sm">
                      <span className="font-medium text-ink capitalize">{tp.product_name}</span>
                      <span className="text-muted">
                        {tp.units_sold} sold â€¢ <strong className="text-forest">{formatPrice(tp.revenue)}</strong>
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 10. Customer Reviews */}
          {activeTab === 'reviews' && (
            <div className="space-y-4">
              {reviews.product_reviews.length === 0 && reviews.store_reviews.length === 0 ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center">
                  <MessageSquare className="mx-auto h-10 w-10 text-forest/70" />
                  <h2 className="mt-3 font-display text-xl font-semibold text-ink">Customer Reviews</h2>
                  <p className="mt-2 text-sm text-muted">No verified customer reviews yet.</p>
                </div>
              ) : (
                reviews.product_reviews.map((rev) => (
                  <div key={rev.id} className="rounded-2xl border border-forest/10 bg-white p-5">
                    <div className="flex justify-between text-sm">
                      <strong className="text-ink">{rev.product_name}</strong>
                      <span className="font-semibold text-forest">{rev.rating}/5 â˜…</span>
                    </div>
                    <p className="mt-1 text-xs text-muted">By {rev.username}</p>
                    <p className="mt-2 text-sm text-ink/90">{rev.comment}</p>
                  </div>
                ))
              )}
            </div>
          )}

          {/* 11. Notifications */}
          {activeTab === 'notifications' && (
            <section className="space-y-4" aria-labelledby="seller-notices-heading">
              <div className="flex flex-col gap-3 rounded-2xl border border-forest/10 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="gn-eyebrow">Administrator updates</p>
                  <h2 id="seller-notices-heading" className="mt-1 font-display text-xl font-semibold text-ink">
                    Notifications
                  </h2>
                  <p className="mt-1 text-xs text-muted">
                    {noticeSummary}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={loadNotices}
                  disabled={noticesLoading}
                  className="inline-flex items-center gap-2 self-start rounded-full border border-forest/20 px-4 py-2 text-xs font-semibold text-forest transition hover:bg-cream disabled:opacity-60 sm:self-auto"
                >
                  <RefreshCcw className="h-3.5 w-3.5" />
                  Refresh
                </button>
              </div>

              {noticeState === 'error' && (
                <div role="alert" className="flex flex-wrap items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{noticesError}</span>
                  <button type="button" onClick={loadNotices} className="ml-auto text-xs font-semibold underline">
                    Try again
                  </button>
                </div>
              )}

              {noticeState === 'loading' ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-6">
                  <LoadingSpinner label="Loading notifications..." />
                </div>
              ) : noticeState === 'empty' ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center">
                  <Bell className="mx-auto h-10 w-10 text-forest/70" />
                  <h3 className="mt-3 font-display text-lg font-semibold text-ink">No notices yet</h3>
                  <p className="mt-1 text-sm text-muted">
                    Administrator messages and action requests will appear here.
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {notices.map((notice) => (
                    <article
                      key={notice.id}
                      className={`rounded-2xl border bg-white p-5 transition ${
                        notice.is_read ? 'border-forest/10' : 'border-terracotta/30 bg-terracotta/5'
                      }`}
                    >
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-display text-base font-semibold capitalize text-ink">
                              {notice.title}
                            </h3>
                            <span className={noticeTypeClasses(notice.notice_type)}>
                              {noticeTypeLabel(notice.notice_type)}
                            </span>
                            {!notice.is_read && (
                              <span className="inline-flex items-center gap-1 rounded-full bg-terracotta/15 px-2.5 py-0.5 text-xs font-semibold text-terracotta-dark">
                                <span className="h-1.5 w-1.5 rounded-full bg-terracotta" />
                                Unread
                              </span>
                            )}
                          </div>
                          <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink/85">
                            {notice.message}
                          </p>
                          <p className="mt-2 text-xs text-muted">
                            {formatNoticeDate(notice.created_at) || 'Recent'}
                            {notice.created_by_username ? ` - From ${notice.created_by_username}` : ''}
                          </p>
                        </div>
                        {!notice.is_read && (
                          <button
                            type="button"
                            disabled={noticeActionId === notice.id}
                            onClick={() => handleMarkNoticeRead(notice)}
                            className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-full bg-forest px-4 py-2 text-xs font-semibold text-cream transition hover:bg-forest-dark disabled:opacity-60"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            {noticeActionId === notice.id ? 'Updating...' : 'Mark as read'}
                          </button>
                        )}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}

