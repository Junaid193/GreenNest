import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildProductPayload,
  buildProductStatusPayload,
  buildSellerOptions,
  emptyAdminProductForm,
  getProductActionMessage,
  mapApiFieldErrors,
  productToFormState,
  validateImageFiles,
  validateProductForm,
} from '../src/utils/productAdmin.js';

test('admin product form validation accepts a valid platform-owned product', () => {
  const form = {
    ...emptyAdminProductForm(),
    name: 'Snake Plant',
    description: 'A hardy indoor plant.',
    category: '3',
    sku: 'GN-SNAKE-001',
    price: '699',
    discount_price: '549',
    stock_quantity: '12',
  };

  assert.deepEqual(validateProductForm(form), {});
});

test('admin product form validation rejects invalid pricing and rejected products without a reason', () => {
  const errors = validateProductForm({
    ...emptyAdminProductForm(),
    name: 'Plant',
    description: 'Description',
    category: '1',
    sku: 'SKU-1',
    price: '100',
    discount_price: '100',
    cost_price: '-5',
    tax_rate: '101',
    stock_quantity: '-1',
    approval_status: 'REJECTED',
  });

  assert.equal(errors.discount_price, 'Discount price must be lower than the regular price.');
  assert.equal(errors.cost_price, 'Cost price cannot be negative.');
  assert.equal(errors.tax_rate, 'Tax rate must be between 0 and 100.');
  assert.equal(errors.stock_quantity, 'Stock quantity must be a whole number of zero or more.');
  assert.equal(errors.rejection_reason, 'A rejection reason is required for rejected products.');
});

test('admin product payload supports both platform-owned and seller-owned products', () => {
  const platform = buildProductPayload({
    ...emptyAdminProductForm(),
    name: ' Platform Plant ',
    category: '2',
    sku: ' PLATFORM-1 ',
    price: '499.50',
    discount_price: '',
    seller: '',
    pet_safe: '',
  });

  assert.equal(platform.name, 'Platform Plant');
  assert.equal(platform.category, 2);
  assert.equal(platform.seller, null);
  assert.equal(platform.price, 499.5);
  assert.equal(platform.discount_price, null);
  assert.equal(platform.pet_safe, null);
  assert.equal(platform.rejection_reason, '');

  const sellerOwned = buildProductPayload({
    ...emptyAdminProductForm(),
    name: 'Seller Plant',
    category: '2',
    sku: 'SELLER-1',
    price: '250',
    seller: '10',
    pet_safe: 'true',
  });
  assert.equal(sellerOwned.seller, 10);
  assert.equal(sellerOwned.pet_safe, true);
});

test('admin product payload includes botanical and delivery fields from the Product model', () => {
  const payload = buildProductPayload({
    ...emptyAdminProductForm(),
    name: 'Fern',
    sku: 'FERN-1',
    price: '199',
    humidity_requirements: 'High',
    temperature_range: '18-26 C',
    pot_material: 'Terracotta',
    propagation_instructions: 'Divide clumps in spring',
    package_dimensions: '30x20x20',
    delivery_restrictions: 'No international delivery',
  });

  assert.equal(payload.humidity_requirements, 'High');
  assert.equal(payload.temperature_range, '18-26 C');
  assert.equal(payload.pot_material, 'Terracotta');
  assert.equal(payload.propagation_instructions, 'Divide clumps in spring');
  assert.equal(payload.package_dimensions, '30x20x20');
  assert.equal(payload.delivery_restrictions, 'No international delivery');
});

test('productToFormState preserves existing product values as editable strings', () => {
  const form = productToFormState({
    id: 7,
    name: 'Fiddle Leaf Fig',
    category: 4,
    seller: 9,
    price: '799.00',
    discount_price: null,
    tax_rate: '5.00',
    stock_quantity: 3,
    is_active: false,
    approval_status: 'APPROVED',
    images: [],
  });

  assert.equal(form.name, 'Fiddle Leaf Fig');
  assert.equal(form.category, '4');
  assert.equal(form.seller, '9');
  assert.equal(form.price, '799.00');
  assert.equal(form.discount_price, '');
  assert.equal(form.stock_quantity, '3');
  assert.equal(form.is_active, false);
});

test('image validation enforces type, size and total image limits', () => {
  const png = { type: 'image/png', size: 1024 };
  const jpg = { type: 'image/jpeg', size: 1024 };
  const gif = { type: 'image/gif', size: 1024 };
  const huge = { type: 'image/png', size: 6 * 1024 * 1024 };

  assert.equal(validateImageFiles([png, jpg], 0).valid, true);
  assert.match(validateImageFiles([gif], 0).error, /JPG, PNG and WEBP/);
  assert.match(validateImageFiles([huge], 0).error, /5 MB/);
  assert.match(validateImageFiles([png], 8).error, /at most 8 images/);
  assert.match(validateImageFiles([], 0).error, /at least one image/);
});

test('API field errors and seller options are mapped for the admin form', () => {
  const errors = mapApiFieldErrors({
    response: {
      data: {
        sku: ['product with this sku already exists.'],
        detail: 'Permission denied.',
      },
    },
  });
  assert.equal(errors.sku, 'product with this sku already exists.');
  assert.equal(errors.form, 'Permission denied.');

  const options = buildSellerOptions([
    {
      user: 10,
      username: 'greenstore',
      business_name: 'Green Store',
      approval_status: 'APPROVED',
    },
    {
      user: 11,
      username: 'pendingstore',
      business_name: 'Pending Store',
      approval_status: 'PENDING',
    },
  ]);
  assert.equal(options.length, 1);
  assert.equal(options[0].value, '10');
  assert.match(options[0].label, /Green Store — greenstore/);
});

test('product status payloads cover approval, rejection and activation actions', () => {
  assert.deepEqual(buildProductStatusPayload('approve'), { approval_status: 'APPROVED' });
  assert.deepEqual(buildProductStatusPayload('reject', '  Photos missing  '), {
    approval_status: 'REJECTED',
    rejection_reason: 'Photos missing',
  });
  assert.equal(buildProductStatusPayload('reject', '   '), null);
  assert.deepEqual(buildProductStatusPayload('activate'), { is_active: true });
  assert.deepEqual(buildProductStatusPayload('deactivate'), { is_active: false });
  assert.deepEqual(buildProductStatusPayload('feature'), { is_featured: true });
  assert.deepEqual(buildProductStatusPayload('unfeature'), { is_featured: false });
  assert.equal(buildProductStatusPayload('unknown'), null);
});

test('product action notifications use the product name', () => {
  assert.equal(
    getProductActionMessage('deactivate', 'Snake Plant'),
    '"Snake Plant" deactivated.'
  );
  assert.equal(
    getProductActionMessage('approve', 'Monstera'),
    '"Monstera" approved for the storefront.'
  );
  assert.equal(getProductActionMessage('unknown'), 'Product updated.');
});
