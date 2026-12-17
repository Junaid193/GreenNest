import axios from 'axios';
import { tokenStorage } from '../utils/tokenStorage.js';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

let csrfToken = null;

export function setCsrfToken(token) {
  csrfToken = token || null;
}

function getCookie(name) {
  if (typeof document === 'undefined') return null;
  const prefix = `${name}=`;
  const cookies = document.cookie ? document.cookie.split('; ') : [];
  for (const cookie of cookies) {
    if (cookie.startsWith(prefix)) {
      return decodeURIComponent(cookie.slice(prefix.length));
    }
  }
  return null;
}

function getCsrfToken() {
  // Prefer explicit token (works cross-origin where backend cookie is not readable by JS).
  // Fall back to cookie (same-origin dev).
  return csrfToken || getCookie('csrftoken');
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach JWT access token when available. Attach CSRF token for unsafe methods
// (refresh/logout are cookie-authenticated and CSRF-protected).
apiClient.interceptors.request.use(
  (config) => {
    const token = tokenStorage.getAccessToken();
    if (token) {
      config.headers = config.headers || {};
      config.headers.Authorization = `Bearer ${token}`;
    }

    const method = (config.method || 'get').toLowerCase();
    const unsafe = !['get', 'head', 'options', 'trace'].includes(method);
    if (unsafe) {
      const csrf = getCsrfToken();
      if (csrf) {
        config.headers = config.headers || {};
        config.headers['X-CSRFToken'] = csrf;
      }
    }
    return config;
  },
  (error) => Promise.reject(error)
);

let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

function isAuthEndpoint(url = '') {
  return (
    url.includes('/auth/login/') ||
    url.includes('/auth/refresh/') ||
    url.includes('/auth/register/') ||
    url.includes('/auth/logout/')
  );
}

async function refreshAccessToken() {
  // Send cookie automatically (withCredentials). No refresh token in body.
  const { data } = await apiClient.post(
    '/auth/refresh/',
    {},
    { skipAuthRefresh: true, _isRefreshRequest: true }
  );
  const access = data?.access;
  if (!access) {
    throw new Error('Refresh response did not include an access token.');
  }
  tokenStorage.setAccessToken(access);
  return access;
}

// Automatically refresh expired access tokens once on 401 responses.
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config || {};
    const status = error.response?.status;
    const url = originalRequest.url || '';

    if (
      status === 401 &&
      !originalRequest._retry &&
      !originalRequest.skipAuthRefresh &&
      !originalRequest._isRefreshRequest &&
      !isAuthEndpoint(url)
    ) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then((newToken) => {
          originalRequest.headers = originalRequest.headers || {};
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
          return apiClient(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const newToken = await refreshAccessToken();
        processQueue(null, newToken);
        originalRequest.headers = originalRequest.headers || {};
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        tokenStorage.clearTokens();
        window.dispatchEvent(new Event('greennest:auth-expired'));
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export { refreshAccessToken };
export default apiClient;
