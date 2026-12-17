import { countUnreadNotices } from './sellerNotifications.js';

export const SELLER_TAB_IDS = [
  'overview',
  'notifications',
  'store',
  'add-product',
  'products',
  'images',
  'inventory',
  'orders',
  'payments',
  'analytics',
  'reviews',
  'settings',
];

export const NON_APPROVED_SELLER_TAB_IDS = [
  'overview',
  'notifications',
  'store',
  'settings',
];

const APPROVAL_COPY = {
  PENDING: {
    title: 'Application under review',
    body: 'Our admin team is reviewing your nursery application. You can finish your store profile while you wait. Product publishing unlocks once you are approved.',
  },
  REJECTED: {
    title: 'Application needs attention',
    body: 'Your application was not approved. Update your store details, then contact support to request another review. Product publishing stays locked until approval.',
  },
  SUSPENDED: {
    title: 'Store suspended',
    body: 'Your seller account has been suspended. Contact GreenNest support to resolve the issue before selling again.',
  },
};

export function isApprovedSeller(profile) {
  return profile?.approval_status === 'APPROVED';
}

export function getVisibleSellerTabIds(profile) {
  return isApprovedSeller(profile) ? SELLER_TAB_IDS : NON_APPROVED_SELLER_TAB_IDS;
}

export function getSellerApprovalCopy(profile) {
  const status = profile?.approval_status;
  const copy = APPROVAL_COPY[status] || {
    title: 'Application status',
    body: 'Your seller application is being reviewed by the GreenNest team.',
  };
  return {
    ...copy,
    reason: (profile?.rejection_reason || '').trim(),
    showPendingGuidance: status === 'PENDING',
  };
}

export function formatSellerReviewDate(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function getNoticeSummary(notices) {
  const count = countUnreadNotices(notices);
  if (count === 0) return 'You are all caught up with administrator notices.';
  return `${count} unread notice${count === 1 ? '' : 's'} from GreenNest administrators.`;
}

export function getNoticeDisplayState({ notices = [], loading = false, error = '' } = {}) {
  if (error) return 'error';
  if (loading) return 'loading';
  if (notices.length === 0) return 'empty';
  return 'ready';
}
