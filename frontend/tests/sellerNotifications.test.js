import assert from 'node:assert/strict';
import test from 'node:test';

import {
  countUnreadNotices,
  describeNoticeDelivery,
  formatNoticeDate,
  normalizeSellerNotices,
  noticeTypeClasses,
  noticeTypeLabel,
} from '../src/utils/sellerNotifications.js';

test('seller notices normalize both paginated and array API responses', () => {
  const notice = { id: 1, title: 'Welcome', is_read: false };

  assert.deepEqual(normalizeSellerNotices([notice]), [notice]);
  assert.deepEqual(normalizeSellerNotices({ count: 1, results: [notice] }), [notice]);
  assert.deepEqual(normalizeSellerNotices({}), []);
  assert.deepEqual(normalizeSellerNotices(null), []);
});

test('unread notice count includes only explicitly unread notices', () => {
  const notices = [
    { id: 1, is_read: false },
    { id: 2, is_read: true },
    { id: 3 },
    null,
  ];

  assert.equal(countUnreadNotices(notices), 1);
  assert.equal(countUnreadNotices({ results: notices }), 1);
  assert.equal(countUnreadNotices([]), 0);
});

test('notice dates are formatted and invalid values are handled', () => {
  assert.equal(formatNoticeDate(''), '');
  assert.equal(formatNoticeDate(null), '');
  assert.equal(formatNoticeDate('not-a-date'), '');

  const formatted = formatNoticeDate('2026-12-16T10:30:00Z');
  assert.notEqual(formatted, '');
  assert.match(formatted, /2026/);
});

test('notice type labels and botanical badge styles are stable', () => {
  assert.equal(noticeTypeLabel('INFO'), 'Information');
  assert.equal(noticeTypeLabel('WARNING'), 'Warning');
  assert.equal(noticeTypeLabel('ACTION_REQUIRED'), 'Action required');
  assert.equal(noticeTypeLabel('UNKNOWN'), 'Notice');

  assert.match(noticeTypeClasses('INFO'), /bg-sky-100/);
  assert.match(noticeTypeClasses('WARNING'), /bg-amber-100/);
  assert.match(noticeTypeClasses('ACTION_REQUIRED'), /bg-terracotta\/15/);
  assert.match(noticeTypeClasses('UNKNOWN'), /bg-cream-dark/);
});

test('delivery status is reported without claiming inbox delivery', () => {
  const accepted = describeNoticeDelivery({
    status: 'accepted',
    delivered: true,
    recipient: 'seller@example.test',
  });
  assert.match(accepted, /accepted for delivery to seller@example\.test/);
  assert.doesNotMatch(accepted, /sent to|inbox|delivered to/i);

  assert.match(
    describeNoticeDelivery({ status: 'zero_messages', delivered: false }),
    /could not be confirmed/i,
  );
  assert.match(
    describeNoticeDelivery({ status: 'error', delivered: false }),
    /delivery failed/i,
  );
  assert.match(
    describeNoticeDelivery({ status: 'invalid_recipient' }),
    /invalid/i,
  );
  assert.match(
    describeNoticeDelivery({ status: 'no_recipient' }),
    /no valid email delivery channel/i,
  );
  assert.match(describeNoticeDelivery(null), /status unavailable/i);
});
