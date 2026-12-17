import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildAdminProductQuery,
  buildAdminSellerQuery,
  getImageUploadWarning,
  getListingDisplayState,
  getNoticeFormError,
  getPaginationTotalPages,
  getProductActionUnavailableMessage,
  getSellerStatusConfirmText,
  getSellerStatusReasonError,
} from '../src/utils/adminWorkflows.js';

test('admin product and seller queries omit empty filters but preserve active ones', () => {
  assert.deepEqual(buildAdminProductQuery({ page: 2 }), { page: 2 });
  assert.deepEqual(
    buildAdminProductQuery({
      page: 3,
      approvalStatus: 'PENDING',
      search: 'fern',
      seller: 'platform',
    }),
    { page: 3, approval_status: 'PENDING', search: 'fern', seller: 'platform' }
  );

  assert.deepEqual(buildAdminSellerQuery({ page: 1 }), { page: 1 });
  assert.deepEqual(
    buildAdminSellerQuery({ page: 4, status: 'SUSPENDED', search: 'nursery' }),
    { page: 4, status: 'SUSPENDED', search: 'nursery' }
  );
});

test('seller status reasons are required only for rejection and suspension', () => {
  assert.equal(getSellerStatusReasonError('REJECTED', '   '), 'Please provide a rejection reason.');
  assert.equal(getSellerStatusReasonError('SUSPENDED', ''), 'Please provide a suspension reason.');
  assert.equal(getSellerStatusReasonError('REJECTED', '  Incomplete address  '), '');
  assert.equal(getSellerStatusReasonError('APPROVED', ''), '');
  assert.equal(
    getSellerStatusConfirmText('SUSPENDED'),
    'Are you sure you want to mark this seller as SUSPENDED?'
  );
});

test('admin notice form validation requires both title and message', () => {
  assert.equal(
    getNoticeFormError({ title: '', message: 'Body' }),
    'Notice title and message are required.'
  );
  assert.equal(
    getNoticeFormError({ title: 'Title', message: '   ' }),
    'Notice title and message are required.'
  );
  assert.equal(getNoticeFormError({ title: 'Title', message: 'Body' }), '');
});

test('product action validation message distinguishes missing reject reason from unsupported actions', () => {
  assert.equal(
    getProductActionUnavailableMessage('reject'),
    'Enter a rejection reason before rejecting this product.'
  );
  assert.equal(
    getProductActionUnavailableMessage('unknown'),
    'This product action is not available.'
  );
});

test('image upload warning reports the API error without hiding that the product was saved', () => {
  const warning = getImageUploadWarning({
    response: { data: { detail: 'Storage quota exceeded.' } },
  });
  assert.equal(
    warning,
    'Storage quota exceeded. The product was saved; please edit it to retry the upload.'
  );

  const fallbackWarning = getImageUploadWarning(new Error('offline'));
  assert.equal(
    fallbackWarning,
    'offline The product was saved; please edit it to retry the upload.'
  );
});

test('pagination clamps invalid counts and page sizes to at least one page', () => {
  assert.equal(getPaginationTotalPages(0), 1);
  assert.equal(getPaginationTotalPages(10), 1);
  assert.equal(getPaginationTotalPages(11), 2);
  assert.equal(getPaginationTotalPages(-5), 1);
  assert.equal(getPaginationTotalPages(30, 5), 6);
  assert.equal(getPaginationTotalPages(30, 0), 3);
});

test('admin listing display state covers loading, empty, and populated results', () => {
  assert.equal(getListingDisplayState({ items: [], loading: true }), 'loading');
  assert.equal(getListingDisplayState({ items: [] }), 'empty');
  assert.equal(getListingDisplayState({ items: null }), 'empty');
  assert.equal(getListingDisplayState({ items: [{ id: 1 }] }), 'ready');
  assert.equal(getListingDisplayState({ items: [{ id: 1 }], loading: true }), 'loading');
});
