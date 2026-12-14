import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Crosshair, Loader2, MapPin, Navigation } from 'lucide-react';
import { reverseGeocode } from '../../api/geocodingService';

// Default center (Bengaluru, India) when no coordinates are selected yet
const DEFAULT_CENTER = { lat: 12.9716, lng: 77.5946 };

function createGreenNestPinIcon() {
  return L.divIcon({
    className: 'greennest-map-pin',
    html: `
      <div style="
        width: 34px;
        height: 34px;
        border-radius: 9999px 9999px 9999px 0;
        background: #234B35;
        border: 3px solid #F8F7F1;
        transform: rotate(-45deg);
        box-shadow: 0 4px 12px rgba(26,46,34,0.35);
        display: flex;
        align-items: center;
        justify-content: center;
      ">
        <div style="
          width: 10px;
          height: 10px;
          border-radius: 9999px;
          background: #C98260;
          transform: rotate(45deg);
        "></div>
      </div>
    `,
    iconSize: [34, 34],
    iconAnchor: [17, 34],
    popupAnchor: [0, -34],
  });
}

export default function SmartAddressMap({
  latitude,
  longitude,
  onLocationSelect,
  onReverseGeocode,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const geocodeAbortRef = useRef(null);

  const onLocationSelectRef = useRef(onLocationSelect);
  const onReverseGeocodeRef = useRef(onReverseGeocode);
  onLocationSelectRef.current = onLocationSelect;
  onReverseGeocodeRef.current = onReverseGeocode;

  const [locating, setLocating] = useState(false);
  const [geocoding, setGeocoding] = useState(false);
  const [gpsError, setGpsError] = useState('');
  const [geocodeStatus, setGeocodeStatus] = useState('');

  const hasCoordinates =
    latitude !== null &&
    latitude !== undefined &&
    latitude !== '' &&
    longitude !== null &&
    longitude !== undefined &&
    longitude !== '';

  const triggerReverseGeocode = async (lat, lng) => {
    if (geocodeAbortRef.current) {
      geocodeAbortRef.current.abort();
    }
    const controller = new AbortController();
    geocodeAbortRef.current = controller;

    setGeocoding(true);
    setGeocodeStatus('');
    try {
      const address = await reverseGeocode(lat, lng, controller.signal);
      onReverseGeocodeRef.current?.(address);
      setGeocodeStatus('Address details filled from map pin â€” please verify flat/building info.');
    } catch (err) {
      if (err.name !== 'AbortError') {
        setGeocodeStatus('Pin saved, but street lookup was unavailable. You can fill the fields manually.');
      }
    } finally {
      setGeocoding(false);
    }
  };

  const handlePinMoved = (lat, lng, shouldFly = false) => {
    const roundedLat = Number(lat.toFixed(6));
    const roundedLng = Number(lng.toFixed(6));

    onLocationSelectRef.current?.(roundedLat, roundedLng);

    if (markerRef.current) {
      markerRef.current.setLatLng([roundedLat, roundedLng]);
    }
    if (shouldFly && mapRef.current) {
      mapRef.current.flyTo([roundedLat, roundedLng], 16, { duration: 0.7 });
    }

    triggerReverseGeocode(roundedLat, roundedLng);
  };

  // Initialize Leaflet map once on mount and tear down cleanly for StrictMode
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const initialLat = hasCoordinates ? Number(latitude) : DEFAULT_CENTER.lat;
    const initialLng = hasCoordinates ? Number(longitude) : DEFAULT_CENTER.lng;
    const initialZoom = hasCoordinates ? 16 : 12;

    const map = L.map(containerRef.current, {
      center: [initialLat, initialLng],
      zoom: initialZoom,
      scrollWheelZoom: true,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map);

    const marker = L.marker([initialLat, initialLng], {
      draggable: true,
      icon: createGreenNestPinIcon(),
    }).addTo(map);

    marker.on('dragend', () => {
      const pos = marker.getLatLng();
      handlePinMoved(pos.lat, pos.lng, false);
    });

    map.on('click', (event) => {
      handlePinMoved(event.latlng.lat, event.latlng.lng, false);
    });

    mapRef.current = map;
    markerRef.current = marker;

    // Ensure tiles size properly inside responsive cards
    const resizeTimer = setTimeout(() => {
      map.invalidateSize();
    }, 150);

    return () => {
      clearTimeout(resizeTimer);
      if (geocodeAbortRef.current) {
        geocodeAbortRef.current.abort();
      }
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Sync map marker when parent coordinates change (e.g. switching address to edit)
  useEffect(() => {
    if (!mapRef.current || !markerRef.current) return;
    if (!hasCoordinates) return;

    const latNum = Number(latitude);
    const lngNum = Number(longitude);
    const current = markerRef.current.getLatLng();
    if (
      Math.abs(current.lat - latNum) > 0.00001 ||
      Math.abs(current.lng - lngNum) > 0.00001
    ) {
      markerRef.current.setLatLng([latNum, lngNum]);
      mapRef.current.setView([latNum, lngNum], 16);
    }
  }, [hasCoordinates, latitude, longitude]);

  const handleUseMyLocation = () => {
    setGpsError('');

    if (!('geolocation' in navigator)) {
      setGpsError(
        'Geolocation is not supported by your browser. Please click or drag the pin on the map.'
      );
      return;
    }

    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocating(false);
        handlePinMoved(position.coords.latitude, position.coords.longitude, true);
      },
      (error) => {
        setLocating(false);
        if (error.code === error.PERMISSION_DENIED) {
          setGpsError(
            'Location permission was denied. You can click anywhere on the map or drag the pin to set your location manually.'
          );
        } else if (error.code === error.POSITION_UNAVAILABLE) {
          setGpsError(
            'Unable to determine your current GPS position. Please place the pin manually on the map.'
          );
        } else if (error.code === error.TIMEOUT) {
          setGpsError(
            'Location request timed out. Please try again or pick your location manually on the map.'
          );
        } else {
          setGpsError('Could not retrieve GPS location. Please place the pin manually on the map.');
        }
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      }
    );
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-ink">Pin Delivery Location</p>
          <p className="text-xs text-muted">
            Click on the map, drag the pin, or use your current GPS location.
          </p>
        </div>

        <button
          type="button"
          onClick={handleUseMyLocation}
          disabled={locating}
          className="inline-flex items-center gap-2 rounded-full border border-forest/25 bg-white px-4 py-2 text-xs font-semibold text-forest shadow-xs transition hover:border-forest hover:bg-forest hover:text-cream disabled:opacity-60"
        >
          {locating ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Detecting GPS...
            </>
          ) : (
            <>
              <Navigation className="h-4 w-4" aria-hidden="true" />
              Use My Location
            </>
          )}
        </button>
      </div>

      {gpsError && (
        <div
          role="alert"
          className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900"
        >
          {gpsError}
        </div>
      )}

      <div className="relative overflow-hidden rounded-2xl border border-forest/15 bg-cream-dark shadow-xs">
        <div ref={containerRef} className="z-0 h-72 w-full sm:h-80" />

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-forest/10 bg-white/95 px-4 py-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-ink">
            <MapPin className="h-4 w-4 text-[#C89B55]" aria-hidden="true" />
            {hasCoordinates ? (
              <span className="font-mono text-[11px]">
                {Number(latitude).toFixed(6)}, {Number(longitude).toFixed(6)}
              </span>
            ) : (
              <span className="text-muted">No pin confirmed yet â€” click map or drag marker</span>
            )}
          </div>

          <div className="flex items-center gap-1.5 text-muted">
            {geocoding ? (
              <span className="inline-flex items-center gap-1 text-forest">
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              </span>
            ) : (
              <span className="inline-flex items-center gap-1">
                <Crosshair className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            )}
          </div>
        </div>
      </div>

      {geocodeStatus && (
        <p className="text-xs text-forest">{geocodeStatus}</p>
      )}
    </div>
  );
}

