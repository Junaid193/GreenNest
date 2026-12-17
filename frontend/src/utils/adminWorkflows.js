import { parseApiError } from './formatters.js';

export function getPaginationTotalPages(count, pageSize = 10) {
  const total = Math.max(0, Number(count) || 0);
  const size = Math.max(1, Number(pageSize) || 10);
  return Math.max(1, Math.ceil(total / size));
}

export function buildAdminProductQuery({
  page = 1,
  approvalStatus = '',
  search = '',
  seller = '',
} = {}) {
  const params = { page };
  if (approvalStatus) params.approval_status = approvalStatus;
  if (search) params.search = search;
  if (seller) params.seller = seller;
  return params;
}

export function buildAdminSellerQuery({ page = 1, status = '', search = '' } = {}) {
  const params = { page };
  if (status) params.status = status;
  if (search) params.search = search;
  return params;
}

export function getSellerStatusReasonError(status, reason = '') {
  const trimmed = (reason || '').trim();
  if (status === 'REJECTED' && !trimmed) return 'Please provide a rejection reason.';
  if (status === 'SUSPENDED' && !trimmed) return 'Please provide a suspension reason.';
  return '';
}

export function getSellerStatusConfirmText(status) {
  return `Are you sure you want to mark this seller as ${status}?`;
}

export function getNoticeFormError(form = {}) {
  if (!(form.title || '').trim() || !(form.message || '').trim()) {
    return 'Notice title and message are required.';
  }
  return '';
}

export function getProductActionUnavailableMessage(action) {
  return action === 'reject'
    ? 'Enter a rejection reason before rejecting this product.'
    : 'This product action is not available.';
}

export function getImageUploadWarning(error, fallback = 'Images could not be uploaded.') {
  const detail = parseApiError(error, fallback);
  return `${detail} The product was saved; please edit it to retry the upload.`;
}

export function getListingDisplayState({ items = [], loading = false } = {}) {
  if (loading) return 'loading';
  if (!Array.isArray(items) || items.length === 0) return 'empty';
  return 'ready';
}
