import { Link, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Navbar from './Navbar';
import Footer from './Footer';

export default function StoreLayout() {
  const { isAuthenticated, user } = useAuth();
  const location = useLocation();
  const showPhoneNotice =
    isAuthenticated &&
    Boolean(user?.requires_phone_number) &&
    location.pathname !== '/profile' &&
    location.pathname !== '/checkout';

  return (
    <div className="flex min-h-screen flex-col bg-cream text-ink">
      <Navbar />
      {showPhoneNotice && (
        <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs text-amber-900">
          Please add a mobile number to your profile before placing an order.{' '}
          <Link to="/profile" className="font-semibold text-forest underline hover:text-forest-dark">
            Update Mobile Number
          </Link>
        </div>
      )}
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
