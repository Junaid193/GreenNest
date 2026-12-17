export function getUserRoleFlags(profile) {
  // Superadmin = Django superuser (backend also treats this as admin access).
  // is_admin is provided by the backend profile endpoint (role ADMIN or superuser).
  const isSuperAdmin = Boolean(profile?.is_superuser || profile?.is_superadmin);
  const isAdmin = isSuperAdmin || profile?.role === 'ADMIN' || Boolean(profile?.is_admin);

  // Admin access always wins for dashboard routing. Seller Hub nav is only for
  // non-admin accounts that hold the seller role (prevents superadmin misrouting).
  const isSeller = !isAdmin && profile?.role === 'SELLER';
  const isApprovedSeller = isSeller && profile?.seller_status === 'APPROVED';

  return { isSuperAdmin, isAdmin, isSeller, isApprovedSeller };
}

export function getDashboardPath(profile) {
  const flags = getUserRoleFlags(profile);
  if (flags.isAdmin) return '/admin/dashboard';
  if (flags.isSeller) return '/seller/dashboard';
  return '/';
}

export function canAccessPath(profile, path) {
  if (!path) return true;
  const flags = getUserRoleFlags(profile);
  if (path.startsWith('/admin')) return flags.isAdmin;
  if (path.startsWith('/seller')) return flags.isSeller;
  return true;
}
