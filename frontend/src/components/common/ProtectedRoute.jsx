import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import LoadingSpinner from './LoadingSpinner';

export default function ProtectedRoute({ children, allowedRoles = null }) {
  const { user, isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="py-24">
        <LoadingSpinner label="Checking your session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (Array.isArray(allowedRoles)) {
    const hasAccess =
      allowedRoles.includes(user?.role) ||
      (allowedRoles.includes('ADMIN') && Boolean(user?.is_admin));
    if (!hasAccess) {
      return <Navigate to="/" replace />;
    }
  }

  return children;
}
