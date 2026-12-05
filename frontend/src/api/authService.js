import apiClient from './client';

export const authService = {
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
};
