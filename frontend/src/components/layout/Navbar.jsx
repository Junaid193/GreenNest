import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  ChevronDown,
  Heart,
  Leaf,
  LogOut,
  MapPin,
  Menu,
  Package,
  Shield,
  ShoppingCart,
  Store,
  User,
  X,
} from 'lucide-react';
import { catalogService } from '../../api/catalogService';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useWishlist } from '../../context/WishlistContext';
import SearchBar from '../common/SearchBar';

export default function Navbar() {
  const { isAuthenticated, user, logout } = useAuth();
  const { totalItems } = useCart();
  const { count: wishlistCount } = useWishlist();
  const navigate = useNavigate();
  const location = useLocation();

  const [categories, setCategories] = useState([]);
  const [openMenu, setOpenMenu] = useState(null); // 'plants' | 'categories' | 'account' | null
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const navRef = useRef(null);

  useEffect(() => {
    let active = true;
    catalogService
      .getCategories()
      .then((res) => {
        if (active) setCategories(res.items || []);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    setOpenMenu(null);
    setMobileOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {
    const handleOutside = (e) => {
      if (navRef.current && !navRef.current.contains(e.target)) {
        setOpenMenu(null);
      }
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    window.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      window.removeEventListener('keydown', handleEsc);
    };
  }, []);

  const handleSearchSubmit = (trimmed) => {
    if (!trimmed) return;
    setMobileOpen(false);
    setOpenMenu(null);
    navigate(`/search?q=${encodeURIComponent(trimmed)}`);
  };

  const navLinkClass = ({ isActive }) =>
    `relative py-1 text-sm font-medium transition ${
      isActive
        ? 'text-[#123D25] after:absolute after:right-0 after:bottom-0 after:left-0 after:h-[2px] after:rounded-full after:bg-[#123D25]'
        : 'text-[#252B23]/80 hover:text-[#123D25]'
    }`;

  const isSeller = isAuthenticated && user?.role === 'SELLER';
  const isAdmin = isAuthenticated && (user?.role === 'ADMIN' || user?.is_admin);
  const canApplySeller = !isAuthenticated || (user?.role === 'CUSTOMER' && !user?.is_admin);

  return (
    <header
      ref={navRef}
      className="sticky top-0 z-40 border-b border-[#252B23]/8 bg-white/95 backdrop-blur-md"
    >
      <div className="mx-auto flex max-w-[84rem] items-center gap-2 px-4 py-3 sm:gap-3 sm:px-6 sm:py-3.5 lg:gap-4 lg:px-8">
        {/* Brand */}
        <Link to="/" className="flex shrink-0 items-center gap-2 sm:gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#123D25]/10 text-[#123D25] sm:h-9 sm:w-9">
            <Leaf className="h-4 w-4 fill-[#123D25]/15 sm:h-5 sm:w-5" />
          </span>
          <div className="leading-tight">
            <span className="block font-display text-[18px] font-bold tracking-tight text-[#123D25] sm:text-[21px]">
              GreenNest
            </span>
            <span className="hidden text-[11px] font-medium text-[#77736A] sm:block">
              Online Plant Nursery
            </span>
          </div>
        </Link>

        {/* Search: always beside the logo, flexible width */}
        <div className="min-w-0 flex-1 lg:max-w-[26rem]">
          <SearchBar
            value={searchQuery}
            onChange={setSearchQuery}
            onSubmit={handleSearchSubmit}
            placeholder="Search plants..."
            size="sm"
          />
        </div>

        {/* Desktop Nav */}
        <nav
          aria-label="Main navigation"
          className="hidden shrink-0 items-center gap-6 lg:ml-auto lg:flex xl:gap-7"
        >
          <NavLink to="/" end className={navLinkClass}>
            Home
          </NavLink>

          {/* Plants Dropdown */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setOpenMenu((m) => (m === 'plants' ? null : 'plants'))}
              aria-expanded={openMenu === 'plants'}
              className={`inline-flex items-center gap-1 py-1 text-sm font-medium transition ${
                location.pathname.startsWith('/products')
                  ? 'text-[#123D25]'
                  : 'text-[#252B23]/80 hover:text-[#123D25]'
              }`}
            >
              <span>Plants</span>
              <ChevronDown
                className={`h-3.5 w-3.5 transition ${openMenu === 'plants' ? 'rotate-180' : ''}`}
              />
            </button>

            {openMenu === 'plants' && (
              <div className="absolute top-full left-0 mt-3 w-52 rounded-2xl border border-[#252B23]/10 bg-white p-2 shadow-[0_14px_34px_rgba(18,61,37,0.12)]">
                <Link
                  to="/products"
                  className="block rounded-xl px-3.5 py-2 text-sm font-medium text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                >
                  All Plants
                </Link>
                <Link
                  to="/products?featured=true"
                  className="block rounded-xl px-3.5 py-2 text-sm font-medium text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                >
                  Featured Picks
                </Link>
                <Link
                  to="/products?suitability=INDOOR"
                  className="block rounded-xl px-3.5 py-2 text-sm font-medium text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                >
                  Indoor Plants
                </Link>
                <Link
                  to="/products?suitability=OUTDOOR"
                  className="block rounded-xl px-3.5 py-2 text-sm font-medium text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                >
                  Outdoor Plants
                </Link>
                <Link
                  to="/products?pet_safe=true"
                  className="block rounded-xl px-3.5 py-2 text-sm font-medium text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                >
                  Pet-Friendly Plants
                </Link>
              </div>
            )}
          </div>

          {/* Categories Dropdown */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setOpenMenu((m) => (m === 'categories' ? null : 'categories'))}
              aria-expanded={openMenu === 'categories'}
              className={`inline-flex items-center gap-1 py-1 text-sm font-medium transition ${
                location.pathname.startsWith('/categories')
                  ? 'text-[#123D25]'
                  : 'text-[#252B23]/80 hover:text-[#123D25]'
              }`}
            >
              <span>Categories</span>
              <ChevronDown
                className={`h-3.5 w-3.5 transition ${openMenu === 'categories' ? 'rotate-180' : ''}`}
              />
            </button>

            {openMenu === 'categories' && (
              <div className="absolute top-full left-0 mt-3 w-60 rounded-2xl border border-[#252B23]/10 bg-white p-2 shadow-[0_14px_34px_rgba(18,61,37,0.12)]">
                <Link
                  to="/categories"
                  className="block rounded-xl px-3.5 py-2 text-sm font-semibold text-[#123D25] transition hover:bg-[#F5F0E5]"
                >
                  All Categories
                </Link>
                {categories.length > 0 && <div className="my-1 border-t border-[#252B23]/8" />}
                <div className="max-h-64 overflow-y-auto">
                  {categories.map((cat) => (
                    <Link
                      key={cat.id}
                      to={`/categories/${cat.slug}`}
                      className="flex items-center justify-between rounded-xl px-3.5 py-2 text-sm text-[#252B23] capitalize transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                    >
                      <span className="truncate">{cat.name}</span>
                      <span className="ml-2 text-xs text-[#77736A]">{cat.product_count}</span>
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>

          <NavLink to="/about" className={navLinkClass}>
            About
          </NavLink>
          <NavLink to="/contact" className={navLinkClass}>
            Contact
          </NavLink>
        </nav>

        {/* Right Controls: Actions */}
        <div className="ml-auto flex shrink-0 items-center gap-1 sm:gap-2 lg:ml-0">
          {isSeller && (
            <Link
              to="/seller/dashboard"
              className="hidden items-center gap-1.5 rounded-full bg-[#F3EFE6] px-3 py-1.5 text-xs font-semibold text-[#123D25] transition hover:bg-[#EAE3D3] xl:inline-flex"
            >
              <Store className="h-3.5 w-3.5" />
              Seller Hub
            </Link>
          )}
          {isAdmin && (
            <Link
              to="/admin/dashboard"
              className="hidden items-center gap-1.5 rounded-full bg-[#C89B55]/15 px-3 py-1.5 text-xs font-semibold text-[#B08440] transition hover:bg-[#C89B55]/25 xl:inline-flex"
            >
              <Shield className="h-3.5 w-3.5" />
              Admin
            </Link>
          )}

          <Link
            to="/wishlist"
            aria-label="Wishlist"
            className="relative hidden h-9 w-9 items-center justify-center rounded-full text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25] sm:flex"
          >
            <Heart className="h-[19px] w-[19px]" />
            {isAuthenticated && wishlistCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#C89B55] px-1 text-[10px] font-bold text-white">
                {wishlistCount}
              </span>
            )}
          </Link>

          <Link
            to="/cart"
            aria-label="Shopping Cart"
            className="relative flex h-9 w-9 items-center justify-center rounded-full text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
          >
            <ShoppingCart className="h-[19px] w-[19px]" />
            {isAuthenticated && totalItems > 0 && (
              <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#123D25] px-1 text-[10px] font-bold text-white">
                {totalItems}
              </span>
            )}
          </Link>

          {/* Account Menu */}
          <div className="relative hidden md:block">
            <button
              type="button"
              onClick={() => setOpenMenu((m) => (m === 'account' ? null : 'account'))}
              aria-label="Account menu"
              aria-expanded={openMenu === 'account'}
              className="flex h-9 w-9 items-center justify-center rounded-full border border-[#252B23]/12 bg-white text-[#252B23] transition hover:border-[#123D25] hover:bg-[#F5F0E5] hover:text-[#123D25]"
            >
              <User className="h-[18px] w-[18px]" />
            </button>

            {openMenu === 'account' && (
              <div className="absolute top-full right-0 mt-3 w-60 rounded-2xl border border-[#252B23]/10 bg-white p-2 shadow-[0_14px_34px_rgba(18,61,37,0.12)]">
                {isAuthenticated ? (
                  <>
                    <div className="border-b border-[#252B23]/8 px-3.5 py-2.5">
                      <p className="truncate text-sm font-semibold text-[#252B23]">
                        {user?.username}
                      </p>
                      <p className="truncate text-xs text-[#77736A]">{user?.email}</p>
                    </div>
                    <div className="py-1">
                      <Link
                        to="/profile"
                        className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                      >
                        <User className="h-4 w-4 text-[#78966A]" />
                        My Account
                      </Link>
                      <Link
                        to="/orders"
                        className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                      >
                        <Package className="h-4 w-4 text-[#78966A]" />
                        My Orders
                      </Link>
                      <Link
                        to="/addresses"
                        className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm text-[#252B23] transition hover:bg-[#F5F0E5] hover:text-[#123D25]"
                      >
                        <MapPin className="h-4 w-4 text-[#C89B55]" />
                        Saved Addresses
                      </Link>
                      {isSeller && (
                        <Link
                          to="/seller/dashboard"
                          className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-semibold text-[#123D25] transition hover:bg-[#F5F0E5]"
                        >
                          <Store className="h-4 w-4" />
                          Seller Dashboard
                        </Link>
                      )}
                      {isAdmin && (
                        <Link
                          to="/admin/dashboard"
                          className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-semibold text-[#B08440] transition hover:bg-[#F5F0E5]"
                        >
                          <Shield className="h-4 w-4" />
                          Admin Dashboard
                        </Link>
                      )}
                      {canApplySeller && (
                        <Link
                          to="/seller/register"
                          className="flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm text-[#123D25] transition hover:bg-[#F5F0E5]"
                        >
                          <Store className="h-4 w-4 text-[#78966A]" />
                          Become a Seller
                        </Link>
                      )}
                    </div>
                    <div className="border-t border-[#252B23]/8 pt-1">
                      <button
                        type="button"
                        onClick={() => {
                          logout();
                          setOpenMenu(null);
                        }}
                        className="flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2 text-left text-sm font-medium text-red-700 transition hover:bg-red-50"
                      >
                        <LogOut className="h-4 w-4" />
                        Sign Out
                      </button>
                    </div>
                  </>
                ) : (
                  <div className="space-y-1.5 p-1.5">
                    <Link
                      to="/login"
                      className="block rounded-full bg-[#123D25] px-4 py-2 text-center text-sm font-semibold text-white transition hover:bg-[#1B472A]"
                    >
                      Sign In
                    </Link>
                    <Link
                      to="/register"
                      className="block rounded-full border border-[#252B23]/15 px-4 py-2 text-center text-sm font-medium text-[#252B23] transition hover:border-[#123D25] hover:text-[#123D25]"
                    >
                      Create Account
                    </Link>
                    <Link
                      to="/seller/register"
                      className="block rounded-xl px-3 py-1.5 text-center text-xs font-medium text-[#77736A] transition hover:text-[#123D25]"
                    >
                      Sell on GreenNest
                    </Link>
                  </div>
                )}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            className="flex h-9 w-9 items-center justify-center rounded-full text-[#252B23] hover:bg-[#F5F0E5] lg:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile & Tablet Drawer */}
      {mobileOpen && (
        <div className="border-t border-[#252B23]/10 bg-white px-4 py-4 lg:hidden">
          <div className="flex flex-col gap-1">
            <Link
              to="/"
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
            >
              Home
            </Link>
            <Link
              to="/products"
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
            >
              Plants
            </Link>
            <Link
              to="/categories"
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
            >
              Categories
            </Link>
            <Link
              to="/about"
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
            >
              About
            </Link>
            <Link
              to="/contact"
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
            >
              Contact
            </Link>
            <Link
              to="/wishlist"
              className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
            >
              Wishlist
            </Link>

            {canApplySeller && (
              <Link
                to="/seller/register"
                className="rounded-xl px-3 py-2 text-sm font-medium text-[#123D25] hover:bg-[#F5F0E5]"
              >
                Become a Seller
              </Link>
            )}
            {isSeller && (
              <Link
                to="/seller/dashboard"
                className="rounded-xl px-3 py-2 text-sm font-semibold text-[#123D25] hover:bg-[#F5F0E5]"
              >
                Seller Hub
              </Link>
            )}
            {isAdmin && (
              <Link
                to="/admin/dashboard"
                className="rounded-xl px-3 py-2 text-sm font-semibold text-[#B08440] hover:bg-[#F5F0E5]"
              >
                Admin Dashboard
              </Link>
            )}

            <hr className="my-2 border-[#252B23]/10" />

            {isAuthenticated ? (
              <>
                <Link
                  to="/orders"
                  className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
                >
                  My Orders
                </Link>
                <Link
                  to="/addresses"
                  className="rounded-xl px-3 py-2 text-sm font-medium text-[#252B23] hover:bg-[#F5F0E5]"
                >
                  Saved Addresses
                </Link>
                <Link
                  to="/profile"
                  className="rounded-xl px-3 py-2 text-sm font-medium text-[#123D25] hover:bg-[#F5F0E5]"
                >
                  Account ({user?.username})
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setMobileOpen(false);
                  }}
                  className="rounded-xl px-3 py-2 text-left text-sm font-medium text-red-700 hover:bg-red-50"
                >
                  Sign Out
                </button>
              </>
            ) : (
              <div className="flex gap-3 pt-2">
                <Link
                  to="/login"
                  className="flex-1 rounded-full border border-[#252B23]/20 py-2.5 text-center text-sm font-medium text-[#252B23]"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="flex-1 rounded-full bg-[#123D25] py-2.5 text-center text-sm font-semibold text-white"
                >
                  Create Account
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
