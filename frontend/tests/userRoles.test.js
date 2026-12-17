import test from 'node:test';
import assert from 'node:assert/strict';

import {
  canAccessPath,
  getDashboardPath,
  getUserRoleFlags,
} from '../src/utils/userRoles.js';

test('a Django superuser with seller role is treated as superadmin', () => {
  const flags = getUserRoleFlags({
    role: 'SELLER',
    is_admin: false,
    is_superadmin: true,
    seller_status: 'APPROVED',
  });

  assert.equal(flags.isSuperAdmin, true);
  assert.equal(flags.isAdmin, true);
  assert.equal(flags.isSeller, false);
  assert.equal(getDashboardPath({ role: 'SELLER', is_superadmin: true }), '/admin/dashboard');
  assert.equal(canAccessPath({ role: 'SELLER', is_superadmin: true }, '/seller/dashboard'), false);
});

test('approved sellers keep Seller Hub access and publishing eligibility', () => {
  const profile = { role: 'SELLER', seller_status: 'APPROVED' };
  const flags = getUserRoleFlags(profile);

  assert.equal(flags.isSeller, true);
  assert.equal(flags.isApprovedSeller, true);
  assert.equal(getDashboardPath(profile), '/seller/dashboard');
  assert.equal(canAccessPath(profile, '/admin/dashboard'), false);
});

test('pending sellers keep limited seller navigation but are not approved sellers', () => {
  const flags = getUserRoleFlags({ role: 'SELLER', seller_status: 'PENDING' });

  assert.equal(flags.isSeller, true);
  assert.equal(flags.isApprovedSeller, false);
});

test('customers and role-based admins keep their existing destinations', () => {
  assert.equal(getDashboardPath({ role: 'CUSTOMER' }), '/');
  assert.equal(getDashboardPath({ role: 'ADMIN', is_admin: true }), '/admin/dashboard');
  assert.equal(canAccessPath({ role: 'CUSTOMER' }, '/admin/dashboard'), false);
});
