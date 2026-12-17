import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, ImagePlus, Star, Trash2 } from 'lucide-react';
import { adminService } from '../../api/adminService';
import Button from '../common/Button';
import PlantImage from '../common/PlantImage';
import { Input, Select, Textarea } from '../common/Input';
import { parseApiError } from '../../utils/formatters';
import {
  buildProductPayload,
  emptyAdminProductForm,
  mapApiFieldErrors,
  productToFormState,
  validateImageFiles,
  validateProductForm,
} from '../../utils/productAdmin';

function Section({ title, description, children }) {
  return (
    <section className="rounded-2xl border border-forest/10 bg-cream/25 p-4 sm:p-5">
      <h3 className="font-display text-lg font-semibold text-ink">{title}</h3>
      {description && <p className="mt-0.5 text-xs text-muted">{description}</p>}
      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
    </section>
  );
}

function Checkbox({ label, checked, onChange, disabled }) {
  return (
    <label className="flex items-start gap-2 text-sm text-ink">
      <input
        type="checkbox"
        checked={Boolean(checked)}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        className="mt-0.5 h-4 w-4 rounded border-forest/30 text-forest"
      />
      <span>{label}</span>
    </label>
  );
}

export default function AdminProductForm({
  product = null,
  categories = [],
  sellerOptions = [],
  saving = false,
  onSave,
  onCancel,
}) {
  const [form, setForm] = useState(() => (product ? productToFormState(product) : emptyAdminProductForm()));
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [images, setImages] = useState(() => (Array.isArray(product?.images) ? product.images : []));
  const [pendingFiles, setPendingFiles] = useState([]);
  const [pendingPrimaryIndex, setPendingPrimaryIndex] = useState(0);
  const [imageError, setImageError] = useState('');
  const [imageBusy, setImageBusy] = useState(false);
  const pendingRef = useRef(pendingFiles);
  const fileInputRef = useRef(null);

  useEffect(() => {
    pendingRef.current = pendingFiles;
  }, [pendingFiles]);

  useEffect(() => () => {
    pendingRef.current.forEach((file) => URL.revokeObjectURL(file.preview));
  }, []);

  const disabled = saving || imageBusy;

  const updateField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => (prev[field] ? { ...prev, [field]: '' } : prev));
  };

  const handlePickImages = (event) => {
    const result = validateImageFiles(event.target.files, images.length + pendingFiles.length);
    if (!result.valid) {
      setImageError(result.error);
      event.target.value = '';
      return;
    }
    setImageError('');
    const additions = result.files.map((file) => ({
      file,
      name: file.name,
      preview: URL.createObjectURL(file),
    }));
    if (images.length === 0 && pendingFiles.length === 0) setPendingPrimaryIndex(0);
    setPendingFiles((prev) => [...prev, ...additions]);
    event.target.value = '';
  };

  const removePending = (index) => {
    setPendingFiles((prev) => {
      URL.revokeObjectURL(prev[index]?.preview);
      return prev.filter((_, idx) => idx !== index);
    });
    setPendingPrimaryIndex((current) => {
      if (current === index) return 0;
      if (current > index) return current - 1;
      return current;
    });
  };

  const applyImageResponse = (data) => {
    if (Array.isArray(data?.images)) setImages(data.images);
    if (data?.primary_image_url) {
      setForm((prev) => ({ ...prev, image_url: data.primary_image_url }));
    }
  };

  const runImageAction = async (action) => {
    if (!product?.id) return;
    setImageBusy(true);
    setImageError('');
    try {
      applyImageResponse(await action());
    } catch (err) {
      setImageError(parseApiError(err, 'Could not update product images.'));
    } finally {
      setImageBusy(false);
    }
  };

  const setPrimary = (image) => {
    runImageAction(() => adminService.setPrimaryImage(product.id, image.id));
  };

  const moveImage = (index, direction) => {
    const target = index + direction;
    if (target < 0 || target >= images.length) return;
    const reordered = [...images];
    [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
    runImageAction(() => adminService.reorderProductImages(
      product.id,
      reordered.map((image) => image.id)
    ));
  };

  const removeExisting = (image) => {
    if (!window.confirm('Remove this image from the product?')) return;
    runImageAction(() => adminService.deleteProductImage(product.id, image.id));
  };

  const editAltText = (image) => {
    const next = window.prompt('Image alt text', image.alt_text || '');
    if (next === null || next === (image.alt_text || '')) return;
    runImageAction(() => adminService.updateProductImage(product.id, image.id, { alt_text: next }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const nextErrors = validateProductForm(form);
    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      setSubmitError('Please correct the highlighted fields before saving.');
      return;
    }
    setErrors({});
    setSubmitError('');
    try {
      await onSave(
        buildProductPayload(form),
        pendingFiles.map((item) => item.file),
        images.length === 0 ? pendingPrimaryIndex : null
      );
    } catch (err) {
      setSubmitError(parseApiError(err, 'Could not save this product.'));
      setErrors(mapApiFieldErrors(err));
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      {submitError && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {submitError}
        </div>
      )}

      <fieldset disabled={disabled} className="space-y-5">
        <Section title="Basic information" description="Core details shown on the storefront.">
          <Input
            id="admin-product-name"
            label="Product name *"
            value={form.name}
            error={errors.name}
            onChange={(event) => updateField('name', event.target.value)}
            maxLength={200}
          />
          <Input
            id="admin-product-slug"
            label="URL slug"
            value={form.slug}
            error={errors.slug}
            helperText="Leave blank to generate from the product name."
            onChange={(event) => updateField('slug', event.target.value)}
          />
          <Input
            id="admin-product-sku"
            label="SKU *"
            value={form.sku}
            error={errors.sku}
            onChange={(event) => updateField('sku', event.target.value)}
            maxLength={50}
          />
          <Select
            id="admin-product-category"
            label="Category *"
            value={form.category}
            error={errors.category}
            onChange={(event) => updateField('category', event.target.value)}
          >
            <option value="">Select a category</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </Select>
          <Select
            id="admin-product-seller"
            label="Store owner"
            value={form.seller}
            error={errors.seller}
            helperText="Leave blank for a GreenNest-owned product."
            onChange={(event) => updateField('seller', event.target.value)}
          >
            <option value="">GreenNest (platform-owned)</option>
            {sellerOptions.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </Select>
          <Input
            id="admin-product-scientific-name"
            label="Scientific name"
            value={form.scientific_name}
            onChange={(event) => updateField('scientific_name', event.target.value)}
          />
          <Input
            id="admin-product-subcategory"
            label="Subcategory"
            value={form.subcategory}
            onChange={(event) => updateField('subcategory', event.target.value)}
          />
          <Input
            id="admin-product-brand"
            label="Brand"
            value={form.brand_name}
            onChange={(event) => updateField('brand_name', event.target.value)}
          />
          <Input
            id="admin-product-tags"
            label="Tags"
            value={form.tags}
            helperText="Comma separated search terms."
            onChange={(event) => updateField('tags', event.target.value)}
          />
          <Input
            id="admin-product-short-description"
            label="Short description"
            value={form.short_description}
            onChange={(event) => updateField('short_description', event.target.value)}
            maxLength={300}
          />
          <Textarea
            id="admin-product-description"
            label="Description *"
            value={form.description}
            error={errors.description}
            rows={4}
            wrapperClassName="sm:col-span-2 lg:col-span-3"
            onChange={(event) => updateField('description', event.target.value)}
          />
        </Section>

        <Section title="Pricing and inventory" description="Prices are shown in INR.">
          <Input
            id="admin-product-price"
            label="Price *"
            type="number"
            min="0"
            step="0.01"
            value={form.price}
            error={errors.price}
            onChange={(event) => updateField('price', event.target.value)}
          />
          <Input
            id="admin-product-discount"
            label="Discount price"
            type="number"
            min="0"
            step="0.01"
            value={form.discount_price}
            error={errors.discount_price}
            onChange={(event) => updateField('discount_price', event.target.value)}
          />
          <Input
            id="admin-product-cost"
            label="Cost price (internal)"
            type="number"
            min="0"
            step="0.01"
            value={form.cost_price}
            error={errors.cost_price}
            onChange={(event) => updateField('cost_price', event.target.value)}
          />
          <Input
            id="admin-product-tax"
            label="Tax rate (%)"
            type="number"
            min="0"
            max="100"
            step="0.01"
            value={form.tax_rate}
            error={errors.tax_rate}
            onChange={(event) => updateField('tax_rate', event.target.value)}
          />
          <Input
            id="admin-product-stock"
            label="Stock quantity"
            type="number"
            min="0"
            step="1"
            value={form.stock_quantity}
            error={errors.stock_quantity}
            onChange={(event) => updateField('stock_quantity', event.target.value)}
          />
          <Input
            id="admin-product-low-stock"
            label="Low-stock threshold"
            type="number"
            min="0"
            step="1"
            value={form.low_stock_threshold}
            error={errors.low_stock_threshold}
            onChange={(event) => updateField('low_stock_threshold', event.target.value)}
          />
        </Section>

        <Section title="Botanical details" description="Optional care and growing information.">
          <Input
            id="admin-product-plant-type"
            label="Plant type"
            value={form.plant_type}
            onChange={(event) => updateField('plant_type', event.target.value)}
          />
          <Select
            id="admin-product-sunlight"
            label="Sunlight"
            value={form.sunlight}
            onChange={(event) => updateField('sunlight', event.target.value)}
          >
            <option value="">Adaptable</option>
            <option value="LOW">Low light</option>
            <option value="INDIRECT">Indirect sunlight</option>
            <option value="DIRECT">Direct sunlight</option>
            <option value="FULL">Full sunlight</option>
          </Select>
          <Select
            id="admin-product-suitability"
            label="Suitability"
            value={form.suitability}
            onChange={(event) => updateField('suitability', event.target.value)}
          >
            <option value="">Not specified</option>
            <option value="INDOOR">Indoor</option>
            <option value="OUTDOOR">Outdoor</option>
            <option value="BOTH">Indoor and outdoor</option>
          </Select>
          <Select
            id="admin-product-difficulty"
            label="Difficulty level"
            value={form.difficulty_level}
            onChange={(event) => updateField('difficulty_level', event.target.value)}
          >
            <option value="">Not specified</option>
            <option value="EASY">Beginner friendly</option>
            <option value="MODERATE">Moderate care</option>
            <option value="EXPERT">Experienced grower</option>
          </Select>
          <Select
            id="admin-product-pet-safe"
            label="Pet safe"
            value={form.pet_safe}
            onChange={(event) => updateField('pet_safe', event.target.value)}
          >
            <option value="">Unknown</option>
            <option value="true">Yes</option>
            <option value="false">No</option>
          </Select>
          <Input
            id="admin-product-watering"
            label="Watering frequency"
            value={form.watering_frequency}
            onChange={(event) => updateField('watering_frequency', event.target.value)}
          />
          <Input
            id="admin-product-soil"
            label="Soil type"
            value={form.soil_type}
            onChange={(event) => updateField('soil_type', event.target.value)}
          />
          <Input
            id="admin-product-humidity"
            label="Humidity requirements"
            value={form.humidity_requirements}
            onChange={(event) => updateField('humidity_requirements', event.target.value)}
          />
          <Input
            id="admin-product-temperature"
            label="Temperature range"
            value={form.temperature_range}
            onChange={(event) => updateField('temperature_range', event.target.value)}
          />
          <Input
            id="admin-product-height"
            label="Height"
            value={form.height}
            onChange={(event) => updateField('height', event.target.value)}
          />
          <Input
            id="admin-product-width"
            label="Plant width"
            value={form.plant_width}
            onChange={(event) => updateField('plant_width', event.target.value)}
          />
          <Input
            id="admin-product-pot-size"
            label="Pot size"
            value={form.pot_size}
            onChange={(event) => updateField('pot_size', event.target.value)}
          />
          <Input
            id="admin-product-pot-material"
            label="Pot material"
            value={form.pot_material}
            onChange={(event) => updateField('pot_material', event.target.value)}
          />
          <Input
            id="admin-product-flowering-season"
            label="Flowering season"
            value={form.flowering_season}
            onChange={(event) => updateField('flowering_season', event.target.value)}
          />
          <Input
            id="admin-product-growth-rate"
            label="Growth rate"
            value={form.growth_rate}
            onChange={(event) => updateField('growth_rate', event.target.value)}
          />
          <Input
            id="admin-product-age"
            label="Plant age"
            value={form.plant_age}
            onChange={(event) => updateField('plant_age', event.target.value)}
          />
          <Textarea
            id="admin-product-watering-instructions"
            label="Watering instructions"
            value={form.watering_instructions}
            rows={3}
            wrapperClassName="sm:col-span-2"
            onChange={(event) => updateField('watering_instructions', event.target.value)}
          />
          <Textarea
            id="admin-product-fertilizer"
            label="Fertilizer requirements"
            value={form.fertilizer_requirements}
            rows={3}
            wrapperClassName="sm:col-span-2"
            onChange={(event) => updateField('fertilizer_requirements', event.target.value)}
          />
          <Textarea
            id="admin-product-maintenance"
            label="Maintenance instructions"
            value={form.maintenance_instructions}
            rows={3}
            wrapperClassName="sm:col-span-2"
            onChange={(event) => updateField('maintenance_instructions', event.target.value)}
          />
          <Textarea
            id="admin-product-propagation"
            label="Propagation instructions"
            value={form.propagation_instructions}
            rows={3}
            wrapperClassName="sm:col-span-2"
            onChange={(event) => updateField('propagation_instructions', event.target.value)}
          />
        </Section>

        <Section title="Delivery and status" description="Control visibility and marketplace approval.">
          <Input
            id="admin-product-weight"
            label="Weight (grams)"
            type="number"
            min="0"
            step="1"
            value={form.weight_grams}
            error={errors.weight_grams}
            onChange={(event) => updateField('weight_grams', event.target.value)}
          />
          <Input
            id="admin-product-dispatch"
            label="Estimated dispatch days"
            type="number"
            min="0"
            max="365"
            step="1"
            value={form.estimated_dispatch_days}
            error={errors.estimated_dispatch_days}
            onChange={(event) => updateField('estimated_dispatch_days', event.target.value)}
          />
          <Input
            id="admin-product-package-dimensions"
            label="Package dimensions"
            value={form.package_dimensions}
            onChange={(event) => updateField('package_dimensions', event.target.value)}
          />
          <Textarea
            id="admin-product-delivery-restrictions"
            label="Delivery restrictions"
            value={form.delivery_restrictions}
            rows={3}
            wrapperClassName="sm:col-span-2"
            onChange={(event) => updateField('delivery_restrictions', event.target.value)}
          />
          <Select
            id="admin-product-approval"
            label="Approval status"
            value={form.approval_status}
            error={errors.approval_status}
            onChange={(event) => updateField('approval_status', event.target.value)}
          >
            <option value="APPROVED">Approved</option>
            <option value="PENDING">Pending</option>
            <option value="REJECTED">Rejected</option>
            <option value="DRAFT">Draft</option>
            <option value="INACTIVE">Inactive</option>
          </Select>
          <Input
            id="admin-product-rejection-reason"
            label="Rejection reason"
            value={form.rejection_reason}
            error={errors.rejection_reason}
            helperText="Required when approval status is Rejected."
            onChange={(event) => updateField('rejection_reason', event.target.value)}
          />
          <div className="space-y-3 sm:col-span-2 lg:col-span-3">
            <Checkbox
              label="Active (visible to customers when approved)"
              checked={form.is_active}
              disabled={disabled}
              onChange={(value) => updateField('is_active', value)}
            />
            <Checkbox
              label="Featured product"
              checked={form.is_featured}
              disabled={disabled}
              onChange={(value) => updateField('is_featured', value)}
            />
            <Checkbox
              label="Shipping available"
              checked={form.shipping_available}
              disabled={disabled}
              onChange={(value) => updateField('shipping_available', value)}
            />
            <Checkbox
              label="Return eligible"
              checked={form.return_eligible}
              disabled={disabled}
              onChange={(value) => updateField('return_eligible', value)}
            />
          </div>
        </Section>

        <section className="rounded-2xl border border-forest/10 bg-cream/25 p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="font-display text-lg font-semibold text-ink">Product images</h3>
              <p className="mt-0.5 text-xs text-muted">JPG, PNG or WEBP up to 5 MB each. Up to 8 images total.</p>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-full bg-forest px-4 py-2 text-xs font-semibold text-cream hover:bg-forest-dark">
              <ImagePlus className="h-4 w-4" />
              Choose images
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                className="hidden"
                disabled={disabled}
                onChange={handlePickImages}
              />
            </label>
          </div>

          {imageError && <p role="alert" className="mt-3 text-xs text-red-700">{imageError}</p>}
          {imageBusy && <p className="mt-3 text-xs text-forest">Updating gallery...</p>}

          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {images.map((image, index) => (
              <div key={image.id} className="rounded-xl border border-forest/10 bg-white p-2">
                <div className="relative h-28 overflow-hidden rounded-lg bg-cream-dark">
                  <PlantImage src={image.image_url} alt={image.alt_text || 'Product image'} className="h-full w-full" />
                  {image.is_primary && (
                    <span className="absolute top-1.5 left-1.5 inline-flex items-center gap-1 rounded-full bg-forest/90 px-2 py-0.5 text-[10px] font-semibold text-cream">
                      <Star className="h-2.5 w-2.5" /> Primary
                    </span>
                  )}
                </div>
                <p className="mt-2 truncate text-xs text-muted" title={image.alt_text}>{image.alt_text || 'No alt text'}</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <button type="button" disabled={disabled} onClick={() => setPrimary(image)} className="rounded-full border border-forest/15 px-2 py-1 text-[11px] font-semibold text-forest">Primary</button>
                  <button type="button" disabled={disabled || index === 0} onClick={() => moveImage(index, -1)} aria-label="Move image left" className="rounded-full border border-forest/15 p-1 text-forest disabled:opacity-40"><ArrowLeft className="h-3 w-3" /></button>
                  <button type="button" disabled={disabled || index === images.length - 1} onClick={() => moveImage(index, 1)} aria-label="Move image right" className="rounded-full border border-forest/15 p-1 text-forest disabled:opacity-40"><ArrowRight className="h-3 w-3" /></button>
                  <button type="button" disabled={disabled} onClick={() => editAltText(image)} className="rounded-full border border-forest/15 px-2 py-1 text-[11px] font-semibold text-forest">Alt text</button>
                  <button type="button" disabled={disabled} onClick={() => removeExisting(image)} aria-label="Delete image" className="rounded-full border border-red-200 px-2 py-1 text-[11px] font-semibold text-red-700"><Trash2 className="h-3 w-3" /></button>
                </div>
              </div>
            ))}

            {pendingFiles.map((item, index) => (
              <div key={`${item.name}-${index}`} className="rounded-xl border border-dashed border-forest/25 bg-white p-2">
                <div className="relative h-28 overflow-hidden rounded-lg bg-cream-dark">
                  <img src={item.preview} alt={item.name} className="h-full w-full object-cover" />
                  {images.length === 0 && pendingPrimaryIndex === index && (
                    <span className="absolute top-1.5 left-1.5 rounded-full bg-terracotta px-2 py-0.5 text-[10px] font-semibold text-white">Primary</span>
                  )}
                </div>
                <p className="mt-2 truncate text-xs text-muted" title={item.name}>{item.name}</p>
                <div className="mt-2 flex gap-1.5">
                  {images.length === 0 && (
                    <button type="button" disabled={disabled} onClick={() => setPendingPrimaryIndex(index)} className="rounded-full border border-forest/15 px-2 py-1 text-[11px] font-semibold text-forest">Make primary</button>
                  )}
                  <button type="button" disabled={disabled} onClick={() => removePending(index)} className="rounded-full border border-red-200 px-2 py-1 text-[11px] font-semibold text-red-700">Remove</button>
                </div>
              </div>
            ))}

            {images.length === 0 && pendingFiles.length === 0 && (
              <div className="rounded-xl border border-dashed border-forest/15 bg-white/60 p-6 text-center text-xs text-muted sm:col-span-2 lg:col-span-4">
                No images yet. New images are uploaded after the product is saved.
              </div>
            )}
          </div>
        </section>
      </fieldset>

      <div className="flex flex-wrap justify-end gap-3 border-t border-forest/10 pt-4">
        <Button type="button" variant="secondary" onClick={onCancel} disabled={disabled}>Cancel</Button>
        <Button type="submit" loading={saving} disabled={imageBusy}>
          {product ? 'Save changes' : 'Add product'}
        </Button>
      </div>
    </form>
  );
}
