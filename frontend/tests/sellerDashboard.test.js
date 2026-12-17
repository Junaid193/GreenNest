import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getNoticeDisplayState,
  getNoticeSummary,
  getSellerApprovalCopy,
  getVisibleSellerTabIds,
  isApprovedSeller,
} from '../src/utils/sellerDashboard.js';

test('approved sellers keep full navigation while non-approved sellers keep safe tabs', () => {
  const approved = getVisibleSellerTabIds({ approval_status: 'APPROVED' });
  assert.equal(approved.includes('add-product'), true);
  assert.equal(approved.includes('orders'), true);

  for (const status of ['PENDING', 'REJECTED', 'SUSPENDED', undefined]) {
    const tabs = getVisibleSellerTabIds(status ? { approval_status: status } : null);
    assert.deepEqual(tabs, ['overview', 'notifications', 'store', 'settings']);
    assert.equal(tabs.includes('add-product'), false);
    assert.equal(tabs.includes('products'), false);
  }

  assert.equal(isApprovedSeller({ approval_status: 'APPROVED' }), true);
  assert.equal(isApprovedSeller({ approval_status: 'PENDING' }), false);
});

test('approval status copy covers pending, rejected, suspended, and unknown states', () => {
  assert.equal(getSellerApprovalCopy({ approval_status: 'PENDING' }).title, 'Application under review');
  assert.equal(getSellerApprovalCopy({ approval_status: 'REJECTED' }).title, 'Application needs attention');
  assert.equal(getSellerApprovalCopy({ approval_status: 'SUSPENDED' }).title, 'Store suspended');

  const unknown = getSellerApprovalCopy({ approval_status: 'ARCHIVED' });
  assert.equal(unknown.title, 'Application status');
  assert.match(unknown.body, /reviewed by the GreenNest team/);
  assert.equal(unknown.showPendingGuidance, false);
});

test('approval copy exposes a trimmed admin reason and pending-only guidance', () => {
  const rejected = getSellerApprovalCopy({
    approval_status: 'REJECTED',
    rejection_reason: '  Missing business address  ',
  });
  assert.equal(rejected.reason, 'Missing business address');
  assert.equal(rejected.showPendingGuidance, false);

  const pending = getSellerApprovalCopy({ approval_status: 'PENDING' });
  assert.equal(pending.reason, '');
  assert.equal(pending.showPendingGuidance, true);
});

test('notice summary counts only explicitly unread notices and handles empty state', () => {
  const notices = [
    { id: 1, title: 'One', is_read: false },
    { id: 2, title: 'Two', is_read: true },
    { id: 3, title: 'Three', is_read: false },
  ];
  assert.equal(
    getNoticeSummary(notices),
    '2 unread notices from GreenNest administrators.'
  );
  assert.equal(
    getNoticeSummary([{ id: 1, title: 'One', is_read: false }]),
    '1 unread notice from GreenNest administrators.'
  );
  assert.equal(
    getNoticeSummary([]),
    'You are all caught up with administrator notices.'
  );
});

test('notice display state distinguishes error, loading, empty, and ready', () => {
  assert.equal(
    getNoticeDisplayState({ notices: [], loading: true, error: 'Network down' }),
    'error'
  );
  assert.equal(getNoticeDisplayState({ notices: [], loading: true }), 'loading');
  assert.equal(getNoticeDisplayState({ notices: [] }), 'empty');
  assert.equal(getNoticeDisplayState({ notices: [{ id: 1 }] }), 'ready');
});
