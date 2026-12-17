import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { getUserRoleFlags } from '../../utils/userRoles';
import LoadingSpinner from './LoadingSpinner';

export default function ProtectedRoute({ children, allowedRoles = null }) {
  const { user, isAuthenticated, loading } = useAuth();
  const { isAdmin, isSeller } = getUserRoleFlags(user);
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
      (allowedRoles.includes('ADMIN') && isAdmin) ||
      (allowedRoles.includes('SELLER') && isSeller);
    if (!hasAccess) {
      return <Navigate to={isAdmin ? '/admin/dashboard' : '/'} replace />;
    }
  }

  return children;
}
