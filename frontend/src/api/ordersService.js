import apiClient from './client';

export const ordersService = {
  async getCheckoutPreview() {
    const { data } = await apiClient.get('/orders/checkout/preview/');
    return data;
  },

  async getPaymentConfig() {
    const { data } = await apiClient.get('/payments/config/');
    return data;
  },

  async createRazorpayOrder(payload) {
    const { data } = await apiClient.post('/payments/create-order/', payload);
    return data;
  },

  async placeOrder(payload) {
    const { data } = await apiClient.post('/orders/checkout/', payload);
    return data;
  },

  async verifyRazorpayPayment(payload) {
    const { data } = await apiClient.post('/payments/verify/', payload);
    return data;
  },

  async markPaymentFailed(payload) {
    const { data } = await apiClient.post('/payments/failure/', payload);
    return data;
  },

  async getOrders(params = {}) {
    const { data } = await apiClient.get('/orders/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async getOrderByNumber(orderNumber) {
    const { data } = await apiClient.get(`/orders/${orderNumber}/`);
    return data;
  },

  async cancelOrder(orderNumber, reason = '') {
    const { data } = await apiClient.post(`/orders/${orderNumber}/cancel/`, { reason });
    return data;
  },
};
