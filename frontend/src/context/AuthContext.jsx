import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { authService } from '../api/authService';
import { refreshAccessToken, setCsrfToken } from '../api/client';
import { getUserRoleFlags } from '../utils/userRoles';
import { tokenStorage } from '../utils/tokenStorage';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // On a fresh page load there is no in-memory access token (by design), but a
  // valid HttpOnly refresh cookie may exist. Start in loading state and attempt
  // a silent refresh below.
  const [loading, setLoading] = useState(true);

  const loadProfile = useCallback(async () => {
    const token = tokenStorage.getAccessToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return null;
    }

    try {
      const profile = await authService.getProfile();
      setUser(profile);
      return profile;
    } catch {
      tokenStorage.clearTokens();
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        // Ensure CSRF cookie exists for subsequent refresh/logout POSTs.
        const csrf = await authService.getCsrf().catch(() => null);
        if (csrf?.csrfToken) setCsrfToken(csrf.csrfToken);
        const access = await refreshAccessToken();
        if (cancelled) return;
        if (!access) {
          setUser(null);
          return;
        }
        const profile = await authService.getProfile();
        if (!cancelled) setUser(profile);
      } catch {
        if (!cancelled) {
          tokenStorage.clearTokens();
          setUser(null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const handleAuthExpired = () => {
      tokenStorage.clearTokens();
      setUser(null);
    };
    window.addEventListener('greennest:auth-expired', handleAuthExpired);
    return () => window.removeEventListener('greennest:auth-expired', handleAuthExpired);
  }, []);

  const login = useCallback(async (credentials) => {
    // Make sure CSRF cookie is present before cookie-authenticated flows.
    await authService.getCsrf().catch(() => {});
    const data = await authService.login(credentials);
    // Backend sets refresh cookie; only access token is JS-visible.
    tokenStorage.setAccessToken(data.access);
    const profile = await authService.getProfile();
    setUser(profile);
    return profile;
  }, []);

  const register = useCallback(async (payload) => {
    return authService.register(payload);
  }, []);

  const updateProfile = useCallback(async (payload) => {
    const updated = await authService.updateProfile(payload);
    setUser(updated);
    return updated;
  }, []);

  const logout = useCallback(() => {
    // Clear locally first so UI state is never left authenticated because a
    // revocation request failed. Revocation is best-effort at the client.
    tokenStorage.clearTokens();
    setUser(null);

    authService.logout().catch(() => {});
  }, []);

  const roleFlags = useMemo(() => getUserRoleFlags(user), [user]);

  const value = useMemo(
    () => ({
      user,
      loading,
      isAuthenticated: Boolean(user),
      ...roleFlags,
      login,
      register,
      logout,
      updateProfile,
      refreshProfile: loadProfile,
    }),
    [user, loading, roleFlags, login, register, logout, updateProfile, loadProfile]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
