import apiClient from './client';

export const authService = {
  async getCsrf() {
    const { data } = await apiClient.get('/auth/csrf/');
    return data;
  },

  async register(payload) {
    const { data } = await apiClient.post('/auth/register/', payload);
    return data;
  },

  async verifyEmail({ email, otp }) {
    const { data } = await apiClient.post('/auth/verify-email/', { email, otp });
    return data;
  },

  async resendOtp({ email }) {
    const { data } = await apiClient.post('/auth/resend-otp/', { email });
    return data;
  },

  async login(credentials) {
    const { data } = await apiClient.post('/auth/login/', credentials);
    return data;
  },

  async getProfile() {
    const { data } = await apiClient.get('/auth/profile/');
    return data;
  },

  async updateProfile(payload) {
    const { data } = await apiClient.patch('/auth/profile/', payload);
    return data;
  },

  async logout() {
    // Refresh token is in an HttpOnly cookie; CSRF header is attached by interceptor.
    const { data } = await apiClient.post(
      '/auth/logout/',
      {},
      { skipAuthRefresh: true }
    );
    return data;
  },
};
