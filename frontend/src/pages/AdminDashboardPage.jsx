import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Ban,
  Check,
  CheckCircle2,
  ExternalLink,
  FolderTree,
  Package,
  Plus,
  Shield,
  ShoppingBag,
  Store,
  Users,
  X,
} from 'lucide-react';
import { adminService } from '../api/adminService';
import LoadingSpinner from '../components/common/LoadingSpinner';
import PlantImage from '../components/common/PlantImage';
import { formatPrice, getPrimaryImage, parseApiError } from '../utils/formatters';

function StatusBadge({ status }) {
  const styles = {
    APPROVED: 'bg-emerald-100 text-emerald-900',
    PENDING: 'bg-amber-100 text-amber-900',
    REJECTED: 'bg-red-100 text-red-800',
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

function formatReviewDate(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export default function AdminDashboardPage() {
  const [activeTab, setActiveTab] = useState('overview'); // overview | sellers | products | categories | users
  const [overview, setOverview] = useState(null);
  const [sellers, setSellers] = useState([]);
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [users, setUsers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [analytics, setAnalytics] = useState(null);

  const [sellerFilter, setSellerFilter] = useState('');
  const [productFilter, setProductFilter] = useState('');
  const [userRoleFilter, setUserRoleFilter] = useState('');
  const [reasonDraft, setReasonDraft] = useState({});

  const [catForm, setCatForm] = useState({ name: '', description: '', image: '', is_active: true });
  const [creatingCat, setCreatingCat] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [ov, sel, prod, cat, usr, ord, ana] = await Promise.all([
        adminService.getOverview(),
        adminService.getSellers(sellerFilter ? { status: sellerFilter } : {}),
        adminService.getProducts(productFilter ? { approval_status: productFilter } : {}),
        adminService.getCategories(),
        adminService.getUsers(userRoleFilter ? { role: userRoleFilter } : {}),
        adminService.getOrders(),
        adminService.getAnalytics(),
      ]);
      setOverview(ov);
      setSellers(sel.items);
      setProducts(prod.items);
      setCategories(cat.items);
      setUsers(usr.items);
      setOrders(ord.items);
      setAnalytics(ana);
    } catch (err) {
      setError(parseApiError(err, 'Could not load Admin Dashboard.'));
    } finally {
      setLoading(false);
    }
  }, [sellerFilter, productFilter, userRoleFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSellerStatus = async (sellerId, statusValue) => {
    setError('');
    setBanner('');
    try {
      await adminService.updateSellerStatus(sellerId, {
        approval_status: statusValue,
        rejection_reason: reasonDraft[`seller-${sellerId}`] || '',
      });
      await loadAll();
      setBanner(`Seller status updated to ${statusValue}.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not update seller status.'));
    }
  };

  const handleProductStatus = async (productId, payload, message) => {
    setError('');
    setBanner('');
    try {
      await adminService.updateProductStatus(productId, {
        ...payload,
        rejection_reason: reasonDraft[`product-${productId}`] || '',
      });
      await loadAll();
      setBanner(message || 'Product updated.');
    } catch (err) {
      setError(parseApiError(err, 'Could not update product status.'));
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    setError('');
    setBanner('');
    setCreatingCat(true);
    try {
      await adminService.createCategory(catForm);
      setCatForm({ name: '', description: '', image: '', is_active: true });
      await loadAll();
      setBanner('Category created.');
    } catch (err) {
      setError(parseApiError(err, 'Could not create category.'));
    } finally {
      setCreatingCat(false);
    }
  };

  const handleToggleCategory = async (cat) => {
    setError('');
    try {
      await adminService.updateCategory(cat.id, { is_active: !cat.is_active });
      await loadAll();
      setBanner(`Category "${cat.name}" ${cat.is_active ? 'disabled' : 'activated'}.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not update category.'));
    }
  };

  const handleToggleUserActive = async (targetUser) => {
    setError('');
    setBanner('');
    try {
      await adminService.updateUserStatus(targetUser.id, !targetUser.is_active);
      await loadAll();
      setBanner(
        `Account "${targetUser.username}" ${targetUser.is_active ? 'deactivated' : 'activated'}.`
      );
    } catch (err) {
      setError(parseApiError(err, 'Could not update user account status.'));
    }
  };

  if (loading && !overview) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <LoadingSpinner label="Loading Admin Console..." />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-forest/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">
            Marketplace Control
          </p>
          <h1 className="mt-1 flex items-center gap-2.5 font-display text-3xl font-semibold text-ink">
            <Shield className="h-7 w-7 text-forest" />
            Admin Dashboard
          </h1>
          <p className="mt-1 text-sm text-muted">
            Approve seller stores, review plant listings, and manage marketplace categories.
          </p>
        </div>
      </div>

      {banner && (
        <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
          <span>{banner}</span>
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

      {/* Tabs */}
      <div className="mt-6 flex flex-wrap gap-2 border-b border-forest/10 pb-3">
        {[
          { id: 'overview', label: 'Overview', icon: Shield },
          {
            id: 'sellers',
            label: `Sellers (${overview?.sellers?.pending ?? 0} pending)`,
            icon: Store,
          },
          {
            id: 'products',
            label: `Products (${overview?.products?.pending ?? 0} pending)`,
            icon: Package,
          },
          { id: 'categories', label: `Categories (${categories.length})`, icon: FolderTree },
          { id: 'orders', label: `Orders (${orders.length})`, icon: ShoppingBag },
          { id: 'users', label: 'Customers & Sellers', icon: Users },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setActiveTab(id)}
            className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition ${
              activeTab === id ? 'bg-forest text-cream' : 'bg-white text-ink hover:bg-cream-dark'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {/* Overview Tab */}
      {activeTab === 'overview' && overview && (
        <div className="mt-8 space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-forest/10 bg-white p-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                Pending Sellers
              </p>
              <p className="mt-2 font-display text-3xl font-semibold text-terracotta">
                {overview.sellers.pending}
              </p>
              <p className="mt-1 text-xs text-muted">
                {overview.sellers.approved} approved • {overview.sellers.total} total
              </p>
            </div>

            <div className="rounded-2xl border border-forest/10 bg-white p-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                Pending Products
              </p>
              <p className="mt-2 font-display text-3xl font-semibold text-terracotta">
                {overview.products.pending}
              </p>
              <p className="mt-1 text-xs text-muted">
                {overview.products.approved} approved • {overview.products.total} total
              </p>
            </div>

            <div className="rounded-2xl border border-forest/10 bg-white p-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                Marketplace Users
              </p>
              <p className="mt-2 font-display text-3xl font-semibold text-forest">
                {overview.users.customers + overview.users.sellers}
              </p>
              <p className="mt-1 text-xs text-muted">
                {overview.users.customers} customers • {overview.users.sellers} sellers
              </p>
            </div>

            <div className="rounded-2xl border border-forest/10 bg-white p-5">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                Revenue &amp; Orders
              </p>
              <p className="mt-2 font-display text-3xl font-semibold text-forest">
                {formatPrice(overview.total_revenue ?? 0)}
              </p>
              <p className="mt-1 text-xs text-muted">
                {overview.orders_count} orders • {overview.categories_count} categories
              </p>
            </div>
          </div>

          <div className="rounded-2xl border border-forest/10 bg-white p-6">
            <div className="flex items-center gap-2 text-forest">
              <ShoppingBag className="h-5 w-5" />
              <h2 className="font-display text-xl font-semibold text-ink">
                Best-Selling Plants
              </h2>
            </div>
            {!analytics?.best_selling_plants?.length ? (
              <p className="mt-2 text-sm text-muted">
                Sales analytics will populate as customers place orders.
              </p>
            ) : (
              <div className="mt-4 divide-y divide-forest/10">
                {analytics.best_selling_plants.map((bp) => (
                  <div key={bp.product_id} className="flex justify-between py-2.5 text-sm">
                    <span className="font-medium text-ink capitalize">{bp.product_name}</span>
                    <span className="text-muted">
                      {bp.units_sold} sold • <strong className="text-forest">{formatPrice(bp.revenue)}</strong>
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Sellers Management Tab */}
      {activeTab === 'sellers' && (
        <div className="mt-8 space-y-5">
          <div className="flex flex-wrap gap-2">
            {['', 'PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED'].map((st) => (
              <button
                key={st || 'ALL'}
                type="button"
                onClick={() => setSellerFilter(st)}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold ${
                  sellerFilter === st
                    ? 'bg-forest text-cream'
                    : 'border border-forest/15 bg-white text-ink hover:border-forest/40'
                }`}
              >
                {st || 'All Sellers'}
              </button>
            ))}
          </div>

          {sellers.length === 0 ? (
            <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">
              No seller applications found for this filter.
            </div>
          ) : (
            <div className="space-y-4">
              {sellers.map((s) => (
                <div
                  key={s.id}
                  className="rounded-2xl border border-forest/10 bg-white p-5 shadow-xs"
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-display text-xl font-semibold text-ink">
                          {s.business_name}
                        </h3>
                        <StatusBadge status={s.approval_status} />
                        {!s.is_email_verified && (
                          <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-xs text-red-700">
                            Email Unverified
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-sm text-muted">
                        Owner: <strong className="text-ink">{s.seller_name}</strong> ({s.username})
                        • {s.email} • {s.phone_number}
                      </p>
                      <p className="mt-1 text-xs text-muted">Address: {s.business_address}</p>
                      {s.business_description && (
                        <p className="mt-1 text-xs text-ink/80">{s.business_description}</p>
                      )}
                      {s.rejection_reason && (
                        <p className="mt-2 text-xs text-red-700">
                          Note: {s.rejection_reason}
                        </p>
                      )}
                      <p className="mt-2 text-xs text-muted">
                        {s.product_count ?? 0} product(s) • Applied {formatReviewDate(s.created_at)}
                        {s.reviewed_at ? ` • Reviewed ${formatReviewDate(s.reviewed_at)}` : ''}
                      </p>
                      {s.approval_status === 'APPROVED' && s.business_slug && (
                        <Link
                          to={`/stores/${s.business_slug}`}
                          className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-forest hover:underline"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          View public store
                        </Link>
                      )}
                    </div>

                    <div className="flex flex-col items-end gap-2">
                      <input
                        type="text"
                        placeholder="Optional rejection/suspension note"
                        value={reasonDraft[`seller-${s.id}`] || ''}
                        onChange={(e) =>
                          setReasonDraft((prev) => ({
                            ...prev,
                            [`seller-${s.id}`]: e.target.value,
                          }))
                        }
                        className="w-64 rounded-xl border border-forest/15 bg-cream/35 px-3 py-1.5 text-xs focus:border-forest focus:outline-none"
                      />
                      <div className="flex flex-wrap gap-2">
                        {s.approval_status !== 'APPROVED' && (
                          <button
                            type="button"
                            onClick={() => handleSellerStatus(s.id, 'APPROVED')}
                            className="inline-flex items-center gap-1 rounded-full bg-forest px-3.5 py-1.5 text-xs font-semibold text-cream hover:bg-forest-dark"
                          >
                            <Check className="h-3.5 w-3.5" />
                            Approve
                          </button>
                        )}
                        {s.approval_status !== 'REJECTED' && (
                          <button
                            type="button"
                            onClick={() => handleSellerStatus(s.id, 'REJECTED')}
                            className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-3.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100"
                          >
                            <X className="h-3.5 w-3.5" />
                            Reject
                          </button>
                        )}
                        {s.approval_status !== 'SUSPENDED' && (
                          <button
                            type="button"
                            onClick={() => handleSellerStatus(s.id, 'SUSPENDED')}
                            className="inline-flex items-center gap-1 rounded-full border border-stone-300 bg-stone-100 px-3.5 py-1.5 text-xs font-semibold text-stone-800 hover:bg-stone-200"
                          >
                            <Ban className="h-3.5 w-3.5" />
                            Suspend
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Products Review Tab */}
      {activeTab === 'products' && (
        <div className="mt-8 space-y-5">
          <div className="flex flex-wrap gap-2">
            {['', 'PENDING', 'APPROVED', 'REJECTED'].map((st) => (
              <button
                key={st || 'ALL'}
                type="button"
                onClick={() => setProductFilter(st)}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold ${
                  productFilter === st
                    ? 'bg-forest text-cream'
                    : 'border border-forest/15 bg-white text-ink hover:border-forest/40'
                }`}
              >
                {st || 'All Products'}
              </button>
            ))}
          </div>

          {products.length === 0 ? (
            <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">
              No products match this filter.
            </div>
          ) : (
            <div className="space-y-4">
              {products.map((p) => (
                <div
                  key={p.id}
                  className="flex flex-col gap-4 rounded-2xl border border-forest/10 bg-white p-4 sm:flex-row sm:items-center"
                >
                  <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-cream-dark">
                    <PlantImage
                      src={getPrimaryImage(p)}
                      alt={p.name}
                      className="h-full w-full"
                    />
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-display text-lg font-semibold text-ink capitalize">
                        {p.name}
                      </h3>
                      <StatusBadge status={p.approval_status} />
                      {p.is_featured && (
                        <span className="rounded-full bg-terracotta/15 px-2.5 py-0.5 text-xs font-semibold text-terracotta-dark">
                          Featured
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-muted">
                      Store: <strong className="text-ink">{p.seller_store_name}</strong> •{' '}
                      {p.category_name} • SKU: {p.sku} • Stock: {p.stock_quantity}
                    </p>
                    <p className="mt-1 text-sm font-semibold text-forest">
                      {formatPrice(p.discount_price || p.price)}
                    </p>
                    {p.images?.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {p.images.map((img) => (
                          <img
                            key={img.id}
                            src={img.image_url}
                            alt={img.alt_text || p.name}
                            className={`h-9 w-9 rounded border object-cover ${
                              img.is_primary ? 'border-forest ring-1 ring-forest' : 'border-forest/15'
                            }`}
                          />
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="flex flex-col items-end gap-2">
                    <input
                      type="text"
                      placeholder="Optional rejection reason"
                      value={reasonDraft[`product-${p.id}`] || ''}
                      onChange={(e) =>
                        setReasonDraft((prev) => ({
                          ...prev,
                          [`product-${p.id}`]: e.target.value,
                        }))
                      }
                      className="w-56 rounded-xl border border-forest/15 bg-cream/35 px-3 py-1.5 text-xs focus:border-forest focus:outline-none"
                    />
                    <div className="flex flex-wrap gap-2">
                      {p.approval_status !== 'APPROVED' && (
                        <button
                          type="button"
                          onClick={() =>
                            handleProductStatus(
                              p.id,
                              { approval_status: 'APPROVED' },
                              `"${p.name}" approved for storefront.`
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-full bg-forest px-3.5 py-1.5 text-xs font-semibold text-cream hover:bg-forest-dark"
                        >
                          <Check className="h-3.5 w-3.5" />
                          Approve
                        </button>
                      )}
                      {p.approval_status !== 'REJECTED' && (
                        <button
                          type="button"
                          onClick={() =>
                            handleProductStatus(
                              p.id,
                              { approval_status: 'REJECTED' },
                              `"${p.name}" rejected.`
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-3.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100"
                        >
                          <X className="h-3.5 w-3.5" />
                          Reject
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          handleProductStatus(
                            p.id,
                            { is_featured: !p.is_featured },
                            `"${p.name}" featured flag updated.`
                          )
                        }
                        className="rounded-full border border-forest/20 px-3 py-1.5 text-xs font-medium text-ink hover:bg-cream"
                      >
                        {p.is_featured ? 'Unfeature' : 'Feature'}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Categories Tab */}
      {activeTab === 'categories' && (
        <div className="mt-8 grid gap-8 lg:grid-cols-12">
          <div className="rounded-2xl border border-forest/10 bg-white p-6 lg:col-span-5">
            <h2 className="font-display text-xl font-semibold text-ink">Add Category</h2>
            <form onSubmit={handleCreateCategory} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                  Category Name *
                </label>
                <input
                  type="text"
                  required
                  value={catForm.name}
                  onChange={(e) => setCatForm({ ...catForm, name: e.target.value })}
                  placeholder="e.g. Succulents"
                  className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2 text-sm focus:border-forest focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                  Description
                </label>
                <textarea
                  rows={2}
                  value={catForm.description}
                  onChange={(e) => setCatForm({ ...catForm, description: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2 text-sm focus:border-forest focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                  Image URL (optional)
                </label>
                <input
                  type="url"
                  value={catForm.image}
                  onChange={(e) => setCatForm({ ...catForm, image: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2 text-sm focus:border-forest focus:bg-white focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={creatingCat}
                className="inline-flex items-center gap-2 rounded-full bg-forest px-5 py-2.5 text-sm font-semibold text-cream hover:bg-forest-dark disabled:opacity-60"
              >
                <Plus className="h-4 w-4" />
                {creatingCat ? 'Creating...' : 'Create Category'}
              </button>
            </form>
          </div>

          <div className="space-y-3 lg:col-span-7">
            {categories.map((cat) => (
              <div
                key={cat.id}
                className="flex items-center justify-between gap-4 rounded-2xl border border-forest/10 bg-white p-4"
              >
                <div>
                  <h3 className="font-semibold text-ink">{cat.name}</h3>
                  <p className="text-xs text-muted">
                    Slug: {cat.slug} • {cat.product_count} product(s)
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleToggleCategory(cat)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                    cat.is_active
                      ? 'bg-emerald-100 text-emerald-900 hover:bg-emerald-200'
                      : 'bg-stone-200 text-stone-700 hover:bg-stone-300'
                  }`}
                >
                  {cat.is_active ? 'Active' : 'Inactive'}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Orders Management Tab */}
      {activeTab === 'orders' && (
        <div className="mt-8 space-y-4">
          {orders.length === 0 ? (
            <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">
              No marketplace orders placed yet.
            </div>
          ) : (
            orders.map((ord) => (
              <div key={ord.id} className="rounded-2xl border border-forest/10 bg-white p-5">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-forest/10 pb-3">
                  <div>
                    <p className="font-mono text-sm font-bold text-forest">{ord.order_number}</p>
                    <p className="text-xs text-muted">
                      Customer: <strong>{ord.customer_username}</strong> • {ord.payment_method} ({ord.payment_status}) • {ord.suborders?.length || 1} vendor shipment(s)
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-cream-dark px-3 py-1 text-xs font-semibold text-forest">
                      {ord.order_status}
                    </span>
                    <span className="font-bold text-ink">{formatPrice(ord.total_amount)}</span>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-2">
                  {['CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={async () => {
                        setError('');
                        try {
                          await adminService.updateOrderStatus(ord.id, { order_status: st });
                          await loadAll();
                          setBanner(`Order ${ord.order_number} updated to ${st}.`);
                        } catch (err) {
                          setError(parseApiError(err, 'Could not update order status.'));
                        }
                      }}
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${
                        ord.order_status === st
                          ? 'bg-forest text-cream'
                          : 'border border-forest/15 bg-white text-ink hover:bg-cream'
                      }`}
                    >
                      {st}
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Users Directory Tab */}
      {activeTab === 'users' && (
        <div className="mt-8 space-y-5">
          <div className="flex flex-wrap gap-2">
            {['', 'CUSTOMER', 'SELLER', 'ADMIN'].map((r) => (
              <button
                key={r || 'ALL'}
                type="button"
                onClick={() => setUserRoleFilter(r)}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold ${
                  userRoleFilter === r
                    ? 'bg-forest text-cream'
                    : 'border border-forest/15 bg-white text-ink hover:border-forest/40'
                }`}
              >
                {r || 'All Roles'}
              </button>
            ))}
          </div>

          <div className="overflow-x-auto rounded-2xl border border-forest/10 bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-forest/10 bg-cream/60 text-xs uppercase tracking-wider text-muted">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Account</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-forest/10">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 font-medium text-ink">
                      {u.username}
                      {u.business_name && (
                        <span className="block text-xs text-muted">{u.business_name}</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-muted">{u.email}</td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-cream-dark px-2.5 py-0.5 text-xs font-semibold text-forest">
                        {u.role}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {u.is_email_verified ? 'Verified' : 'Unverified'}
                      {u.seller_status ? ` • Seller: ${u.seller_status}` : ''}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleToggleUserActive(u)}
                        className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          u.is_active
                            ? 'bg-emerald-100 text-emerald-900 hover:bg-emerald-200'
                            : 'bg-red-100 text-red-800 hover:bg-red-200'
                        }`}
                      >
                        {u.is_active ? 'Active' : 'Inactive'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
