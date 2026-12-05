import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  ImagePlus,
  Send,
  Save,
  Star,
  Trash2,
  Upload,
} from 'lucide-react';
import { sellerService } from '../../api/sellerService';
import { parseApiError } from '../../utils/formatters';

function buildInitialState(product, categories) {
  if (product) {
    return {
      name: product.name || '',
      scientific_name: product.scientific_name || '',
      short_description: product.short_description || '',
      description: product.description || '',
      category: product.category ? String(product.category) : String(categories[0]?.id || ''),
      subcategory: product.subcategory || '',
      brand_name: product.brand_name || '',
      tags: product.tags || '',
      price: product.price ?? '',
      discount_price: product.discount_price ?? '',
      cost_price: product.cost_price ?? '',
      tax_rate: product.tax_rate ?? '0.00',
      sku: product.sku || '',
      stock_quantity: product.stock_quantity ?? 0,
      low_stock_threshold: product.low_stock_threshold ?? 5,
      plant_type: product.plant_type || '',
      sunlight: product.sunlight || '',
      watering_frequency: product.watering_frequency || '',
      watering_instructions: product.watering_instructions || '',
      soil_type: product.soil_type || '',
      humidity_requirements: product.humidity_requirements || '',
      temperature_range: product.temperature_range || '',
      height: product.height || '',
      plant_width: product.plant_width || '',
      pot_size: product.pot_size || '',
      pot_material: product.pot_material || '',
      flowering_season: product.flowering_season || '',
      growth_rate: product.growth_rate || '',
      plant_age: product.plant_age || '',
      suitability: product.suitability || '',
      pet_safe:
        product.pet_safe === true ? 'true' : product.pet_safe === false ? 'false' : '',
      difficulty_level: product.difficulty_level || '',
      fertilizer_requirements: product.fertilizer_requirements || '',
      maintenance_instructions: product.maintenance_instructions || '',
      propagation_instructions: product.propagation_instructions || '',
      weight_grams: product.weight_grams ?? '',
      package_dimensions: product.package_dimensions || '',
      shipping_available: product.shipping_available ?? true,
      delivery_restrictions: product.delivery_restrictions || '',
      estimated_dispatch_days: product.estimated_dispatch_days ?? 2,
      return_eligible: product.return_eligible ?? true,
      is_active: product.is_active ?? true,
    };
  }

  return {
    name: '',
    scientific_name: '',
    short_description: '',
    description: '',
    category: String(categories[0]?.id || ''),
    subcategory: '',
    brand_name: '',
    tags: '',
    price: '',
    discount_price: '',
    cost_price: '',
    tax_rate: '0.00',
    sku: '',
    stock_quantity: 10,
    low_stock_threshold: 5,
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
    shipping_available: true,
    delivery_restrictions: '',
    estimated_dispatch_days: 2,
    return_eligible: true,
    is_active: true,
  };
}

export default function SellerProductForm({
  product = null,
  categories = [],
  onSaved,
  onCancel,
}) {
  const [form, setForm] = useState(() => buildInitialState(product, categories));
  const [existingImages, setExistingImages] = useState(product?.images || []);
  const [pendingFiles, setPendingFiles] = useState([]);
  const [pendingPreviews, setPendingPreviews] = useState([]);
  const [pendingPrimaryIdx, setPendingPrimaryIdx] = useState(0);
  const [altEdits, setAltEdits] = useState({});

  const [saving, setSaving] = useState(false);
  const [uploadingImages, setUploadingImages] = useState(false);
  const [error, setError] = useState('');
  const [imageMessage, setImageMessage] = useState('');

  useEffect(() => {
    setForm(buildInitialState(product, categories));
    setExistingImages(product?.images || []);
    setPendingFiles([]);
    setPendingPrimaryIdx(0);
    setError('');
    setImageMessage('');
  }, [product, categories]);

  useEffect(() => {
    const urls = pendingFiles.map((file) => URL.createObjectURL(file));
    setPendingPreviews(urls);
    return () => {
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [pendingFiles]);

  const handleField = (field) => (e) => {
    const val = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((prev) => ({ ...prev, [field]: val }));
  };

  const discountPreview =
    form.price && form.discount_price && Number(form.discount_price) < Number(form.price)
      ? Math.round(((Number(form.price) - Number(form.discount_price)) / Number(form.price)) * 100)
      : 0;

  const handleFilePick = (e) => {
    const picked = Array.from(e.target.files || []);
    if (picked.length === 0) return;

    const validTypes = ['image/jpeg', 'image/png', 'image/webp'];
    const bad = picked.find(
      (file) => !validTypes.includes(file.type) || file.size > 5 * 1024 * 1024
    );
    if (bad) {
      setError('Only JPG, PNG, or WEBP images under 5 MB are allowed.');
      return;
    }

    setError('');
    setPendingFiles((prev) => [...prev, ...picked].slice(0, 8));
  };

  const handleRemovePending = (index) => {
    setPendingFiles((prev) => prev.filter((_, idx) => idx !== index));
    if (pendingPrimaryIdx === index) setPendingPrimaryIdx(0);
  };

  const handleSetPrimaryExisting = async (imageId) => {
    if (!product) return;
    setError('');
    setImageMessage('');
    try {
      const res = await sellerService.setPrimaryImage(product.id, imageId);
      setExistingImages(res.images);
      setImageMessage('Primary image updated.');
    } catch (err) {
      setError(parseApiError(err, 'Could not update primary image.'));
    }
  };

  const handleMoveExisting = async (index, direction) => {
    if (!product) return;
    const target = index + direction;
    if (target < 0 || target >= existingImages.length) return;
    const nextOrder = [...existingImages];
    const [moved] = nextOrder.splice(index, 1);
    nextOrder.splice(target, 0, moved);
    setExistingImages(nextOrder);
    try {
      const res = await sellerService.reorderProductImages(
        product.id,
        nextOrder.map((img) => img.id)
      );
      setExistingImages(res.images);
      setImageMessage('Image order updated.');
    } catch (err) {
      setError(parseApiError(err, 'Could not reorder images.'));
    }
  };

  const handleSaveAltText = async (imageId) => {
    if (!product) return;
    const text = altEdits[imageId];
    if (text === undefined) return;
    try {
      const res = await sellerService.updateProductImage(product.id, imageId, {
        alt_text: text,
      });
      setExistingImages(res.images);
      setImageMessage('Alt text saved.');
    } catch (err) {
      setError(parseApiError(err, 'Could not update alt text.'));
    }
  };

  const handleDeleteExistingImage = async (imageId) => {
    if (!product) return;
    setError('');
    setImageMessage('');
    try {
      const res = await sellerService.deleteProductImage(product.id, imageId);
      setExistingImages(res.images);
      setImageMessage('Image deleted.');
    } catch (err) {
      setError(parseApiError(err, 'Could not delete image.'));
    }
  };

  const submitForm = async (submitForApproval) => {
    setError('');
    setImageMessage('');
    setSaving(true);

    const payload = {
      name: form.name.trim(),
      scientific_name: form.scientific_name.trim(),
      short_description: form.short_description.trim(),
      description: form.description.trim(),
      category: Number(form.category),
      subcategory: form.subcategory.trim(),
      brand_name: form.brand_name.trim(),
      tags: form.tags.trim(),
      price: form.price,
      discount_price: form.discount_price === '' ? null : form.discount_price,
      cost_price: form.cost_price === '' ? null : form.cost_price,
      tax_rate: form.tax_rate === '' ? '0.00' : form.tax_rate,
      sku: form.sku.trim(),
      stock_quantity: Number(form.stock_quantity),
      low_stock_threshold: Number(form.low_stock_threshold || 5),
      plant_type: form.plant_type.trim(),
      sunlight: form.sunlight,
      watering_frequency: form.watering_frequency.trim(),
      watering_instructions: form.watering_instructions.trim(),
      soil_type: form.soil_type.trim(),
      humidity_requirements: form.humidity_requirements.trim(),
      temperature_range: form.temperature_range.trim(),
      height: form.height.trim(),
      plant_width: form.plant_width.trim(),
      pot_size: form.pot_size.trim(),
      pot_material: form.pot_material.trim(),
      flowering_season: form.flowering_season.trim(),
      growth_rate: form.growth_rate.trim(),
      plant_age: form.plant_age.trim(),
      suitability: form.suitability,
      pet_safe:
        form.pet_safe === 'true' ? true : form.pet_safe === 'false' ? false : null,
      difficulty_level: form.difficulty_level,
      fertilizer_requirements: form.fertilizer_requirements.trim(),
      maintenance_instructions: form.maintenance_instructions.trim(),
      propagation_instructions: form.propagation_instructions.trim(),
      weight_grams: form.weight_grams === '' ? null : Number(form.weight_grams),
      package_dimensions: form.package_dimensions.trim(),
      shipping_available: Boolean(form.shipping_available),
      delivery_restrictions: form.delivery_restrictions.trim(),
      estimated_dispatch_days: Number(form.estimated_dispatch_days || 2),
      return_eligible: Boolean(form.return_eligible),
      is_active: Boolean(form.is_active),
      submit_for_approval: submitForApproval,
    };

    try {
      const savedProduct = product
        ? await sellerService.updateProduct(product.id, payload)
        : await sellerService.createProduct(payload);

      if (pendingFiles.length > 0) {
        setUploadingImages(true);
        const primaryIdxToSend = existingImages.length === 0 ? pendingPrimaryIdx : null;
        await sellerService.uploadProductImages(
          savedProduct.id,
          pendingFiles,
          primaryIdxToSend
        );
      }

      onSaved?.(submitForApproval);
    } catch (err) {
      setError(parseApiError(err, 'Could not save product. Please check the fields.'));
    } finally {
      setSaving(false);
      setUploadingImages(false);
    }
  };

  const inputClass =
    'mt-1.5 w-full rounded-xl border border-forest/15 bg-cream/35 px-3.5 py-2 text-sm text-ink focus:border-forest focus:bg-white focus:outline-none';
  const labelClass = 'block text-xs font-semibold uppercase tracking-wider text-muted';
  const sectionClass = 'rounded-2xl border border-forest/10 bg-white p-5 space-y-4';

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submitForm(true);
      }}
      className="space-y-6"
    >
      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      )}
      {imageMessage && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
          {imageMessage}
        </div>
      )}

      {/* A. Basic Product Information */}
      <section className={sectionClass}>
        <h3 className="font-display text-lg font-semibold text-ink">
          1. Basic Product Information
        </h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="prod-name" className={labelClass}>Plant Name *</label>
            <input id="prod-name" type="text" required value={form.name} onChange={handleField('name')} placeholder="e.g. Monstera Deliciosa" className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-sci" className={labelClass}>Scientific / Botanical Name</label>
            <input id="prod-sci" type="text" value={form.scientific_name} onChange={handleField('scientific_name')} placeholder="e.g. Monstera deliciosa" className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-category" className={labelClass}>Category *</label>
            <select id="prod-category" required value={form.category} onChange={handleField('category')} className={inputClass}>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>{cat.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="prod-subcat" className={labelClass}>Subcategory</label>
            <input id="prod-subcat" type="text" value={form.subcategory} onChange={handleField('subcategory')} placeholder="e.g. Tropical Foliage" className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-brand" className={labelClass}>Brand / Nursery Name</label>
            <input id="prod-brand" type="text" value={form.brand_name} onChange={handleField('brand_name')} className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-tags" className={labelClass}>Tags (comma-separated)</label>
            <input id="prod-tags" type="text" value={form.tags} onChange={handleField('tags')} placeholder="air-purifying, tabletop, gift" className={inputClass} />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="prod-short" className={labelClass}>Short Description</label>
            <input id="prod-short" type="text" maxLength={300} value={form.short_description} onChange={handleField('short_description')} placeholder="One-line highlight shown on listings" className={inputClass} />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="prod-desc" className={labelClass}>Detailed Description *</label>
            <textarea id="prod-desc" rows={3} required value={form.description} onChange={handleField('description')} className={inputClass} />
          </div>
        </div>
      </section>

      {/* B. Pricing & Inventory */}
      <section className={sectionClass}>
        <div className="flex items-center justify-between">
          <h3 className="font-display text-lg font-semibold text-ink">
            2. Pricing &amp; Inventory
          </h3>
          {discountPreview > 0 && (
            <span className="rounded-full bg-terracotta/15 px-3 py-1 text-xs font-semibold text-terracotta-dark">
              {discountPreview}% Automatic Discount
            </span>
          )}
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="prod-sku" className={labelClass}>SKU *</label>
            <input id="prod-sku" type="text" required value={form.sku} onChange={handleField('sku')} placeholder="GN-PLANT-101" className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-price" className={labelClass}>Selling Price (₹) *</label>
            <input id="prod-price" type="number" step="0.01" min="1" required value={form.price} onChange={handleField('price')} className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-discount" className={labelClass}>Discount Price (₹)</label>
            <input id="prod-discount" type="number" step="0.01" min="1" value={form.discount_price} onChange={handleField('discount_price')} className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-cost" className={labelClass}>Cost Price (₹, Seller-Only)</label>
            <input id="prod-cost" type="number" step="0.01" min="0" value={form.cost_price} onChange={handleField('cost_price')} placeholder="Private to you" className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-tax" className={labelClass}>Tax Rate (%)</label>
            <input id="prod-tax" type="number" step="0.01" min="0" max="100" value={form.tax_rate} onChange={handleField('tax_rate')} className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-stock" className={labelClass}>Available Stock *</label>
            <input id="prod-stock" type="number" min="0" required value={form.stock_quantity} onChange={handleField('stock_quantity')} className={inputClass} />
          </div>
          <div>
            <label htmlFor="prod-lowstock" className={labelClass}>Low-Stock Threshold</label>
            <input id="prod-lowstock" type="number" min="0" value={form.low_stock_threshold} onChange={handleField('low_stock_threshold')} className={inputClass} />
          </div>
          <div className="flex items-end pb-2 sm:col-span-2">
            <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-ink">
              <input type="checkbox" checked={form.is_active} onChange={handleField('is_active')} className="h-4 w-4 accent-forest" />
              Listing Available / Active
            </label>
          </div>
        </div>
      </section>

      {/* C. Plant Characteristics */}
      <section className={sectionClass}>
        <h3 className="font-display text-lg font-semibold text-ink">
          3. Plant Care &amp; Botanical Parameters
        </h3>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className={labelClass}>Plant Type</label>
            <input type="text" value={form.plant_type} onChange={handleField('plant_type')} placeholder="Succulent, Fern, Creeper..." className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Sunlight</label>
            <select value={form.sunlight} onChange={handleField('sunlight')} className={inputClass}>
              <option value="">Not specified</option>
              <option value="LOW">Low Light</option>
              <option value="INDIRECT">Indirect Sunlight</option>
              <option value="DIRECT">Direct Sunlight</option>
              <option value="FULL">Full Sunlight</option>
            </select>
          </div>
          <div>
            <label className={labelClass}>Suitability</label>
            <select value={form.suitability} onChange={handleField('suitability')} className={inputClass}>
              <option value="">Not specified</option>
              <option value="INDOOR">Indoor</option>
              <option value="OUTDOOR">Outdoor</option>
              <option value="BOTH">Indoor and Outdoor</option>
            </select>
          </div>
          <div>
            <label className={labelClass}>Watering Frequency</label>
            <input type="text" value={form.watering_frequency} onChange={handleField('watering_frequency')} placeholder="Every 5-7 days" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Soil Type</label>
            <input type="text" value={form.soil_type} onChange={handleField('soil_type')} placeholder="Well-draining coco-peat" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Humidity Requirements</label>
            <input type="text" value={form.humidity_requirements} onChange={handleField('humidity_requirements')} placeholder="Moderate (40-60%)" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Temperature Range</label>
            <input type="text" value={form.temperature_range} onChange={handleField('temperature_range')} placeholder="18°C - 30°C" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Plant Height</label>
            <input type="text" value={form.height} onChange={handleField('height')} placeholder="35 cm" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Plant Width</label>
            <input type="text" value={form.plant_width} onChange={handleField('plant_width')} placeholder="25 cm" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Pot Size</label>
            <input type="text" value={form.pot_size} onChange={handleField('pot_size')} placeholder="6 inches" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Pot Material</label>
            <input type="text" value={form.pot_material} onChange={handleField('pot_material')} placeholder="Terracotta / Nursery pot" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Flowering Season</label>
            <input type="text" value={form.flowering_season} onChange={handleField('flowering_season')} placeholder="Spring - Summer" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Growth Rate</label>
            <input type="text" value={form.growth_rate} onChange={handleField('growth_rate')} placeholder="Moderate" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Plant Age</label>
            <input type="text" value={form.plant_age} onChange={handleField('plant_age')} placeholder="6 months" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Difficulty Level</label>
            <select value={form.difficulty_level} onChange={handleField('difficulty_level')} className={inputClass}>
              <option value="">Not specified</option>
              <option value="EASY">Beginner Friendly</option>
              <option value="MODERATE">Moderate Care</option>
              <option value="EXPERT">Experienced Grower</option>
            </select>
          </div>
          <div>
            <label className={labelClass}>Pet Safety</label>
            <select value={form.pet_safe} onChange={handleField('pet_safe')} className={inputClass}>
              <option value="">Not specified</option>
              <option value="true">Pet Friendly</option>
              <option value="false">Keep Away from Pets</option>
            </select>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className={labelClass}>Watering Instructions</label>
            <textarea rows={2} value={form.watering_instructions} onChange={handleField('watering_instructions')} className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Fertilizer Requirements</label>
            <textarea rows={2} value={form.fertilizer_requirements} onChange={handleField('fertilizer_requirements')} className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Maintenance Instructions</label>
            <textarea rows={2} value={form.maintenance_instructions} onChange={handleField('maintenance_instructions')} className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Propagation Instructions</label>
            <textarea rows={2} value={form.propagation_instructions} onChange={handleField('propagation_instructions')} className={inputClass} />
          </div>
        </div>
      </section>

      {/* D. Delivery Information */}
      <section className={sectionClass}>
        <h3 className="font-display text-lg font-semibold text-ink">
          4. Delivery &amp; Packaging Information
        </h3>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className={labelClass}>Weight (grams)</label>
            <input type="number" min="0" value={form.weight_grams} onChange={handleField('weight_grams')} placeholder="1200" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Package Dimensions</label>
            <input type="text" value={form.package_dimensions} onChange={handleField('package_dimensions')} placeholder="20 x 20 x 40 cm" className={inputClass} />
          </div>
          <div>
            <label className={labelClass}>Estimated Dispatch (days)</label>
            <input type="number" min="1" value={form.estimated_dispatch_days} onChange={handleField('estimated_dispatch_days')} className={inputClass} />
          </div>
          <div className="sm:col-span-2">
            <label className={labelClass}>Delivery Restrictions</label>
            <input type="text" value={form.delivery_restrictions} onChange={handleField('delivery_restrictions')} placeholder="e.g. Metro cities only for fragile ceramic pots" className={inputClass} />
          </div>
          <div className="flex flex-wrap items-center gap-4 pt-4">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-ink">
              <input type="checkbox" checked={form.shipping_available} onChange={handleField('shipping_available')} className="h-4 w-4 accent-forest" />
              Shipping Available
            </label>
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-ink">
              <input type="checkbox" checked={form.return_eligible} onChange={handleField('return_eligible')} className="h-4 w-4 accent-forest" />
              Return Eligible
            </label>
          </div>
        </div>
      </section>

      {/* E. Product Images (Cloudinary) */}
      <section className="rounded-2xl border border-forest/15 bg-cream/40 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
              <ImagePlus className="h-4 w-4 text-forest" />
              5. Product Images (Cloudinary)
            </h3>
            <p className="text-xs text-muted">
              Upload up to 8 JPG, PNG, or WEBP images (max 5 MB each), reorder, edit alt text, and choose a primary photo.
            </p>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-forest/25 bg-white px-4 py-2 text-xs font-semibold text-forest transition hover:bg-forest hover:text-cream">
            <Upload className="h-3.5 w-3.5" />
            Choose Images
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={handleFilePick}
              className="hidden"
            />
          </label>
        </div>

        {existingImages.length > 0 && (
          <div className="mt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
              Saved Images ({existingImages.length})
            </p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {existingImages.map((img, idx) => (
                <div
                  key={img.id}
                  className={`overflow-hidden rounded-xl border bg-white ${
                    img.is_primary ? 'border-forest ring-1 ring-forest/30' : 'border-forest/15'
                  }`}
                >
                  <img src={img.image_url} alt={img.alt_text || form.name} className="h-28 w-full object-cover" />
                  <div className="space-y-2 p-2.5 text-[11px]">
                    <div className="flex gap-1">
                      <input
                        type="text"
                        placeholder="Alt text"
                        value={altEdits[img.id] ?? img.alt_text ?? ''}
                        onChange={(e) => setAltEdits((prev) => ({ ...prev, [img.id]: e.target.value }))}
                        className="min-w-0 flex-1 rounded border border-forest/15 px-2 py-1 text-[11px]"
                      />
                      <button
                        type="button"
                        onClick={() => handleSaveAltText(img.id)}
                        className="rounded bg-cream-dark px-2 py-1 font-semibold text-forest hover:bg-sage/30"
                      >
                        Save
                      </button>
                    </div>
                    <div className="flex items-center justify-between">
                      <button
                        type="button"
                        onClick={() => handleSetPrimaryExisting(img.id)}
                        className={`inline-flex items-center gap-1 font-semibold ${
                          img.is_primary ? 'text-forest' : 'text-muted hover:text-forest'
                        }`}
                      >
                        <Star className={`h-3 w-3 ${img.is_primary ? 'fill-current' : ''}`} />
                        {img.is_primary ? 'Primary' : 'Primary?'}
                      </button>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          disabled={idx === 0}
                          onClick={() => handleMoveExisting(idx, -1)}
                          aria-label="Move left"
                          className="rounded p-1 hover:bg-cream-dark disabled:opacity-30"
                        >
                          <ArrowLeft className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          disabled={idx === existingImages.length - 1}
                          onClick={() => handleMoveExisting(idx, 1)}
                          aria-label="Move right"
                          className="rounded p-1 hover:bg-cream-dark disabled:opacity-30"
                        >
                          <ArrowRight className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteExistingImage(img.id)}
                          aria-label="Delete image"
                          className="rounded p-1 text-muted hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {pendingFiles.length > 0 && (
          <div className="mt-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">
              Preview — Ready to Upload ({pendingFiles.length})
            </p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {pendingFiles.map((file, idx) => {
                const isPrimary = existingImages.length === 0 && pendingPrimaryIdx === idx;
                return (
                  <div
                    key={`${file.name}-${idx}`}
                    className={`overflow-hidden rounded-xl border bg-white text-xs ${
                      isPrimary ? 'border-forest ring-1 ring-forest/30' : 'border-forest/15'
                    }`}
                  >
                    {pendingPreviews[idx] && (
                      <img src={pendingPreviews[idx]} alt={file.name} className="h-24 w-full object-cover" />
                    )}
                    <div className="p-2">
                      <p className="truncate font-medium text-ink">{file.name}</p>
                      <div className="mt-1.5 flex items-center justify-between">
                        {existingImages.length === 0 && (
                          <button
                            type="button"
                            onClick={() => setPendingPrimaryIdx(idx)}
                            className={`inline-flex items-center gap-1 text-[11px] font-semibold ${
                              isPrimary ? 'text-forest' : 'text-muted hover:text-forest'
                            }`}
                          >
                            <Star className={`h-3 w-3 ${isPrimary ? 'fill-current' : ''}`} />
                            {isPrimary ? 'Primary' : 'Make Primary'}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => handleRemovePending(idx)}
                          className="ml-auto text-muted hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-forest/10 pt-4">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-full border border-forest/20 bg-white px-5 py-2.5 text-sm font-medium text-ink hover:bg-cream-dark"
        >
          Cancel
        </button>
        <button
          type="button"
          disabled={saving}
          onClick={() => submitForm(false)}
          className="inline-flex items-center gap-2 rounded-full border border-forest/25 bg-white px-5 py-2.5 text-sm font-semibold text-forest hover:bg-cream disabled:opacity-60"
        >
          <Save className="h-4 w-4" />
          Save as Draft
        </button>
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-full bg-forest px-7 py-2.5 text-sm font-semibold text-cream transition hover:bg-forest-dark disabled:opacity-60"
        >
          <Send className="h-4 w-4" />
          {uploadingImages
            ? 'Uploading images...'
            : saving
              ? 'Saving...'
              : product
                ? 'Save & Submit'
                : 'Submit for Approval'}
        </button>
      </div>
    </form>
  );
}
