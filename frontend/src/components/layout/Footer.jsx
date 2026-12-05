import { Link } from 'react-router-dom';
import { Leaf } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="border-t border-forest/10 bg-forest text-cream/90">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-4 lg:px-8">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-sage/20 text-sage">
              <Leaf className="h-4 w-4" />
            </span>
            <span className="font-display text-lg font-semibold text-white">GreenNest</span>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-cream/75">
            Curated indoor and outdoor botanicals grown with care, packed safely, and delivered to your doorstep.
          </p>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-widest text-sage">Explore</h3>
          <ul className="mt-3 space-y-2 text-sm text-cream/80">
            <li>
              <Link to="/products" className="hover:text-white">All Plants</Link>
            </li>
            <li>
              <Link to="/categories" className="hover:text-white">Categories</Link>
            </li>
            <li>
              <Link to="/products?featured=true" className="hover:text-white">Featured Picks</Link>
            </li>
            <li>
              <Link to="/seller/register" className="hover:text-white">Sell on GreenNest</Link>
            </li>
          </ul>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-widest text-sage">Customer Care</h3>
          <ul className="mt-3 space-y-2 text-sm text-cream/80">
            <li>
              <Link to="/cart" className="hover:text-white">Shopping Cart</Link>
            </li>
            <li>
              <Link to="/wishlist" className="hover:text-white">Saved Wishlist</Link>
            </li>
            <li>
              <Link to="/profile" className="hover:text-white">My Account</Link>
            </li>
          </ul>
        </div>

        <div>
          <h3 className="text-xs font-semibold uppercase tracking-widest text-sage">Our Promise</h3>
          <p className="mt-3 text-sm leading-relaxed text-cream/75">
            Every plant includes care guidance tailored to light, watering, and pet safety so your home thrives.
          </p>
        </div>
      </div>

      <div className="border-t border-white/10 py-5 text-center text-xs text-cream/60">
        © {new Date().getFullYear()} GreenNest Botanical Nursery. Grown for mindful living.
      </div>
    </footer>
  );
}
