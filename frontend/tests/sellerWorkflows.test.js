import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildSellerApplicationSubmission,
  formatCountdown,
  getOtpValidationError,
  getResendRetryAfter,
} from '../src/utils/sellerWorkflows.js';

const baseForm = {
  username: 'leafhaven',
  seller_name: '  Aarav Mehta  ',
  email: 'nursery@example.com',
  phone_number: '9876543210',
  password: 'StrongPassword123!',
  business_name: '  LeafHaven  ',
  business_description: 'Organic plants',
  business_address: '1 Garden Road',
  city: 'Pune',
  state: 'MH',
  pincode: '411001',
  business_email: '  store@example.com  ',
  business_phone: '(987) 654-3211',
};

test('existing-account application uses account identity and normalizes both phones', () => {
  const result = buildSellerApplicationSubmission(baseForm, {
    existingAccountApply: true,
    isEmailVerified: true,
  });

  assert.equal(result.ok, true);
  assert.equal(result.registeredEmail, '');
  assert.equal(result.payload.phone_number, '+919876543210');
  assert.equal(result.payload.business_phone, '+919876543211');
  assert.equal(result.payload.seller_name, 'Aarav Mehta');
  assert.equal(result.payload.business_name, 'LeafHaven');
  assert.equal(result.payload.business_email, 'store@example.com');
  assert.equal(result.payload.email, undefined);
  assert.equal(result.payload.username, undefined);
  assert.equal(result.payload.password, undefined);
});

test('existing application and unverified account guard seller onboarding', () => {
  const duplicate = buildSellerApplicationSubmission(baseForm, {
    existingAccountApply: true,
    hasSellerApplication: true,
    isEmailVerified: true,
  });
  assert.equal(duplicate.ok, false);
  assert.equal(duplicate.error, 'A seller application already exists for this account.');

  const unverified = buildSellerApplicationSubmission(baseForm, {
    existingAccountApply: true,
    isEmailVerified: false,
  });
  assert.equal(unverified.ok, false);
  assert.equal(
    unverified.error,
    'Please verify your account email address before applying as a seller.'
  );
});

test('invalid primary and optional support phone numbers block submission', () => {
  const badPrimary = buildSellerApplicationSubmission(
    { ...baseForm, phone_number: '12345' },
    { existingAccountApply: true, isEmailVerified: true }
  );
  assert.equal(badPrimary.ok, false);
  assert.equal(badPrimary.error, 'Please enter a valid 10 digit mobile number');

  const badSupport = buildSellerApplicationSubmission(
    { ...baseForm, business_phone: '12345' },
    { existingAccountApply: true, isEmailVerified: true }
  );
  assert.equal(badSupport.ok, false);
  assert.equal(
    badSupport.error,
    'Store support phone: Please enter a valid 10 digit mobile number'
  );
});

test('legacy seller registration keeps login fields and normalizes contact details', () => {
  const result = buildSellerApplicationSubmission({
    ...baseForm,
    username: '  leafhaven  ',
    email: '  Nursery@Example.com  ',
  });

  assert.equal(result.ok, true);
  assert.equal(result.registeredEmail, 'nursery@example.com');
  assert.equal(result.payload.username, 'leafhaven');
  assert.equal(result.payload.email, 'Nursery@Example.com');
  assert.equal(result.payload.password, 'StrongPassword123!');
  assert.equal(result.payload.phone_number, '+919876543210');
  assert.equal(result.payload.business_phone, '+919876543211');
});

test('legacy seller registration rejects invalid email and short password', () => {
  const badEmail = buildSellerApplicationSubmission({ ...baseForm, email: 'not-an-email' });
  assert.equal(badEmail.ok, false);
  assert.equal(badEmail.error, 'Please enter a valid email address.');

  const shortPassword = buildSellerApplicationSubmission({ ...baseForm, password: 'short' });
  assert.equal(shortPassword.ok, false);
  assert.equal(shortPassword.error, 'Password must be at least 8 characters long.');
});

test('OTP validation and countdown rendering cover valid, invalid, and boundary values', () => {
  assert.equal(getOtpValidationError('123456'), '');
  assert.equal(getOtpValidationError(' 654321 '), '');
  assert.equal(
    getOtpValidationError('12345'),
    'Please enter the 6-digit numeric verification code.'
  );
  assert.equal(getOtpValidationError('abcdef'), 'Please enter the 6-digit numeric verification code.');

  assert.equal(formatCountdown(0), '00:00');
  assert.equal(formatCountdown(59), '00:59');
  assert.equal(formatCountdown(65), '01:05');
  assert.equal(formatCountdown(-5), '00:00');
});

test('resend retry-after uses only positive numeric values', () => {
  assert.equal(getResendRetryAfter({ response: { data: { retry_after: '12.4' } } }), 13);
  assert.equal(getResendRetryAfter({ response: { data: { retry_after: 7 } } }), 7);
  assert.equal(getResendRetryAfter({ response: { data: { retry_after: 0 } } }), null);
  assert.equal(getResendRetryAfter({ response: { data: { retry_after: 'soon' } } }), null);
  assert.equal(getResendRetryAfter(new Error('offline')), null);
});
