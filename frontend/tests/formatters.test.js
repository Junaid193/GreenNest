import test from 'node:test';
import assert from 'node:assert/strict';

import {
  formatPrice,
  getPrimaryImage,
  normalizeMobileNumber,
  parseApiError,
  validateMobileNumber,
} from '../src/utils/formatters.js';

test('normalizeMobileNumber strips formatting and country prefixes', () => {
  assert.equal(normalizeMobileNumber('+91 98765-43210'), '+919876543210');
  assert.equal(normalizeMobileNumber('0091 9876543210'), '+919876543210');
  assert.equal(normalizeMobileNumber('09876543210'), '9876543210');
  assert.equal(normalizeMobileNumber(''), '');
});

test('validateMobileNumber accepts Indian and international formats', () => {
  assert.equal(validateMobileNumber('9876543210').valid, true);
  assert.equal(validateMobileNumber('+91 98765 43210').valid, true);
  assert.equal(validateMobileNumber('+1 415 555 2671').valid, true);
});

test('validateMobileNumber rejects missing, short, and repeated-digit numbers', () => {
  assert.equal(validateMobileNumber('').valid, false);
  assert.equal(validateMobileNumber('12345').valid, false);
  assert.equal(validateMobileNumber('9999999999').valid, false);
});

test('formatPrice renders whole-rupee INR values safely', () => {
  assert.match(formatPrice(1299), /1,299/);
  assert.match(formatPrice('499.00'), /499/);
  assert.match(formatPrice(undefined), /0/);
  assert.match(formatPrice('not-a-number'), /0/);
});

test('getPrimaryImage prefers image_url then the primary gallery image', () => {
  assert.equal(getPrimaryImage(null), null);
  assert.equal(getPrimaryImage({ image_url: 'main.png' }), 'main.png');
  assert.equal(
    getPrimaryImage({
      images: [{ image_url: 'first.png' }, { image_url: 'primary.png', is_primary: true }],
    }),
    'primary.png'
  );
  assert.equal(getPrimaryImage({ images: [{ image_url: 'first.png' }] }), 'first.png');
  assert.equal(getPrimaryImage({}), null);
});

test('parseApiError flattens DRF field errors and honors fallbacks', () => {
  assert.equal(
    parseApiError({ response: { data: { price: ['Must be greater than zero.'] } } }),
    'price: Must be greater than zero.'
  );
  assert.equal(
    parseApiError({ response: { data: { detail: 'Not found.' } } }),
    'Not found.'
  );
  assert.equal(
    parseApiError({ response: { data: { non_field_errors: ['Invalid credentials.'] } } }),
    'Invalid credentials.'
  );
  assert.equal(parseApiError({ message: 'Network down' }), 'Network down');
  assert.equal(parseApiError(null, 'Fallback'), 'Fallback');
});
