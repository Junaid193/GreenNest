import { useEffect } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import Navbar from './Navbar';
import Footer from './Footer';

export default function StoreLayout() {
  const { isAuthenticated, user } = useAuth();
  const location = useLocation();

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
  }, [location.pathname, location.search]);
  const showPhoneNotice =
    isAuthenticated &&
    Boolean(user?.requires_phone_number) &&
    location.pathname !== '/profile' &&
    location.pathname !== '/checkout';

  return (
    <div className="flex min-h-screen flex-col bg-[#F5F0E5] text-[#252B23]">
      <Navbar />
      {showPhoneNotice && (
        <div className="border-b border-[#C89B55]/30 bg-[#F3EFE6] px-4 py-2 text-center text-xs text-[#252B23]">
          Please add a mobile number to your profile before placing an order.{' '}
          <Link to="/profile" className="font-semibold text-[#123D25] underline hover:text-[#1B472A]">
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
