import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Ban,
  Check,
  CheckCircle2,
  ExternalLink,
  FolderTree,
  Mail,
  Package,
  Pencil,
  Plus,
  RefreshCcw,
  Search,
  Shield,
  ShoppingBag,
  Store,
  Trash2,
  Users,
  X,
} from 'lucide-react';
import { adminService } from '../api/adminService';
import AdminProductForm from '../components/admin/AdminProductForm';
import LoadingSpinner from '../components/common/LoadingSpinner';
import Modal from '../components/common/Modal';
import PlantImage from '../components/common/PlantImage';
import { useToast } from '../context/ToastContext';
import { formatPrice, getPrimaryImage, parseApiError } from '../utils/formatters';
import { describeNoticeDelivery } from '../utils/sellerNotifications';
import {
  buildProductStatusPayload,
  buildSellerOptions,
  getProductActionMessage,
} from '../utils/productAdmin';
import {
  buildAdminProductQuery,
  buildAdminSellerQuery,
  getImageUploadWarning,
  getListingDisplayState,
  getNoticeFormError,
  getPaginationTotalPages,
  getProductActionUnavailableMessage,
  getSellerStatusConfirmText,
  getSellerStatusReasonError,
} from '../utils/adminWorkflows';

function StatusBadge({ status }) {
  const styles = {
    APPROVED: 'bg-emerald-100 text-emerald-900',
    PENDING: 'bg-amber-100 text-amber-900',
    REJECTED: 'bg-red-100 text-red-800',
    SUSPENDED: 'bg-stone-200 text-stone-800',
    DRAFT: 'bg-slate-100 text-slate-800',
    INACTIVE: 'bg-stone-100 text-stone-700',
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${styles[status] || 'bg-cream-dark text-ink'}`}>
      {status}
    </span>
  );
}

function formatDate(value) {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '-';
  return date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
}

const SELLER_SECTIONS = [
  { id: 'overview', label: 'Overview' },
  { id: 'PENDING', label: 'Pending Applications' },
  { id: 'APPROVED', label: 'Approved Sellers' },
  { id: 'REJECTED', label: 'Rejected Sellers' },
  { id: 'SUSPENDED', label: 'Suspended Sellers' },
];

export default function AdminDashboardPage() {
  const toast = useToast();
  const [activeTab, setActiveTab] = useState('seller-management'); // seller-management | products | categories | orders | users | overview
  const [sellerSection, setSellerSection] = useState('overview');

  const [overview, setOverview] = useState(null);
  const [sellers, setSellers] = useState([]);
  const [sellerCount, setSellerCount] = useState(0);
  const [sellerPage, setSellerPage] = useState(1);
  const [sellerSearch, setSellerSearch] = useState('');
  const [sellerSearchInput, setSellerSearchInput] = useState('');

  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [users, setUsers] = useState([]);
  const [orders, setOrders] = useState([]);
  const [analytics, setAnalytics] = useState(null);

  const [productFilter, setProductFilter] = useState('');
  const [productSearch, setProductSearch] = useState('');
  const [productSearchInput, setProductSearchInput] = useState('');
  const [productSellerFilter, setProductSellerFilter] = useState('');
  const [productPage, setProductPage] = useState(1);
  const [productCount, setProductCount] = useState(0);
  const [productLoading, setProductLoading] = useState(false);
  const [productActionId, setProductActionId] = useState(null);
  const [sellerOptions, setSellerOptions] = useState([]);
  const [productModalOpen, setProductModalOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState(null);
  const [productDetailLoading, setProductDetailLoading] = useState(false);
  const [productSaving, setProductSaving] = useState(false);
  const [userRoleFilter, setUserRoleFilter] = useState('');
  const [reasonDraft, setReasonDraft] = useState({});

  const [selectedSellerId, setSelectedSellerId] = useState(null);
  const [sellerDetail, setSellerDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [noticeForm, setNoticeForm] = useState({ title: '', message: '', notice_type: 'INFO' });
  const [noticeSending, setNoticeSending] = useState(false);

  const [catForm, setCatForm] = useState({ name: '', description: '', image: '', is_active: true });
  const [creatingCat, setCreatingCat] = useState(false);

  const [loading, setLoading] = useState(true);
  const [sellerLoading, setSellerLoading] = useState(false);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');

  const sellerStatusFilter = sellerSection === 'overview' ? '' : sellerSection;

  const loadCore = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [ov, cat, usr, ord, ana] = await Promise.all([
        adminService.getOverview(),
        adminService.getCategories(),
        adminService.getUsers(userRoleFilter ? { role: userRoleFilter } : {}),
        adminService.getOrders(),
        adminService.getAnalytics(),
      ]);
      setOverview(ov);
      setCategories(cat.items);
      setUsers(usr.items);
      setOrders(ord.items);
      setAnalytics(ana);
    } catch (err) {
      setError(parseApiError(err, 'Could not load Admin Dashboard.'));
    } finally {
      setLoading(false);
    }
  }, [userRoleFilter]);

  const loadProducts = useCallback(async () => {
    setProductLoading(true);
    try {
      const params = buildAdminProductQuery({
        page: productPage,
        approvalStatus: productFilter,
        search: productSearch,
        seller: productSellerFilter,
      });
      const res = await adminService.getProducts(params);
      setProducts(res.items || []);
      setProductCount(res.count || 0);
      const totalPages = getPaginationTotalPages(res.count);
      if (productPage > totalPages) setProductPage(totalPages);
    } catch (err) {
      setError(parseApiError(err, 'Could not load products.'));
    } finally {
      setProductLoading(false);
    }
  }, [productFilter, productPage, productSearch, productSellerFilter]);

  const loadSellerOptions = useCallback(async () => {
    try {
      const res = await adminService.getSellers({ status: 'APPROVED', page_size: 100 });
      setSellerOptions(buildSellerOptions(res.items || []));
    } catch (err) {
      setError(parseApiError(err, 'Could not load seller options.'));
    }
  }, []);

  const loadSellers = useCallback(async () => {
    setSellerLoading(true);
    try {
      const params = buildAdminSellerQuery({
        page: sellerPage,
        status: sellerStatusFilter,
        search: sellerSearch,
      });
      const res = await adminService.getSellers(params);
      setSellers(res.items || []);
      setSellerCount(res.count || 0);
    } catch (err) {
      setError(parseApiError(err, 'Could not load seller applications.'));
    } finally {
      setSellerLoading(false);
    }
  }, [sellerPage, sellerSearch, sellerStatusFilter]);

  useEffect(() => { loadCore(); }, [loadCore]);
  useEffect(() => { loadSellerOptions(); }, [loadSellerOptions]);
  useEffect(() => { if (activeTab === 'seller-management') loadSellers(); }, [activeTab, loadSellers]);
  useEffect(() => { if (activeTab === 'products') loadProducts(); }, [activeTab, loadProducts]);

  const loadSellerDetail = async (sellerId) => {
    setSelectedSellerId(sellerId);
    setDetailLoading(true);
    setSellerDetail(null);
    try {
      const data = await adminService.getSellerDetail(sellerId);
      setSellerDetail(data);
    } catch (err) {
      setError(parseApiError(err, 'Could not load seller details.'));
    } finally {
      setDetailLoading(false);
    }
  };

  const refreshAfterSellerAction = async (sellerId) => {
    await Promise.all([loadCore(), loadSellers()]);
    if (sellerId) await loadSellerDetail(sellerId);
  };

  const handleSellerStatus = async (sellerId, statusValue) => {
    const reason = (reasonDraft[`seller-${sellerId}`] || '').trim();
    const reasonError = getSellerStatusReasonError(statusValue, reason);
    if (reasonError) {
      setError(reasonError);
      return;
    }
    const ok = window.confirm(getSellerStatusConfirmText(statusValue));
    if (!ok) return;
    setError('');
    setBanner('');
    try {
      await adminService.updateSellerStatus(sellerId, { approval_status: statusValue, rejection_reason: reason });
      setBanner(`Seller status updated to ${statusValue}.`);
      await refreshAfterSellerAction(sellerId);
    } catch (err) {
      setError(parseApiError(err, 'Could not update seller status.'));
    }
  };

  const handleSendNotice = async (e) => {
    e.preventDefault();
    if (!selectedSellerId) return;
    const formError = getNoticeFormError(noticeForm);
    if (formError) {
      setError(formError);
      return;
    }
    setNoticeSending(true);
    setError('');
    try {
      const res = await adminService.createSellerNotice(selectedSellerId, noticeForm);
      setBanner(describeNoticeDelivery(res.delivery));
      setNoticeForm({ title: '', message: '', notice_type: 'INFO' });
      await loadSellerDetail(selectedSellerId);
    } catch (err) {
      setError(parseApiError(err, 'Could not send notice.'));
    } finally {
      setNoticeSending(false);
    }
  };

  const handleProductAction = async (product, action) => {
    const payload = buildProductStatusPayload(
      action,
      reasonDraft[`product-${product.id}`] || ''
    );
    if (!payload) {
      const messageText = getProductActionUnavailableMessage(action);
      setError(messageText);
      toast.error('Action not completed', messageText);
      return;
    }

    setError('');
    setBanner('');
    setProductActionId(product.id);
    try {
      await adminService.updateProductStatus(product.id, payload);
      await Promise.all([loadProducts(), loadCore()]);
      if (action === 'reject') {
        setReasonDraft((prev) => {
          const next = { ...prev };
          delete next[`product-${product.id}`];
          return next;
        });
      }
      const message = getProductActionMessage(action, product.name);
      setBanner(message);
      toast.success('Product updated', message);
    } catch (err) {
      const messageText = parseApiError(err, 'Could not update product status.');
      setError(messageText);
      toast.error('Update failed', messageText);
    } finally {
      setProductActionId(null);
    }
  };

  const closeProductModal = () => {
    setProductModalOpen(false);
    setEditingProduct(null);
    setProductDetailLoading(false);
  };

  const openAddProduct = () => {
    setError('');
    setBanner('');
    setEditingProduct(null);
    setProductModalOpen(true);
  };

  const openEditProduct = async (product) => {
    setError('');
    setProductActionId(product.id);
    setProductDetailLoading(true);
    setEditingProduct(null);
    setProductModalOpen(true);
    try {
      const detail = await adminService.getProduct(product.id);
      setEditingProduct(detail);
    } catch (err) {
      const messageText = parseApiError(err, 'Could not load product details.');
      setError(messageText);
      toast.error('Unable to edit', messageText);
      setProductModalOpen(false);
    } finally {
      setProductDetailLoading(false);
      setProductActionId(null);
    }
  };

  const handleSaveProduct = async (payload, files, primaryIndex) => {
    if (productSaving) return;
    setProductSaving(true);
    try {
      const saved = editingProduct
        ? await adminService.updateProduct(editingProduct.id, payload)
        : await adminService.createProduct(payload);
      let imageWarning = '';
      if (files.length > 0) {
        try {
          await adminService.uploadProductImages(
            saved.id,
            files,
            editingProduct?.images?.length ? null : primaryIndex
          );
        } catch (err) {
          imageWarning = getImageUploadWarning(err);
        }
      }
      setProductModalOpen(false);
      setEditingProduct(null);
      await Promise.all([loadProducts(), loadCore()]);
      if (imageWarning) {
        setError(imageWarning);
        toast.error('Images not uploaded', imageWarning);
        return;
      }
      const message = editingProduct ? 'Product updated successfully.' : 'Product added to the marketplace.';
      setBanner(message);
      toast.success(editingProduct ? 'Product saved' : 'Product added', message);
    } catch (err) {
      toast.error('Could not save product', parseApiError(err, 'Please review the product details and try again.'));
      throw err;
    } finally {
      setProductSaving(false);
    }
  };

  const handleDeleteProduct = async (product) => {
    if (!window.confirm(`Delete "${product.name}"? This also removes its product images.`)) return;
    setProductActionId(product.id);
    try {
      await adminService.deleteProduct(product.id);
      await Promise.all([loadProducts(), loadCore()]);
      const message = `"${product.name}" was deleted.`;
      setBanner(message);
      toast.success('Product deleted', message);
    } catch (err) {
      const messageText = parseApiError(err, 'Could not delete product.');
      setError(messageText);
      toast.error('Delete failed', messageText);
    } finally {
      setProductActionId(null);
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
      await loadCore();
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
      await loadCore();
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
      await loadCore();
      setBanner(`Account "${targetUser.username}" ${targetUser.is_active ? 'deactivated' : 'activated'}.`);
    } catch (err) {
      setError(parseApiError(err, 'Could not update user account status.'));
    }
  };

  const sellerTotalPages = getPaginationTotalPages(sellerCount);
  const productTotalPages = getPaginationTotalPages(productCount);
  const productListingState = getListingDisplayState({
    items: products,
    loading: productLoading,
  });

  const changeProductFilter = (value) => {
    setProductFilter(value);
    setProductPage(1);
  };

  const submitProductSearch = (event) => {
    event.preventDefault();
    setProductSearch(productSearchInput.trim());
    setProductPage(1);
  };

  const changeProductSeller = (event) => {
    setProductSellerFilter(event.target.value);
    setProductPage(1);
  };

  const clearProductFilters = () => {
    setProductFilter('');
    setProductSearch('');
    setProductSearchInput('');
    setProductSellerFilter('');
    setProductPage(1);
  };

  const navItems = [
    { id: 'seller-management', label: 'Seller Management', icon: Store },
    { id: 'overview', label: 'Overview', icon: Shield },
    { id: 'products', label: 'Manage Products', icon: Package },
    { id: 'categories', label: `Categories (${categories.length})`, icon: FolderTree },
    { id: 'orders', label: `Orders (${orders.length})`, icon: ShoppingBag },
    { id: 'users', label: 'Customers & Sellers', icon: Users },
  ];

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
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">Marketplace Control</p>
          <h1 className="mt-1 flex items-center gap-2.5 font-display text-3xl font-semibold text-ink">
            <Shield className="h-7 w-7 text-forest" />
            Superadmin Dashboard
          </h1>
          <p className="mt-1 text-sm text-muted">Review sellers, monitor stores and products, and manage marketplace operations.</p>
        </div>
      </div>

      {banner && (
        <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
          <span>{banner}</span>
        </div>
      )}
      {error && (
        <div role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="h-fit rounded-2xl border border-forest/10 bg-white p-3 shadow-sm">
          <p className="px-3 py-2 text-xs font-semibold uppercase tracking-wider text-muted">Admin Navigation</p>
          <nav className="space-y-1">
            {navItems.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => { setActiveTab(id); setError(''); setBanner(''); }}
                className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition ${activeTab === id ? 'bg-forest text-cream' : 'text-ink hover:bg-cream'}`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </button>
            ))}
          </nav>
        </aside>

        <main className="min-w-0">
          {activeTab === 'overview' && overview && (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <div className="rounded-2xl border border-forest/10 bg-white p-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted">Pending Sellers</p>
                  <p className="mt-2 font-display text-3xl font-semibold text-terracotta">{overview.sellers.pending}</p>
                  <p className="mt-1 text-xs text-muted">{overview.sellers.approved} approved • {overview.sellers.total} total</p>
                </div>
                <div className="rounded-2xl border border-forest/10 bg-white p-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted">Pending Products</p>
                  <p className="mt-2 font-display text-3xl font-semibold text-terracotta">{overview.products.pending}</p>
                  <p className="mt-1 text-xs text-muted">{overview.products.approved} approved • {overview.products.total} total</p>
                </div>
                <div className="rounded-2xl border border-forest/10 bg-white p-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted">Marketplace Users</p>
                  <p className="mt-2 font-display text-3xl font-semibold text-forest">{overview.users.customers + overview.users.sellers}</p>
                  <p className="mt-1 text-xs text-muted">{overview.users.customers} customers • {overview.users.sellers} sellers</p>
                </div>
                <div className="rounded-2xl border border-forest/10 bg-white p-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted">Revenue &amp; Orders</p>
                  <p className="mt-2 font-display text-3xl font-semibold text-forest">{formatPrice(overview.total_revenue ?? 0)}</p>
                  <p className="mt-1 text-xs text-muted">{overview.orders_count} orders • {overview.categories_count} categories</p>
                </div>
              </div>

              <div className="rounded-2xl border border-forest/10 bg-white p-6">
                <div className="flex items-center gap-2 text-forest">
                  <ShoppingBag className="h-5 w-5" />
                  <h2 className="font-display text-xl font-semibold text-ink">Best-Selling Plants</h2>
                </div>
                {!analytics?.best_selling_plants?.length ? (
                  <p className="mt-2 text-sm text-muted">Sales analytics will populate as customers place orders.</p>
                ) : (
                  <div className="mt-4 divide-y divide-forest/10">
                    {analytics.best_selling_plants.map((bp) => (
                      <div key={bp.product_id} className="flex justify-between py-2.5 text-sm">
                        <span className="font-medium capitalize text-ink">{bp.product_name}</span>
                        <span className="text-muted">{bp.units_sold} sold • <strong className="text-forest">{formatPrice(bp.revenue)}</strong></span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === 'seller-management' && (
            <div className="space-y-6">
              <div className="rounded-2xl border border-forest/10 bg-white p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-display text-2xl font-semibold text-ink">Seller Management</h2>
                    <p className="text-sm text-muted">Review applications, monitor seller stores, and manage account status.</p>
                  </div>
                  <button type="button" onClick={() => { loadCore(); loadSellers(); }} className="inline-flex items-center gap-2 rounded-full border border-forest/15 px-4 py-2 text-xs font-semibold text-ink hover:bg-cream">
                    <RefreshCcw className="h-3.5 w-3.5" /> Refresh
                  </button>
                </div>

                <div className="mt-5 flex flex-wrap gap-2">
                  {SELLER_SECTIONS.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => { setSellerSection(s.id); setSellerPage(1); setSelectedSellerId(null); setSellerDetail(null); }}
                      className={`rounded-full px-4 py-1.5 text-xs font-semibold ${sellerSection === s.id ? 'bg-forest text-cream' : 'border border-forest/15 bg-white text-ink hover:border-forest/40'}`}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>

              {sellerSection === 'overview' && overview && (
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  {[
                    { label: 'Total Sellers', value: overview.sellers.total, note: 'Registered seller profiles' },
                    { label: 'Pending Applications', value: overview.sellers.pending, note: 'Awaiting review' },
                    { label: 'Approved Sellers', value: overview.sellers.approved, note: 'Active seller stores' },
                    { label: 'Rejected Applications', value: overview.sellers.rejected, note: 'Needs re-application / review' },
                    { label: 'Suspended Sellers', value: overview.sellers.suspended, note: 'Seller operations blocked' },
                    { label: 'Seller Products Listed', value: overview.sellers.total_products_listed ?? 0, note: 'Products owned by sellers' },
                    { label: 'Total Seller Stores', value: overview.sellers.total_stores ?? overview.sellers.total, note: 'Storefront profiles' },
                    { label: 'Total Platform Orders', value: overview.orders_count, note: 'All marketplace orders' },
                  ].map((card) => (
                    <div key={card.label} className="rounded-2xl border border-forest/10 bg-white p-5">
                      <p className="text-xs font-semibold uppercase tracking-wider text-muted">{card.label}</p>
                      <p className="mt-2 font-display text-3xl font-semibold text-forest">{card.value}</p>
                      <p className="mt-1 text-xs text-muted">{card.note}</p>
                    </div>
                  ))}
                </div>
              )}

              {sellerSection !== 'overview' && (
                <div className="rounded-2xl border border-forest/10 bg-white p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex w-full max-w-md items-center gap-2 rounded-xl border border-forest/15 bg-cream/35 px-3 py-2">
                      <Search className="h-4 w-4 text-muted" />
                      <input
                        type="text"
                        value={sellerSearchInput}
                        onChange={(e) => setSellerSearchInput(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter') { setSellerPage(1); setSellerSearch(sellerSearchInput.trim()); } }}
                        placeholder="Search seller, store, or email"
                        className="w-full bg-transparent text-sm text-ink outline-none"
                      />
                    </div>
                    <div className="flex gap-2">
                      <button type="button" onClick={() => { setSellerPage(1); setSellerSearch(sellerSearchInput.trim()); }} className="rounded-full bg-forest px-4 py-2 text-xs font-semibold text-cream">Search</button>
                      <button type="button" onClick={() => { setSellerSearchInput(''); setSellerSearch(''); setSellerPage(1); }} className="rounded-full border border-forest/15 px-4 py-2 text-xs font-semibold text-ink">Clear</button>
                    </div>
                  </div>

                  {sellerLoading ? (
                    <div className="py-10"><LoadingSpinner label="Loading sellers..." /></div>
                  ) : sellers.length === 0 ? (
                    <div className="mt-5 rounded-2xl border border-dashed border-forest/15 bg-cream/20 p-8 text-center text-sm text-muted">No sellers found for this section.</div>
                  ) : (
                    <div className="mt-5 overflow-x-auto">
                      <table className="min-w-full text-left text-sm">
                        <thead>
                          <tr className="border-b border-forest/10 text-xs uppercase tracking-wider text-muted">
                            <th className="px-3 py-3">Seller / Store</th>
                            <th className="px-3 py-3">Contact</th>
                            <th className="px-3 py-3">Applied</th>
                            <th className="px-3 py-3">Status</th>
                            <th className="px-3 py-3">Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-forest/10">
                          {sellers.map((s) => (
                            <tr key={s.id} className="align-top">
                              <td className="px-3 py-3">
                                <p className="font-semibold text-ink">{s.business_name}</p>
                                <p className="text-xs text-muted">{s.seller_name} ({s.username})</p>
                              </td>
                              <td className="px-3 py-3 text-xs text-muted">
                                <p>{s.email}</p>
                                <p>{s.phone_number || '-'}</p>
                              </td>
                              <td className="px-3 py-3 text-xs text-muted">{formatDate(s.created_at)}</td>
                              <td className="px-3 py-3"><StatusBadge status={s.approval_status} /></td>
                              <td className="px-3 py-3">
                                <button type="button" onClick={() => loadSellerDetail(s.id)} className="rounded-full border border-forest/20 px-3 py-1.5 text-xs font-semibold text-forest hover:bg-cream">
                                  Review
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  <div className="mt-4 flex items-center justify-between gap-3 text-xs text-muted">
                    <span>{sellerCount} result(s)</span>
                    <div className="flex items-center gap-2">
                      <button type="button" disabled={sellerPage <= 1} onClick={() => setSellerPage((p) => Math.max(1, p - 1))} className="rounded-full border border-forest/15 px-3 py-1.5 disabled:opacity-50">Prev</button>
                      <span>Page {sellerPage} / {sellerTotalPages}</span>
                      <button type="button" disabled={sellerPage >= sellerTotalPages} onClick={() => setSellerPage((p) => p + 1)} className="rounded-full border border-forest/15 px-3 py-1.5 disabled:opacity-50">Next</button>
                    </div>
                  </div>
                </div>
              )}

              {(selectedSellerId || detailLoading) && (
                <div className="rounded-2xl border border-forest/10 bg-white p-6">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-display text-xl font-semibold text-ink">Seller Application / Store Review</h3>
                      <p className="text-sm text-muted">Inspect details, take action, and monitor seller activity.</p>
                    </div>
                    <button type="button" onClick={() => { setSelectedSellerId(null); setSellerDetail(null); }} className="rounded-full border border-forest/15 p-2 text-muted hover:bg-cream" aria-label="Close details">
                      <X className="h-4 w-4" />
                    </button>
                  </div>

                  {detailLoading || !sellerDetail ? (
                    <div className="py-10"><LoadingSpinner label="Loading seller details..." /></div>
                  ) : (
                    <div className="mt-5 space-y-6">
                      <div className="grid gap-4 lg:grid-cols-2">
                        <div className="rounded-xl bg-cream/40 p-4">
                          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Store / Business</p>
                          <div className="mt-3 space-y-1 text-sm text-ink">
                            <p><span className="text-muted">Store name:</span> {sellerDetail.seller.business_name}</p>
                            <p><span className="text-muted">Owner:</span> {sellerDetail.seller.seller_name} ({sellerDetail.seller.username})</p>
                            <p><span className="text-muted">Email:</span> {sellerDetail.seller.email}</p>
                            <p><span className="text-muted">Phone:</span> {sellerDetail.seller.phone_number || '-'}</p>
                            <p><span className="text-muted">Business phone:</span> {sellerDetail.seller.business_phone || '-'}</p>
                            <p><span className="text-muted">Address:</span> {sellerDetail.seller.business_address || '-'}</p>
                            <p><span className="text-muted">Status:</span> <StatusBadge status={sellerDetail.seller.approval_status} /></p>
                            <p><span className="text-muted">Registered:</span> {formatDate(sellerDetail.seller.created_at)}</p>
                            <p><span className="text-muted">Reviewed:</span> {formatDate(sellerDetail.seller.reviewed_at)} {sellerDetail.seller.reviewed_by_username ? `by ${sellerDetail.seller.reviewed_by_username}` : ''}</p>
                            {sellerDetail.seller.rejection_reason && <p className="text-red-700"><span className="text-muted">Reason:</span> {sellerDetail.seller.rejection_reason}</p>}
                            {sellerDetail.seller.business_slug && (
                              <Link to={`/stores/${sellerDetail.seller.business_slug}`} className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-forest hover:underline">
                                <ExternalLink className="h-3.5 w-3.5" /> View public store
                              </Link>
                            )}
                          </div>
                        </div>
                        <div className="rounded-xl bg-cream/40 p-4">
                          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Stats (real data)</p>
                          <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
                            {[
                              ['Products', sellerDetail.stats.total_products],
                              ['Approved products', sellerDetail.stats.approved_products],
                              ['Pending products', sellerDetail.stats.pending_products],
                              ['Total orders', sellerDetail.stats.total_orders],
                              ['Pending orders', sellerDetail.stats.pending_orders],
                              ['Completed orders', sellerDetail.stats.completed_orders],
                              ['Cancelled orders', sellerDetail.stats.cancelled_orders],
                              ['Total sales', formatPrice(sellerDetail.stats.total_sales)],
                            ].map(([k, v]) => (
                              <div key={k} className="rounded-lg border border-forest/10 bg-white px-3 py-2">
                                <p className="text-[11px] uppercase tracking-wider text-muted">{k}</p>
                                <p className="font-semibold text-ink">{v}</p>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>

                      <div className="rounded-xl border border-forest/10 p-4">
                        <p className="text-xs font-semibold uppercase tracking-wider text-muted">Admin Actions</p>
                        <div className="mt-3 flex flex-wrap items-end gap-3">
                          <label className="block">
                            <span className="text-xs text-muted">Reason (required for reject/suspend)</span>
                            <input
                              type="text"
                              value={reasonDraft[`seller-${sellerDetail.seller.id}`] || ''}
                              onChange={(e) => setReasonDraft((prev) => ({ ...prev, [`seller-${sellerDetail.seller.id}`]: e.target.value }))}
                              className="mt-1 w-72 max-w-full rounded-xl border border-forest/15 bg-cream/35 px-3 py-2 text-sm focus:border-forest focus:outline-none"
                              placeholder="Reason / note"
                            />
                          </label>
                          {sellerDetail.seller.approval_status !== 'APPROVED' && (
                            <button type="button" onClick={() => handleSellerStatus(sellerDetail.seller.id, 'APPROVED')} className="inline-flex items-center gap-1 rounded-full bg-forest px-4 py-2 text-xs font-semibold text-cream hover:bg-forest-dark">
                              <Check className="h-3.5 w-3.5" /> Approve
                            </button>
                          )}
                          {sellerDetail.seller.approval_status !== 'REJECTED' && (
                            <button type="button" onClick={() => handleSellerStatus(sellerDetail.seller.id, 'REJECTED')} className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-4 py-2 text-xs font-semibold text-red-700 hover:bg-red-100">
                              <X className="h-3.5 w-3.5" /> Reject
                            </button>
                          )}
                          {sellerDetail.seller.approval_status !== 'SUSPENDED' && (
                            <button type="button" onClick={() => handleSellerStatus(sellerDetail.seller.id, 'SUSPENDED')} className="inline-flex items-center gap-1 rounded-full border border-stone-300 bg-stone-100 px-4 py-2 text-xs font-semibold text-stone-800 hover:bg-stone-200">
                              <Ban className="h-3.5 w-3.5" /> Suspend
                            </button>
                          )}
                          {sellerDetail.seller.approval_status === 'SUSPENDED' && (
                            <button type="button" onClick={() => handleSellerStatus(sellerDetail.seller.id, 'APPROVED')} className="inline-flex items-center gap-1 rounded-full bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800">
                              <Check className="h-3.5 w-3.5" /> Reactivate
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="rounded-xl border border-forest/10 p-4">
                        <p className="text-xs font-semibold uppercase tracking-wider text-muted">Send Administrative Notice</p>
                        <form onSubmit={handleSendNotice} className="mt-3 grid gap-3 sm:grid-cols-2">
                          <label className="block text-sm">
                            <span className="text-xs text-muted">Title</span>
                            <input value={noticeForm.title} onChange={(e) => setNoticeForm((p) => ({ ...p, title: e.target.value }))} className="mt-1 w-full rounded-xl border border-forest/15 px-3 py-2 text-sm focus:border-forest focus:outline-none" maxLength={200} required />
                          </label>
                          <label className="block text-sm">
                            <span className="text-xs text-muted">Type</span>
                            <select value={noticeForm.notice_type} onChange={(e) => setNoticeForm((p) => ({ ...p, notice_type: e.target.value }))} className="mt-1 w-full rounded-xl border border-forest/15 px-3 py-2 text-sm focus:border-forest focus:outline-none">
                              <option value="INFO">Information</option>
                              <option value="WARNING">Warning</option>
                              <option value="ACTION_REQUIRED">Action required</option>
                            </select>
                          </label>
                          <label className="block text-sm sm:col-span-2">
                            <span className="text-xs text-muted">Message</span>
                            <textarea value={noticeForm.message} onChange={(e) => setNoticeForm((p) => ({ ...p, message: e.target.value }))} rows={3} className="mt-1 w-full rounded-xl border border-forest/15 px-3 py-2 text-sm focus:border-forest focus:outline-none" required />
                          </label>
                          <div className="sm:col-span-2">
                            <button type="submit" disabled={noticeSending} className="inline-flex items-center gap-2 rounded-full bg-forest px-4 py-2 text-xs font-semibold text-cream disabled:opacity-60">
                              <Mail className="h-3.5 w-3.5" /> {noticeSending ? 'Sending...' : 'Send Notice'}
                            </button>
                            <span className="ml-3 text-xs text-muted">Notice is recorded first; a single recipient email is attempted only when a valid address is configured.</span>
                          </div>
                        </form>
                        {sellerDetail.notices?.length > 0 && (
                          <div className="mt-4 space-y-2">
                            {sellerDetail.notices.map((n) => (
                              <div key={n.id} className="rounded-lg border border-forest/10 bg-cream/30 px-3 py-2 text-sm">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="font-semibold text-ink">{n.title}</span>
                                  <span className="rounded-full border border-forest/10 bg-white px-2 py-0.5 text-[11px] text-muted">{n.notice_type}</span>
                                  <span className="text-xs text-muted">{formatDate(n.created_at)}</span>
                                </div>
                                <p className="mt-1 text-xs text-muted">{n.message}</p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      <div className="rounded-xl border border-forest/10 p-4">
                        <p className="text-xs font-semibold uppercase tracking-wider text-muted">Seller Products</p>
                        {sellerDetail.products?.length ? (
                          <div className="mt-3 overflow-x-auto">
                            <table className="min-w-full text-left text-xs">
                              <thead>
                                <tr className="border-b border-forest/10 uppercase text-muted">
                                  <th className="px-2 py-2">Product</th>
                                  <th className="px-2 py-2">Category</th>
                                  <th className="px-2 py-2">Price</th>
                                  <th className="px-2 py-2">Stock</th>
                                  <th className="px-2 py-2">Status</th>
                                  <th className="px-2 py-2">Created</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-forest/10">
                                {sellerDetail.products.map((p) => (
                                  <tr key={p.id}>
                                    <td className="px-2 py-2 font-medium text-ink">{p.name}</td>
                                    <td className="px-2 py-2 text-muted">{p.category_name || '-'}</td>
                                    <td className="px-2 py-2">{formatPrice(p.discount_price || p.price)}</td>
                                    <td className="px-2 py-2">{p.stock_quantity}</td>
                                    <td className="px-2 py-2"><StatusBadge status={p.approval_status} /></td>
                                    <td className="px-2 py-2 text-muted">{formatDate(p.created_at)}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ) : <p className="mt-2 text-sm text-muted">No products found for this seller.</p>}
                      </div>

                      <div className="grid gap-4 lg:grid-cols-2">
                        <div className="rounded-xl border border-forest/10 p-4">
                          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Recent Seller Orders</p>
                          {sellerDetail.orders?.length ? (
                            <div className="mt-3 space-y-2">
                              {sellerDetail.orders.map((o) => (
                                <div key={o.id} className="rounded-lg bg-cream/30 px-3 py-2 text-xs">
                                  <div className="flex justify-between gap-2"><span className="font-semibold text-ink">{o.suborder_number}</span><StatusBadge status={o.fulfillment_status} /></div>
                                  <p className="mt-1 text-muted">Order: {o.order_number} • {formatDate(o.created_at)} • {formatPrice(o.total_amount)}</p>
                                </div>
                              ))}
                            </div>
                          ) : <p className="mt-2 text-sm text-muted">No orders for this seller yet.</p>}
                        </div>
                        <div className="rounded-xl border border-forest/10 p-4">
                          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Customer Reviews</p>
                          {sellerDetail.product_reviews?.length ? (
                            <div className="mt-3 max-h-72 space-y-2 overflow-auto">
                              {sellerDetail.product_reviews.map((r) => (
                                <div key={r.id} className="rounded-lg bg-cream/30 px-3 py-2 text-xs">
                                  <div className="flex justify-between gap-2"><span className="font-semibold text-ink">{r.product_name || 'Product'}</span><span className="text-terracotta">{'★'.repeat(r.rating || 0)}</span></div>
                                  <p className="mt-1 text-muted">{r.comment || r.title || 'No comment.'}</p>
                                  <p className="mt-1 text-muted">By {r.username || 'Customer'} • {formatDate(r.created_at)}</p>
                                </div>
                              ))}
                            </div>
                          ) : <p className="mt-2 text-sm text-muted">No product reviews for this seller yet.</p>}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {activeTab === 'products' && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-forest/10 bg-white p-5">
                <div>
                  <p className="gn-eyebrow">Catalog Management</p>
                  <h2 className="mt-1 font-display text-2xl font-semibold text-ink">Manage Products</h2>
                  <p className="mt-1 text-sm text-muted">
                    {productCount} product(s) • {overview?.products?.pending ?? 0} awaiting approval. Add, edit and publish GreenNest or seller products.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button type="button" onClick={() => { loadProducts(); loadCore(); }} className="inline-flex items-center gap-2 rounded-full border border-forest/20 px-4 py-2.5 text-sm font-semibold text-ink hover:bg-cream disabled:opacity-60" disabled={productLoading}>
                    <RefreshCcw className="h-4 w-4" /> Refresh
                  </button>
                  <button type="button" onClick={openAddProduct} className="inline-flex items-center gap-2 rounded-full bg-forest px-5 py-2.5 text-sm font-semibold text-cream shadow-sm hover:bg-forest-dark">
                    <Plus className="h-4 w-4" /> Add Product
                  </button>
                </div>
              </div>

              <div className="flex flex-col gap-3 rounded-2xl border border-forest/10 bg-cream/25 p-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="flex flex-wrap gap-2">
                  {['', 'PENDING', 'APPROVED', 'REJECTED'].map((st) => (
                    <button key={st || 'ALL'} type="button" onClick={() => changeProductFilter(st)} className={`rounded-full px-4 py-1.5 text-xs font-semibold ${productFilter === st ? 'bg-forest text-cream' : 'border border-forest/15 bg-white text-ink hover:border-forest/40'}`}>
                      {st || 'All Products'}
                    </button>
                  ))}
                </div>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <form onSubmit={submitProductSearch} className="flex items-center gap-2">
                    <input
                      type="search"
                      value={productSearchInput}
                      onChange={(event) => setProductSearchInput(event.target.value)}
                      placeholder="Search name, SKU or store"
                      aria-label="Search products"
                      className="w-full rounded-xl border border-forest/15 bg-white px-3 py-2 text-xs text-ink focus:border-forest focus:outline-none sm:w-64"
                    />
                    <button type="submit" aria-label="Search products" className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-forest text-cream hover:bg-forest-dark">
                      <Search className="h-4 w-4" />
                    </button>
                  </form>
                  <select value={productSellerFilter} onChange={changeProductSeller} aria-label="Filter products by store" className="rounded-xl border border-forest/15 bg-white px-3 py-2 text-xs text-ink focus:border-forest focus:outline-none">
                    <option value="">All stores</option>
                    <option value="platform">GreenNest (platform-owned)</option>
                    {sellerOptions.map((option) => (
                      <option key={option.value} value={option.value}>{option.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              {(productSearch || productFilter || productSellerFilter) && (
                <button type="button" onClick={clearProductFilters} className="text-xs font-semibold text-terracotta hover:underline">Clear filters</button>
              )}

              {productListingState === 'loading' ? (
                <LoadingSpinner label="Loading products..." />
              ) : productListingState === 'empty' ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">No products match this filter. Try another filter or add a new product.</div>
              ) : (
                <div className="space-y-4">
                  {products.map((p) => {
                    const busy = productActionId === p.id;
                    return (
                      <article key={p.id} className="flex flex-col gap-4 rounded-2xl border border-forest/10 bg-white p-4 sm:flex-row sm:items-start">
                        <div className="h-20 w-20 shrink-0 overflow-hidden rounded-xl bg-cream-dark">
                          <PlantImage src={getPrimaryImage(p)} alt={p.name} className="h-full w-full" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="font-display text-lg font-semibold capitalize text-ink">{p.name}</h3>
                            <StatusBadge status={p.approval_status} />
                            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${p.is_active ? 'bg-emerald-100 text-emerald-900' : 'bg-stone-100 text-stone-700'}`}>
                              {p.is_active ? 'Active' : 'Deactivated'}
                            </span>
                            {p.is_featured && <span className="rounded-full bg-terracotta/15 px-2.5 py-0.5 text-xs font-semibold text-terracotta-dark">Featured</span>}
                          </div>
                          <p className="mt-1 text-xs text-muted">Store: <strong className="text-ink">{p.seller_store_name}</strong> • {p.category_name} • SKU: {p.sku} • Stock: {p.stock_quantity}</p>
                          <p className="mt-1 text-sm font-semibold text-forest">{formatPrice(p.discount_price || p.price)}</p>
                          {p.approval_status === 'REJECTED' && p.rejection_reason && (
                            <p className="mt-1 text-xs text-red-700">Reason: {p.rejection_reason}</p>
                          )}
                          <div className="mt-3 flex flex-wrap gap-2">
                            <button type="button" disabled={busy} onClick={() => openEditProduct(p)} className="inline-flex items-center gap-1 rounded-full border border-forest/20 px-3 py-1.5 text-xs font-semibold text-ink hover:bg-cream disabled:opacity-60"><Pencil className="h-3.5 w-3.5" /> Edit</button>
                            <button type="button" disabled={busy} onClick={() => handleProductAction(p, p.is_active ? 'deactivate' : 'activate')} className={`inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold disabled:opacity-60 ${p.is_active ? 'border border-red-200 bg-red-50 text-red-700 hover:bg-red-100' : 'bg-forest text-cream hover:bg-forest-dark'}`}>
                              {p.is_active ? <Ban className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                              {p.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                            <button type="button" disabled={busy} onClick={() => handleDeleteProduct(p)} className="inline-flex items-center gap-1 rounded-full border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-60"><Trash2 className="h-3.5 w-3.5" /> Delete</button>
                          </div>
                        </div>
                        <div className="flex w-full flex-col items-stretch gap-2 sm:w-64">
                          <input type="text" placeholder="Reason required to reject" value={reasonDraft[`product-${p.id}`] || ''} onChange={(e) => setReasonDraft((prev) => ({ ...prev, [`product-${p.id}`]: e.target.value }))} className="w-full rounded-xl border border-forest/15 bg-cream/35 px-3 py-1.5 text-xs focus:border-forest focus:outline-none" />
                          <div className="flex flex-wrap gap-2">
                            {p.approval_status !== 'APPROVED' && <button type="button" disabled={busy} onClick={() => handleProductAction(p, 'approve')} className="inline-flex items-center gap-1 rounded-full bg-forest px-3.5 py-1.5 text-xs font-semibold text-cream hover:bg-forest-dark disabled:opacity-60"><Check className="h-3.5 w-3.5" />Approve</button>}
                            {p.approval_status !== 'REJECTED' && <button type="button" disabled={busy} onClick={() => handleProductAction(p, 'reject')} className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-3.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-60"><X className="h-3.5 w-3.5" />Reject</button>}
                            <button type="button" disabled={busy} onClick={() => handleProductAction(p, p.is_featured ? 'unfeature' : 'feature')} className="rounded-full border border-forest/20 px-3 py-1.5 text-xs font-medium text-ink hover:bg-cream disabled:opacity-60">{p.is_featured ? 'Unfeature' : 'Feature'}</button>
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}

              {productTotalPages > 1 && (
                <div className="flex items-center justify-center gap-4 text-xs text-muted">
                  <button type="button" disabled={productPage <= 1 || productLoading} onClick={() => setProductPage((page) => Math.max(1, page - 1))} className="rounded-full border border-forest/15 px-3 py-1.5 font-semibold text-ink disabled:opacity-40">Previous</button>
                  <span>Page {productPage} of {productTotalPages}</span>
                  <button type="button" disabled={productPage >= productTotalPages || productLoading} onClick={() => setProductPage((page) => Math.min(productTotalPages, page + 1))} className="rounded-full border border-forest/15 px-3 py-1.5 font-semibold text-ink disabled:opacity-40">Next</button>
                </div>
              )}
            </div>
          )}

          {activeTab === 'categories' && (
            <div className="grid gap-8 lg:grid-cols-12">
              <div className="rounded-2xl border border-forest/10 bg-white p-6 lg:col-span-5">
                <h2 className="font-display text-xl font-semibold text-ink">Add Category</h2>
                <p className="mt-1 text-xs text-muted">Create categories that sellers can assign to products.</p>
                <form onSubmit={handleCreateCategory} className="mt-5 space-y-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Name *</label>
                    <input type="text" required value={catForm.name} onChange={(e) => setCatForm({ ...catForm, name: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3 py-2 text-sm focus:border-forest focus:outline-none" />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Description</label>
                    <textarea rows={3} value={catForm.description} onChange={(e) => setCatForm({ ...catForm, description: e.target.value })} className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3 py-2 text-sm focus:border-forest focus:outline-none" />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">Image URL (optional)</label>
                    <input type="url" value={catForm.image} onChange={(e) => setCatForm({ ...catForm, image: e.target.value })} placeholder="https://..." className="mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3 py-2 text-sm focus:border-forest focus:outline-none" />
                  </div>
                  <label className="flex items-center gap-2 text-sm text-ink">
                    <input type="checkbox" checked={catForm.is_active} onChange={(e) => setCatForm({ ...catForm, is_active: e.target.checked })} className="h-4 w-4 rounded border-forest/30 text-forest" />
                    Active (visible to sellers/customers)
                  </label>
                  <button type="submit" disabled={creatingCat} className="inline-flex items-center gap-2 rounded-full bg-forest px-5 py-2.5 text-sm font-semibold text-cream hover:bg-forest-dark disabled:opacity-60">
                    <Plus className="h-4 w-4" /> {creatingCat ? 'Creating...' : 'Create Category'}
                  </button>
                </form>
              </div>
              <div className="space-y-3 lg:col-span-7">
                {categories.length === 0 ? (
                  <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">No categories yet. Create one to get sellers started.</div>
                ) : (
                  categories.map((c) => (
                    <div key={c.id} className="flex items-center justify-between gap-4 rounded-2xl border border-forest/10 bg-white px-5 py-4">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="font-semibold text-ink">{c.name}</h3>
                          {!c.is_active && <span className="rounded-full bg-stone-100 px-2 py-0.5 text-xs text-stone-700">Inactive</span>}
                        </div>
                        <p className="truncate text-xs text-muted">{c.description || 'No description.'}</p>
                        <p className="mt-1 text-xs text-muted">{c.product_count ?? 0} product(s)</p>
                      </div>
                      <button type="button" onClick={() => handleToggleCategory(c)} className="shrink-0 rounded-full border border-forest/20 px-3.5 py-1.5 text-xs font-medium text-ink hover:bg-cream">
                        {c.is_active ? 'Disable' : 'Enable'}
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {activeTab === 'orders' && (
            <div className="space-y-4">
              <p className="text-sm text-muted">Monitor customer orders across the marketplace.</p>
              {orders.length === 0 ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">No orders have been placed yet.</div>
              ) : (
                <div className="space-y-3">
                  {orders.map((o) => (
                    <div key={o.id} className="rounded-2xl border border-forest/10 bg-white p-5">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="font-semibold text-ink">{o.order_number}</p>
                            <StatusBadge status={o.order_status} />
                            <span className="rounded-full bg-cream-dark px-2.5 py-0.5 text-xs font-medium text-ink">{o.payment_status}</span>
                          </div>
                          <p className="mt-1 text-xs text-muted">{o.shipping_full_name} • {o.shipping_city}, {o.shipping_state} • {formatDate(o.created_at)}</p>
                          <p className="mt-1 text-xs text-muted">{o.items?.length ?? 0} item(s) • {o.payment_method}</p>
                        </div>
                        <p className="font-display text-xl font-semibold text-forest">{formatPrice(o.total_amount)}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'users' && (
            <div className="space-y-5">
              <div className="flex flex-wrap gap-2">
                {[{ v: '', l: 'All Accounts' }, { v: 'CUSTOMER', l: 'Customers' }, { v: 'SELLER', l: 'Sellers' }, { v: 'ADMIN', l: 'Admins' }].map((opt) => (
                  <button key={opt.v || 'ALL'} type="button" onClick={() => setUserRoleFilter(opt.v)} className={`rounded-full px-4 py-1.5 text-xs font-semibold ${userRoleFilter === opt.v ? 'bg-forest text-cream' : 'border border-forest/15 bg-white text-ink hover:border-forest/40'}`}>
                    {opt.l}
                  </button>
                ))}
              </div>
              {users.length === 0 ? (
                <div className="rounded-2xl border border-forest/10 bg-white p-8 text-center text-sm text-muted">No users found for this filter.</div>
              ) : (
                <div className="overflow-x-auto rounded-2xl border border-forest/10 bg-white">
                  <table className="min-w-full text-left text-sm">
                    <thead className="bg-cream/60 text-xs uppercase tracking-wider text-muted">
                      <tr>
                        <th className="px-4 py-3">User</th>
                        <th className="px-4 py-3">Role</th>
                        <th className="px-4 py-3">Seller Status</th>
                        <th className="px-4 py-3">Active</th>
                        <th className="px-4 py-3">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-forest/10">
                      {users.map((u) => (
                        <tr key={u.id}>
                          <td className="px-4 py-3">
                            <p className="font-medium text-ink">{u.username}</p>
                            <p className="text-xs text-muted">{u.email}</p>
                            {u.business_name && <p className="text-xs text-forest">{u.business_name}</p>}
                          </td>
                          <td className="px-4 py-3 text-xs font-semibold text-ink">{u.role}</td>
                          <td className="px-4 py-3">{u.seller_status ? <StatusBadge status={u.seller_status} /> : <span className="text-xs text-muted">—</span>}</td>
                          <td className="px-4 py-3">
                            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${u.is_active ? 'bg-emerald-100 text-emerald-900' : 'bg-red-100 text-red-800'}`}>
                              {u.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            {u.role === 'ADMIN' ? (
                              <span className="text-xs text-muted">Protected</span>
                            ) : (
                              <button type="button" onClick={() => handleToggleUserActive(u)} className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${u.is_active ? 'border border-red-200 bg-red-50 text-red-700 hover:bg-red-100' : 'bg-forest text-cream hover:bg-forest-dark'}`}>
                                {u.is_active ? 'Deactivate' : 'Activate'}
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </main>
      </div>

      <Modal
        open={productModalOpen}
        onClose={closeProductModal}
        size="xl"
        title={editingProduct ? 'Edit Product' : 'Add Product'}
        subtitle="Manage GreenNest and seller products, pricing, botanical details and Cloudinary images."
      >
        {productDetailLoading ? (
          <LoadingSpinner label="Loading product details..." />
        ) : (
          <AdminProductForm
            key={editingProduct?.id || 'new-product'}
            product={editingProduct}
            categories={categories}
            sellerOptions={sellerOptions}
            saving={productSaving}
            onSave={handleSaveProduct}
            onCancel={closeProductModal}
          />
        )}
      </Modal>
    </div>
  );
}
