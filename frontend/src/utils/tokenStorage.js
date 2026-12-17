// Access token is kept in memory only (never localStorage/sessionStorage).
// The refresh token is stored in an HttpOnly cookie managed by the backend and
// is never readable by JavaScript.

const LEGACY_ACCESS_TOKEN_KEY = 'greennest_access_token';
const LEGACY_REFRESH_TOKEN_KEY = 'greennest_refresh_token';

let accessToken = null;

function clearLegacyStorage() {
  try {
    localStorage.removeItem(LEGACY_ACCESS_TOKEN_KEY);
    localStorage.removeItem(LEGACY_REFRESH_TOKEN_KEY);
    sessionStorage.removeItem(LEGACY_ACCESS_TOKEN_KEY);
    sessionStorage.removeItem(LEGACY_REFRESH_TOKEN_KEY);
  } catch {
    // Storage may be unavailable (privacy mode / restricted context).
  }
}

// Best-effort cleanup of legacy persisted tokens on module load.
clearLegacyStorage();

export const tokenStorage = {
  getAccessToken: () => accessToken,
  // Refresh token is HttpOnly cookie-managed; JS must never read it.
  getRefreshToken: () => null,
  setAccessToken: (access) => {
    accessToken = access || null;
  },
  // Compatibility shim: accepts {access} only. Refresh is cookie-managed.
  setTokens: ({ access } = {}) => {
    if (typeof access === 'string' && access) {
      accessToken = access;
    }
    // Never persist refresh tokens in JS-readable storage.
    clearLegacyStorage();
  },
  clearTokens: () => {
    accessToken = null;
    clearLegacyStorage();
  },
};
