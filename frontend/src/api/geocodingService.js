const NOMINATIM_REVERSE_URL = 'https://nominatim.openstreetmap.org/reverse';

/**
 * Normalize Nominatim reverse-geocoding response into GreenNest Address fields.
 */
export function normalizeNominatimAddress(data) {
  const addr = data?.address || {};

  const roadParts = [
    addr.road,
    addr.pedestrian,
    addr.footway,
    addr.street,
    addr.residential,
    addr.neighbourhood,
  ].filter(Boolean);

  const areaFallback = addr.suburb || addr.city_district || addr.quarter || '';
  const roadName = roadParts[0] || areaFallback || '';

  const landmarkCandidate =
    addr.amenity ||
    addr.building ||
    addr.shop ||
    addr.attraction ||
    (areaFallback && areaFallback !== roadName ? areaFallback : '');

  const city =
    addr.city ||
    addr.town ||
    addr.village ||
    addr.municipality ||
    addr.state_district ||
    addr.county ||
    '';

  return {
    road_name: roadName,
    landmark: landmarkCandidate || '',
    city,
    state: addr.state || '',
    pincode: addr.postcode || '',
    country: addr.country || 'India',
    display_name: data?.display_name || '',
  };
}

export async function reverseGeocode(lat, lng, signal) {
  const params = new URLSearchParams({
    format: 'jsonv2',
    lat: String(lat),
    lon: String(lng),
    addressdetails: '1',
  });

  const response = await fetch(`${NOMINATIM_REVERSE_URL}?${params.toString()}`, {
    signal,
    headers: {
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Reverse geocoding failed (${response.status})`);
  }

  const data = await response.json();
  return normalizeNominatimAddress(data);
}
