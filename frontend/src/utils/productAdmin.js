export const ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
export const MAX_TOTAL_IMAGES = 8;

export function emptyAdminProductForm() {
  return {
    name: '',
    slug: '',
    scientific_name: '',
    short_description: '',
    description: '',
    subcategory: '',
    brand_name: '',
    tags: '',
    category: '',
    seller: '',
    price: '',
    discount_price: '',
    cost_price: '',
    tax_rate: '0.00',
    sku: '',
    stock_quantity: '10',
    low_stock_threshold: '5',
    plant_type: '',
    sunlight: 'INDIRECT',
    watering_frequency: '',
    watering_instructions: '',
    soil_type: '',
    humidity_requirements: '',
    temperature_range: '',
    height: '',
    plant_width: '',
    pot_size: '',
    pot_material: '',
    flowering_season: '',
    growth_rate: '',
    plant_age: '',
    suitability: 'INDOOR',
    pet_safe: '',
    difficulty_level: 'EASY',
    fertilizer_requirements: '',
    maintenance_instructions: '',
    propagation_instructions: '',
    weight_grams: '',
    package_dimensions: '',
    delivery_restrictions: '',
    estimated_dispatch_days: '2',
    shipping_available: true,
    return_eligible: true,
    is_active: true,
    is_featured: false,
    approval_status: 'APPROVED',
    rejection_reason: '',
    image_url: '',
  };
}

function asString(value) {
  return value === null || value === undefined ? '' : String(value);
}

export function productToFormState(product = {}) {
  const state = emptyAdminProductForm();
  const keys = Object.keys(state);
  keys.forEach((key) => {
    if (product[key] !== undefined && product[key] !== null) {
      state[key] = product[key];
    }
  });
  state.category = asString(product.category);
  state.seller = asString(product.seller);
  state.price = asString(product.price);
  state.discount_price = asString(product.discount_price);
  state.cost_price = asString(product.cost_price);
  state.tax_rate = asString(product.tax_rate);
  state.stock_quantity = asString(product.stock_quantity);
  state.low_stock_threshold = asString(product.low_stock_threshold);
  state.weight_grams = asString(product.weight_grams);
  state.estimated_dispatch_days = asString(product.estimated_dispatch_days);
  return state;
}

function toNumberOrNull(value) {
  if (value === '' || value === null || value === undefined) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function toIntegerOrNull(value) {
  const parsed = toNumberOrNull(value);
  return parsed === null ? null : Math.trunc(parsed);
}

export function buildProductPayload(form) {
  const text = (value) => asString(value).trim();
  const approvalStatus = text(form.approval_status) || 'APPROVED';

  return {
    name: text(form.name),
    slug: text(form.slug),
    scientific_name: text(form.scientific_name),
    short_description: text(form.short_description),
    description: text(form.description),
    subcategory: text(form.subcategory),
    brand_name: text(form.brand_name),
    tags: text(form.tags),
    category: Number(form.category),
    seller: form.seller === '' || form.seller === null || form.seller === undefined
      ? null
      : Number(form.seller),
    price: Number(form.price),
    discount_price: toNumberOrNull(form.discount_price),
    cost_price: toNumberOrNull(form.cost_price),
    tax_rate: toNumberOrNull(form.tax_rate) ?? 0,
    sku: text(form.sku),
    stock_quantity: toIntegerOrNull(form.stock_quantity) ?? 0,
    low_stock_threshold: toIntegerOrNull(form.low_stock_threshold) ?? 5,
    plant_type: text(form.plant_type),
    sunlight: text(form.sunlight),
    watering_frequency: text(form.watering_frequency),
    watering_instructions: text(form.watering_instructions),
    soil_type: text(form.soil_type),
    humidity_requirements: text(form.humidity_requirements),
    temperature_range: text(form.temperature_range),
    height: text(form.height),
    plant_width: text(form.plant_width),
    pot_size: text(form.pot_size),
    pot_material: text(form.pot_material),
    flowering_season: text(form.flowering_season),
    growth_rate: text(form.growth_rate),
    plant_age: text(form.plant_age),
    suitability: text(form.suitability),
    pet_safe: form.pet_safe === '' || form.pet_safe === null || form.pet_safe === undefined
      ? null
      : form.pet_safe === true || form.pet_safe === 'true',
    difficulty_level: text(form.difficulty_level),
    fertilizer_requirements: text(form.fertilizer_requirements),
    maintenance_instructions: text(form.maintenance_instructions),
    propagation_instructions: text(form.propagation_instructions),
    weight_grams: toIntegerOrNull(form.weight_grams),
    package_dimensions: text(form.package_dimensions),
    delivery_restrictions: text(form.delivery_restrictions),
    estimated_dispatch_days: toIntegerOrNull(form.estimated_dispatch_days) ?? 2,
    shipping_available: Boolean(form.shipping_available),
    return_eligible: Boolean(form.return_eligible),
    is_active: Boolean(form.is_active),
    is_featured: Boolean(form.is_featured),
    approval_status: approvalStatus,
    rejection_reason: approvalStatus === 'REJECTED' ? text(form.rejection_reason) : '',
    image_url: text(form.image_url),
  };
}

export function validateProductForm(form) {
  const errors = {};
  const text = (value) => asString(value).trim();

  if (!text(form.name)) errors.name = 'Product name is required.';
  if (!text(form.description)) errors.description = 'Description is required.';
  if (!form.category) errors.category = 'Choose a category.';
  if (!text(form.sku)) errors.sku = 'SKU is required.';

  const price = Number(form.price);
  if (!Number.isFinite(price) || price <= 0) {
    errors.price = 'Enter a price greater than zero.';
  }

  if (text(form.discount_price)) {
    const discount = Number(form.discount_price);
    if (!Number.isFinite(discount) || discount <= 0) {
      errors.discount_price = 'Discount price must be greater than zero.';
    } else if (Number.isFinite(price) && discount >= price) {
      errors.discount_price = 'Discount price must be lower than the regular price.';
    }
  }

  if (text(form.cost_price)) {
    const cost = Number(form.cost_price);
    if (!Number.isFinite(cost) || cost < 0) {
      errors.cost_price = 'Cost price cannot be negative.';
    }
  }

  if (text(form.tax_rate)) {
    const tax = Number(form.tax_rate);
    if (!Number.isFinite(tax) || tax < 0 || tax > 100) {
      errors.tax_rate = 'Tax rate must be between 0 and 100.';
    }
  }

  [
    ['stock_quantity', 'Stock quantity'],
    ['low_stock_threshold', 'Low-stock threshold'],
  ].forEach(([field, label]) => {
    const value = Number(form[field]);
    if (!Number.isInteger(value) || value < 0) {
      errors[field] = `${label} must be a whole number of zero or more.`;
    }
  });

  if (text(form.weight_grams)) {
    const weight = Number(form.weight_grams);
    if (!Number.isInteger(weight) || weight < 0) {
      errors.weight_grams = 'Weight cannot be negative.';
    }
  }

  if (text(form.estimated_dispatch_days)) {
    const days = Number(form.estimated_dispatch_days);
    if (!Number.isInteger(days) || days < 0 || days > 365) {
      errors.estimated_dispatch_days = 'Dispatch days must be between 0 and 365.';
    }
  }

  if (form.approval_status === 'REJECTED' && !text(form.rejection_reason)) {
    errors.rejection_reason = 'A rejection reason is required for rejected products.';
  }

  return errors;
}

export function validateImageFiles(files, existingCount = 0) {
  const picked = Array.from(files || []);
  if (picked.length === 0) {
    return { valid: false, files: [], error: 'Select at least one image to upload.' };
  }
  if (existingCount + picked.length > MAX_TOTAL_IMAGES) {
    return {
      valid: false,
      files: [],
      error: `A product can have at most ${MAX_TOTAL_IMAGES} images.`,
    };
  }
  const invalidType = picked.find((file) => !ALLOWED_IMAGE_TYPES.includes(file.type));
  if (invalidType) {
    return {
      valid: false,
      files: [],
      error: 'Only JPG, PNG and WEBP images are allowed.',
    };
  }
  const oversized = picked.find((file) => file.size > MAX_IMAGE_BYTES);
  if (oversized) {
    return { valid: false, files: [], error: 'Each image must be 5 MB or smaller.' };
  }
  return { valid: true, files: picked, error: '' };
}

export function mapApiFieldErrors(error) {
  const data = error?.response?.data;
  if (!data || typeof data !== 'object' || Array.isArray(data)) return {};
  const mapped = {};
  Object.entries(data).forEach(([field, messages]) => {
    const value = Array.isArray(messages) ? messages.join(' ') : String(messages);
    mapped[field === 'non_field_errors' || field === 'detail' ? 'form' : field] = value;
  });
  return mapped;
}

export function buildSellerOptions(profiles = []) {
  return profiles
    .filter((profile) => profile.approval_status === 'APPROVED')
    .map((profile) => {
      const store = profile.business_name || profile.seller_name || profile.username;
      const identity = profile.username || profile.email || `Seller ${profile.user}`;
      return {
        value: asString(profile.user),
        label: `${store} — ${identity}`,
      };
    });
}

const PRODUCT_STATUS_PAYLOADS = {
  approve: { approval_status: 'APPROVED' },
  reject: (reason) => ({
    approval_status: 'REJECTED',
    rejection_reason: asString(reason).trim(),
  }),
  activate: { is_active: true },
  deactivate: { is_active: false },
  feature: { is_featured: true },
  unfeature: { is_featured: false },
};

export function buildProductStatusPayload(action, reason = '') {
  const builder = PRODUCT_STATUS_PAYLOADS[action];
  if (!builder) return null;
  const payload = typeof builder === 'function' ? builder(reason) : builder;
  if (action === 'reject' && !payload.rejection_reason) return null;
  return payload;
}

export function getProductActionMessage(action, name) {
  const product = name || 'Product';
  const messages = {
    approve: `"${product}" approved for the storefront.`,
    reject: `"${product}" rejected.`,
    activate: `"${product}" activated.`,
    deactivate: `"${product}" deactivated.`,
    feature: `"${product}" marked as featured.`,
    unfeature: `"${product}" removed from featured products.`,
  };
  return messages[action] || 'Product updated.';
}
