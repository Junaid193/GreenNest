import { useCallback, useEffect, useState } from 'react';
import { Briefcase, CheckCircle2, Home, MapPin, Pencil, Plus, Star, Trash2 } from 'lucide-react';
import { addressService } from '../api/addressService';
import { useAuth } from '../context/AuthContext';
import { parseApiError } from '../utils/formatters';
import AddressForm from '../components/addresses/AddressForm';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';

function TypeIcon({ type }) {
  if (type === 'WORK') return <Briefcase className="h-4 w-4" aria-hidden="true" />;
  if (type === 'HOME') return <Home className="h-4 w-4" aria-hidden="true" />;
  return <MapPin className="h-4 w-4" aria-hidden="true" />;
}

export default function AddressesPage() {
  const { user } = useAuth();
  const [addresses, setAddresses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState('');
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [statusMessage, setStatusMessage] = useState('');

  // mode: 'list' | 'create' | 'edit'
  const [mode, setMode] = useState('list');
  const [editingAddress, setEditingAddress] = useState(null);

  const loadAddresses = useCallback(async () => {
    setLoading(true);
    setPageError('');
    try {
      const res = await addressService.getAddresses();
      setAddresses(res.items);
    } catch (err) {
      setPageError(parseApiError(err, 'Could not load your saved addresses.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAddresses();
  }, [loadAddresses]);

  const handleOpenCreate = () => {
    setEditingAddress(null);
    setFormError('');
    setStatusMessage('');
    setMode('create');
  };

  const handleOpenEdit = (address) => {
    setEditingAddress(address);
    setFormError('');
    setStatusMessage('');
    setMode('edit');
  };

  const handleCancelForm = () => {
    setEditingAddress(null);
    setFormError('');
    setMode('list');
  };

  const handleSaveAddress = async (payload) => {
    setFormError('');
    setSubmitting(true);
    try {
      if (mode === 'edit' && editingAddress) {
        await addressService.updateAddress(editingAddress.id, payload);
        setStatusMessage('Address updated.');
      } else {
        await addressService.createAddress(payload);
        setStatusMessage('Address saved.');
      }
      await loadAddresses();
      setEditingAddress(null);
      setMode('list');
    } catch (err) {
      setFormError(parseApiError(err, 'Please verify the address details and try again.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSetDefault = async (address) => {
    setPageError('');
    setStatusMessage('');
    setBusyId(address.id);
    try {
      await addressService.updateAddress(address.id, { is_default: true });
      await loadAddresses();
      setStatusMessage('Default delivery address updated.');
    } catch (err) {
      setPageError(parseApiError(err, 'Could not update default address.'));
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (address) => {
    setPageError('');
    setStatusMessage('');
    setBusyId(address.id);
    try {
      await addressService.deleteAddress(address.id);
      await loadAddresses();
      setStatusMessage('Address removed.');
    } catch (err) {
      setPageError(parseApiError(err, 'Could not delete address.'));
    } finally {
      setBusyId(null);
    }
  };

  const secondaryActionClass =
    'inline-flex items-center justify-center gap-2 rounded-full border border-[#252B23]/15 bg-white px-4 py-2 text-xs font-medium text-[#252B23] transition-colors hover:border-[#123D25]/35 hover:text-[#123D25] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/15 disabled:cursor-not-allowed disabled:opacity-50';
  const primaryActionClass =
    'inline-flex items-center justify-center gap-2 rounded-full bg-[#123D25] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#1B472A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20 disabled:cursor-not-allowed disabled:opacity-50';
  const destructiveActionClass =
    'inline-flex items-center justify-center gap-2 rounded-full px-3 py-2 text-xs font-medium text-[#77736A] transition-colors hover:bg-red-50 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-200 disabled:cursor-not-allowed disabled:opacity-50';

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <header className="border-b border-[#252B23]/10 pb-7">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#77736A]">
              Delivery addresses
            </p>
            <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-[#252B23] sm:text-[2rem]">
              Saved addresses
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-[#77736A]">
              Manage the locations where your plants are delivered. Keep details accurate for a smooth checkout.
            </p>
          </div>

          {mode === 'list' && (
            <button
              type="button"
              onClick={handleOpenCreate}
              className="inline-flex items-center gap-2 rounded-full bg-[#123D25] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1B472A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#123D25]/20"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add address
            </button>
          )}
        </div>
      </header>

      {statusMessage && (
        <div
          role="status"
          className="mt-6 flex items-start gap-3 rounded-xl border border-emerald-200/80 bg-emerald-50/70 px-4 py-3 text-sm text-emerald-800"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{statusMessage}</span>
        </div>
      )}

      {pageError && (
        <div
          role="alert"
          className="mt-6 rounded-xl border border-red-200/80 bg-red-50/70 px-4 py-3 text-sm text-red-700"
        >
          {pageError}
        </div>
      )}

      {mode !== 'list' ? (
        <section className="mt-8 rounded-2xl border border-[#252B23]/10 bg-white p-6 sm:p-7">
          <div className="border-b border-[#252B23]/8 pb-5">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#77736A]">
              {mode === 'edit' ? 'Edit address' : 'New address'}
            </p>
            <h2 className="mt-2 font-display text-2xl font-semibold text-[#252B23]">
              {mode === 'edit' ? 'Update delivery address' : 'Add a delivery address'}
            </h2>
            <p className="mt-1.5 text-sm text-[#77736A]">
              Use the map pin or enter details manually. Fields marked with * are required.
            </p>
          </div>

          <div className="mt-6">
            <AddressForm
              initialAddress={editingAddress}
              defaultName={user?.username || ''}
              defaultPhone={user?.phone_number || ''}
              submitting={submitting}
              error={formError}
              onSubmit={handleSaveAddress}
              onCancel={handleCancelForm}
            />
          </div>
        </section>
      ) : loading ? (
        <div className="mt-12">
          <LoadingSpinner label="Loading saved addresses..." />
        </div>
      ) : addresses.length === 0 ? (
        <div className="mt-10">
          <EmptyState
            icon={MapPin}
            title="No saved addresses yet"
            description="Add a delivery address to make checkout faster and keep your orders on track."
            actionLabel="Add your first address"
            onAction={handleOpenCreate}
          />
        </div>
      ) : (
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {addresses.map((addr) => {
            const isBusy = busyId === addr.id;
            return (
              <article
                key={addr.id}
                className={`flex flex-col rounded-2xl border bg-white p-5 sm:p-6 ${
                  addr.is_default
                    ? 'border-[#123D25]/25 bg-[#F5F0E5]/30'
                    : 'border-[#252B23]/10'
                }`}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-[#252B23]/10 bg-[#F5F0E5]/70 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-[#123D25]">
                      <TypeIcon type={addr.address_type} />
                      {addr.address_type}
                    </span>
                    {addr.is_default && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#123D25] px-3 py-1 text-[11px] font-semibold text-white">
                        <Star className="h-3.5 w-3.5" aria-hidden="true" />
                        Default
                      </span>
                    )}
                  </div>
                  {addr.latitude !== null && addr.longitude !== null && (
                    <span className="shrink-0 font-mono text-[10px] tracking-tight text-[#77736A]/80">
                      {Number(addr.latitude).toFixed(4)}, {Number(addr.longitude).toFixed(4)}
                    </span>
                  )}
                </div>

                <div className="mt-5 space-y-1.5">
                  <p className="text-base font-semibold text-[#252B23]">{addr.full_name}</p>
                  <p className="text-sm text-[#77736A]">{addr.phone_number}</p>

                  <div className="pt-2 text-sm leading-relaxed text-[#252B23]/90">
                    <p>
                      {addr.house_number}, {addr.road_name}
                      {addr.landmark ? `, ${addr.landmark}` : ''}
                    </p>
                    <p>
                      {addr.city}, {addr.state} {addr.pincode}
                    </p>
                    <p className="text-[#77736A]">{addr.country}</p>
                  </div>
                </div>

                <div className="mt-6 flex flex-wrap items-center gap-2 border-t border-[#252B23]/8 pt-4">
                  {!addr.is_default ? (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleSetDefault(addr)}
                      className={primaryActionClass}
                    >
                      Set as default
                    </button>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 px-1 py-2 text-xs font-medium text-[#123D25]">
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                      Default delivery address
                    </span>
                  )}

                  <div className="ml-auto flex items-center gap-1">
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleOpenEdit(addr)}
                      className={secondaryActionClass}
                    >
                      <Pencil className="h-4 w-4" aria-hidden="true" />
                      Edit
                    </button>

                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDelete(addr)}
                      className={destructiveActionClass}
                      aria-label={`Delete address for ${addr.full_name}`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                      <span className="hidden sm:inline">Delete</span>
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
