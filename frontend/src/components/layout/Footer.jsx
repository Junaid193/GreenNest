import { Link } from 'react-router-dom';
import { Leaf, ShieldCheck, Sprout, Truck } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="border-t border-[#123D25]/10 bg-[#123D25] text-[#F5F0E5]">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-14 sm:grid-cols-2 sm:px-6 lg:grid-cols-4 lg:px-8">
        <div>
          <Link to="/" className="inline-flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-white/10 text-[#C89B55]">
              <Leaf className="h-5 w-5" />
            </span>
            <div>
              <span className="block font-display text-xl font-bold text-white">GreenNest</span>
              <span className="block text-[11px] font-medium text-[#F5F0E5]/70">
                Online Plant Nursery
              </span>
            </div>
          </Link>
          <p className="mt-4 text-sm leading-relaxed text-[#F5F0E5]/75">
            Hand-nurtured indoor and outdoor plants grown by verified nurseries and delivered safely to brighten your home.
          </p>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C89B55]">
            Shop Plants
          </h3>
          <ul className="mt-4 space-y-2.5 text-sm text-[#F5F0E5]/80">
            <li>
              <Link to="/products" className="transition hover:text-white">
                All Plants
              </Link>
            </li>
            <li>
              <Link to="/categories" className="transition hover:text-white">
                Browse Categories
              </Link>
            </li>
            <li>
              <Link to="/products?featured=true" className="transition hover:text-white">
                Featured Picks
              </Link>
            </li>
            <li>
              <Link to="/search" className="transition hover:text-white">
                Search Catalog
              </Link>
            </li>
            <li>
              <Link to="/seller/register" className="transition hover:text-white">
                Become a Seller
              </Link>
            </li>
          </ul>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C89B55]">
            Customer Care
          </h3>
          <ul className="mt-4 space-y-2.5 text-sm text-[#F5F0E5]/80">
            <li>
              <Link to="/profile" className="transition hover:text-white">
                My Account
              </Link>
            </li>
            <li>
              <Link to="/orders" className="transition hover:text-white">
                Track My Orders
              </Link>
            </li>
            <li>
              <Link to="/cart" className="transition hover:text-white">
                Shopping Cart
              </Link>
            </li>
            <li>
              <Link to="/wishlist" className="transition hover:text-white">
                Saved Wishlist
              </Link>
            </li>
            <li>
              <Link to="/addresses" className="transition hover:text-white">
                Saved Addresses
              </Link>
            </li>
          </ul>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C89B55]">
            Nursery Promise
          </h3>
          <ul className="mt-4 space-y-3 text-sm text-[#F5F0E5]/80">
            <li className="flex items-start gap-2.5">
              <Sprout className="mt-0.5 h-4 w-4 shrink-0 text-[#78966A]" />
              <span>Healthy &amp; certified botanicals with clear care notes.</span>
            </li>
            <li className="flex items-start gap-2.5">
              <Truck className="mt-0.5 h-4 w-4 shrink-0 text-[#78966A]" />
              <span>Breathable, cushioned packaging for safe doorstep transit.</span>
            </li>
            <li className="flex items-start gap-2.5">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#78966A]" />
              <span>Secure Razorpay online checkout &amp; Cash on Delivery.</span>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t border-white/10">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 px-4 py-5 text-xs text-[#F5F0E5]/65 sm:flex-row sm:px-6 lg:px-8">
          <p>© {new Date().getFullYear()} GreenNest Online Plant Nursery. All rights reserved.</p>
          <div className="flex items-center gap-5">
            <Link to="/about" className="transition hover:text-white">
              About Us
            </Link>
            <Link to="/contact" className="transition hover:text-white">
              Contact
            </Link>
            <Link to="/products" className="transition hover:text-white">
              Shop
            </Link>
          </div>
        </div>
      </div>
    </footer>
  );
}
