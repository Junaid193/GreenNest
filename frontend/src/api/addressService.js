import apiClient from './client';

export const addressService = {
  async getAddresses(params = {}) {
    const { data } = await apiClient.get('/addresses/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async getAddressById(id) {
    const { data } = await apiClient.get(`/addresses/${id}/`);
    return data;
  },

  async createAddress(payload) {
    const { data } = await apiClient.post('/addresses/', payload);
    return data;
  },

  async updateAddress(id, payload) {
    const { data } = await apiClient.patch(`/addresses/${id}/`, payload);
    return data;
  },

  async deleteAddress(id) {
    await apiClient.delete(`/addresses/${id}/`);
  },
};
