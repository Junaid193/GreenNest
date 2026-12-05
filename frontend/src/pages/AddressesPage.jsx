import { useCallback, useEffect, useState } from 'react';
import { Briefcase, CheckCircle2, Edit3, Home, MapPin, Plus, Star, Trash2 } from 'lucide-react';
import { addressService } from '../api/addressService';
import { useAuth } from '../context/AuthContext';
import { parseApiError } from '../utils/formatters';
import AddressForm from '../components/addresses/AddressForm';
import LoadingSpinner from '../components/common/LoadingSpinner';
import EmptyState from '../components/common/EmptyState';

function TypeIcon({ type }) {
  if (type === 'WORK') return <Briefcase className="h-3.5 w-3.5" />;
  if (type === 'HOME') return <Home className="h-3.5 w-3.5" />;
  return <MapPin className="h-3.5 w-3.5" />;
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
        setStatusMessage('Delivery address updated.');
      } else {
        await addressService.createAddress(payload);
        setStatusMessage('Delivery address saved.');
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
      setStatusMessage(`"${address.house_number}, ${address.city}" set as default delivery address.`);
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
      setStatusMessage('Address deleted.');
    } catch (err) {
      setPageError(parseApiError(err, 'Could not delete address.'));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-forest/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-terracotta">
            Delivery Locations
          </p>
          <h1 className="mt-1 font-display text-3xl font-semibold text-ink">Saved Addresses</h1>
          <p className="mt-1 text-sm text-muted">
            Pin exact delivery spots on the map or enter your address details for smooth plant delivery.
          </p>
        </div>

        {mode === 'list' && (
          <button
            type="button"
            onClick={handleOpenCreate}
            className="inline-flex items-center gap-2 rounded-full bg-forest px-5 py-2.5 text-sm font-semibold text-cream shadow-xs transition hover:bg-forest-dark"
          >
            <Plus className="h-4 w-4" />
            Add New Address
          </button>
        )}
      </div>

      {statusMessage && (
        <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
          <span>{statusMessage}</span>
        </div>
      )}

      {pageError && (
        <div className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {pageError}
        </div>
      )}

      {mode !== 'list' ? (
        <div className="mt-8 rounded-3xl border border-forest/10 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-6 border-b border-forest/10 pb-4">
            <h2 className="font-display text-2xl font-semibold text-ink">
              {mode === 'edit' ? 'Edit Delivery Address' : 'Add New Delivery Address'}
            </h2>
            <p className="mt-1 text-sm text-muted">
              Select a pin on OpenStreetMap or use GPS to auto-fill street, city, state, and PIN code.
            </p>
          </div>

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
      ) : loading ? (
        <div className="mt-12">
          <LoadingSpinner label="Loading your saved addresses..." />
        </div>
      ) : addresses.length === 0 ? (
        <div className="mt-12">
          <EmptyState
            icon={MapPin}
            title="No delivery addresses saved yet"
            description="Add your home or work address using our interactive map picker so checkout is effortless."
          />
          <div className="mt-6 text-center">
            <button
              type="button"
              onClick={handleOpenCreate}
              className="inline-flex items-center gap-2 rounded-full bg-forest px-6 py-3 text-sm font-semibold text-cream transition hover:bg-forest-dark"
            >
              <Plus className="h-4 w-4" />
              Add Your First Address
            </button>
          </div>
        </div>
      ) : (
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {addresses.map((addr) => {
            const isBusy = busyId === addr.id;
            return (
              <article
                key={addr.id}
                className={`flex flex-col rounded-2xl border bg-white p-5 shadow-xs transition ${
                  addr.is_default ? 'border-forest ring-1 ring-forest/20' : 'border-forest/10'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-cream-dark px-3 py-1 text-xs font-semibold text-forest">
                      <TypeIcon type={addr.address_type} />
                      {addr.address_type}
                    </span>
                    {addr.is_default && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-forest px-3 py-1 text-xs font-semibold text-cream">
                        <Star className="h-3 w-3 fill-current" />
                        Default
                      </span>
                    )}
                  </div>

                  {addr.latitude !== null && addr.longitude !== null && (
                    <span className="font-mono text-[11px] text-muted">
                      {Number(addr.latitude).toFixed(4)}, {Number(addr.longitude).toFixed(4)}
                    </span>
                  )}
                </div>

                <div className="mt-4 flex-1 text-sm">
                  <p className="font-semibold text-ink">{addr.full_name}</p>
                  <p className="text-xs text-muted">{addr.phone_number}</p>

                  <p className="mt-2.5 leading-relaxed text-ink/90">
                    {addr.house_number}, {addr.road_name}
                    {addr.landmark ? `, ${addr.landmark}` : ''}
                  </p>
                  <p className="text-ink/90">
                    {addr.city}, {addr.state} - {addr.pincode}
                  </p>
                  <p className="text-xs text-muted">{addr.country}</p>
                </div>

                <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-forest/10 pt-4">
                  {!addr.is_default && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleSetDefault(addr)}
                      className="rounded-full border border-forest/20 bg-cream/60 px-3.5 py-1.5 text-xs font-semibold text-forest transition hover:border-forest hover:bg-forest hover:text-cream disabled:opacity-50"
                    >
                      Set Default
                    </button>
                  )}

                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleOpenEdit(addr)}
                    className="inline-flex items-center gap-1.5 rounded-full border border-forest/15 px-3.5 py-1.5 text-xs font-medium text-ink transition hover:border-forest/40 hover:bg-cream"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Edit
                  </button>

                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDelete(addr)}
                    className="ml-auto inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium text-muted transition hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
