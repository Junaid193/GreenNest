import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { Heart, Leaf, LogOut, MapPin, Menu, Package, Search, Shield, ShoppingBag, Store, User, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useWishlist } from '../../context/WishlistContext';

export default function Navbar() {
  const { isAuthenticated, user, logout } = useAuth();
  const { totalItems } = useCart();
  const { count: wishlistCount } = useWishlist();
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleSearch = (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setMobileOpen(false);
    navigate(`/search?q=${encodeURIComponent(trimmed)}`);
  };

  const navLinkClass = ({ isActive }) =>
    `text-sm font-medium transition ${
      isActive ? 'text-forest underline decoration-terracotta decoration-2 underline-offset-4' : 'text-ink/80 hover:text-forest'
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-forest/10 bg-cream/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
        {/* Brand */}
        <Link to="/" className="flex items-center gap-2.5 text-forest">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-forest text-cream shadow-sm">
            <Leaf className="h-5 w-5" />
          </span>
          <div>
            <span className="font-display text-xl font-semibold tracking-tight text-forest">
              GreenNest
            </span>
            <span className="hidden text-[11px] font-medium uppercase tracking-widest text-muted sm:block">
              Botanical Nursery
            </span>
          </div>
        </Link>

        {/* Desktop Nav */}
        <nav className="hidden items-center gap-7 md:flex">
          <NavLink to="/" end className={navLinkClass}>
            Home
          </NavLink>
          <NavLink to="/products" className={navLinkClass}>
            All Plants
          </NavLink>
          <NavLink to="/categories" className={navLinkClass}>
            Categories
          </NavLink>
          {(!isAuthenticated || (user?.role === 'CUSTOMER' && !user?.is_admin)) && (
            <NavLink to="/seller/register" className={navLinkClass}>
              Become a Seller
            </NavLink>
          )}
          {isAuthenticated && user?.role === 'SELLER' && (
            <NavLink to="/seller/dashboard" className={navLinkClass}>
              Seller Hub
            </NavLink>
          )}
          {isAuthenticated && (user?.role === 'ADMIN' || user?.is_admin) && (
            <NavLink to="/admin/dashboard" className={navLinkClass}>
              Admin Dashboard
            </NavLink>
          )}
        </nav>

        {/* Desktop Search */}
        <form onSubmit={handleSearch} className="hidden max-w-xs flex-1 lg:flex">
          <div className="relative w-full">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-muted" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search snake plant, ferns..."
              className="w-full rounded-full border border-forest/15 bg-white py-2 pr-4 pl-10 text-sm text-ink placeholder:text-muted/70 focus:border-forest focus:outline-none"
            />
          </div>
        </form>

        {/* Actions */}
        <div className="flex items-center gap-2 sm:gap-3">
          <Link
            to="/wishlist"
            aria-label="Wishlist"
            className="relative flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-cream-dark hover:text-forest"
          >
            <Heart className="h-5 w-5" />
            {isAuthenticated && wishlistCount > 0 && (
              <span className="absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-terracotta px-1 text-[10px] font-bold text-white">
                {wishlistCount}
              </span>
            )}
          </Link>

          <Link
            to="/cart"
            aria-label="Shopping Cart"
            className="relative flex h-10 w-10 items-center justify-center rounded-full text-ink transition hover:bg-cream-dark hover:text-forest"
          >
            <ShoppingBag className="h-5 w-5" />
            {isAuthenticated && totalItems > 0 && (
              <span className="absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-forest px-1 text-[10px] font-bold text-cream">
                {totalItems}
              </span>
            )}
          </Link>

          {isAuthenticated ? (
            <div className="hidden items-center gap-2 md:flex">
              {user?.role === 'SELLER' && (
                <Link
                  to="/seller/dashboard"
                  className="inline-flex items-center gap-1.5 rounded-full bg-sage/25 px-3 py-1.5 text-sm font-semibold text-forest hover:bg-sage/40"
                >
                  <Store className="h-4 w-4" />
                  <span className="hidden xl:inline">Seller Hub</span>
                </Link>
              )}
              {(user?.role === 'ADMIN' || user?.is_admin) && (
                <Link
                  to="/admin/dashboard"
                  className="inline-flex items-center gap-1.5 rounded-full bg-terracotta/15 px-3 py-1.5 text-sm font-semibold text-terracotta-dark hover:bg-terracotta/25"
                >
                  <Shield className="h-4 w-4" />
                  <span className="hidden xl:inline">Admin</span>
                </Link>
              )}
              <Link
                to="/orders"
                title="My Orders"
                className="inline-flex items-center gap-1.5 rounded-full border border-forest/15 bg-white px-3 py-1.5 text-sm font-medium text-ink transition hover:border-forest/35 hover:text-forest"
              >
                <Package className="h-4 w-4 text-forest" />
                <span className="hidden lg:inline">Orders</span>
              </Link>
              <Link
                to="/addresses"
                title="Saved Addresses"
                className="inline-flex items-center gap-1.5 rounded-full border border-forest/15 bg-white px-3 py-1.5 text-sm font-medium text-ink transition hover:border-forest/35 hover:text-forest"
              >
                <MapPin className="h-4 w-4 text-terracotta" />
                <span className="hidden lg:inline">Addresses</span>
              </Link>
              <Link
                to="/profile"
                className="inline-flex items-center gap-2 rounded-full border border-forest/15 bg-white px-3.5 py-1.5 text-sm font-medium text-forest transition hover:border-forest/35"
              >
                <User className="h-4 w-4" />
                <span className="max-w-24 truncate">{user?.username}</span>
              </Link>
              <button
                type="button"
                onClick={logout}
                title="Sign out"
                aria-label="Sign out"
                className="flex h-9 w-9 items-center justify-center rounded-full text-muted transition hover:bg-cream-dark hover:text-terracotta-dark"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <div className="hidden items-center gap-2 md:flex">
              <Link
                to="/login"
                className="rounded-full px-4 py-2 text-sm font-medium text-forest transition hover:bg-cream-dark"
              >
                Sign In
              </Link>
              <Link
                to="/register"
                className="rounded-full bg-forest px-4 py-2 text-sm font-medium text-cream transition hover:bg-forest-dark"
              >
                Join
              </Link>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            aria-label="Toggle navigation menu"
            className="flex h-10 w-10 items-center justify-center rounded-full text-ink hover:bg-cream-dark md:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Menu */}
      {mobileOpen && (
        <div className="border-t border-forest/10 bg-cream px-4 py-4 md:hidden">
          <form onSubmit={handleSearch} className="mb-4">
            <div className="relative">
              <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-muted" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search plants..."
                className="w-full rounded-full border border-forest/15 bg-white py-2 pr-4 pl-10 text-sm focus:border-forest focus:outline-none"
              />
            </div>
          </form>
          <div className="flex flex-col gap-3">
            <Link to="/" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-ink">
              Home
            </Link>
            <Link to="/products" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-ink">
              All Plants
            </Link>
            <Link to="/categories" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-ink">
              Categories
            </Link>
            {(!isAuthenticated || (user?.role === 'CUSTOMER' && !user?.is_admin)) && (
              <Link to="/seller/register" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-forest">
                Become a Seller
              </Link>
            )}
            {isAuthenticated && user?.role === 'SELLER' && (
              <Link to="/seller/dashboard" onClick={() => setMobileOpen(false)} className="text-sm font-semibold text-forest">
                Seller Dashboard
              </Link>
            )}
            {isAuthenticated && (user?.role === 'ADMIN' || user?.is_admin) && (
              <Link to="/admin/dashboard" onClick={() => setMobileOpen(false)} className="text-sm font-semibold text-terracotta-dark">
                Admin Dashboard
              </Link>
            )}
            <hr className="border-forest/10" />
            {isAuthenticated ? (
              <>
                <Link to="/orders" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-ink">
                  My Orders
                </Link>
                <Link to="/addresses" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-ink">
                  Saved Addresses
                </Link>
                <Link to="/profile" onClick={() => setMobileOpen(false)} className="text-sm font-medium text-forest">
                  Account ({user?.username})
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setMobileOpen(false);
                  }}
                  className="text-left text-sm font-medium text-terracotta-dark"
                >
                  Sign Out
                </button>
              </>
            ) : (
              <div className="flex gap-3 pt-1">
                <Link
                  to="/login"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 rounded-full border border-forest/20 py-2 text-center text-sm font-medium text-forest"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 rounded-full bg-forest py-2 text-center text-sm font-medium text-cream"
                >
                  Join
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
