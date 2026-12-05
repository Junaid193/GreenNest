import apiClient from './client';

export const adminService = {
  async getOverview() {
    const { data } = await apiClient.get('/admin/overview/');
    return data;
  },

  async getSellers(params = {}) {
    const { data } = await apiClient.get('/admin/sellers/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async updateSellerStatus(sellerId, payload) {
    const { data } = await apiClient.patch(`/admin/sellers/${sellerId}/status/`, payload);
    return data;
  },

  async getProducts(params = {}) {
    const { data } = await apiClient.get('/admin/products/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async updateProductStatus(productId, payload) {
    const { data } = await apiClient.patch(`/admin/products/${productId}/status/`, payload);
    return data;
  },

  async getCategories(params = {}) {
    const { data } = await apiClient.get('/admin/categories/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async createCategory(payload) {
    const { data } = await apiClient.post('/admin/categories/', payload);
    return data;
  },

  async updateCategory(id, payload) {
    const { data } = await apiClient.patch(`/admin/categories/${id}/`, payload);
    return data;
  },

  async deleteCategory(id) {
    await apiClient.delete(`/admin/categories/${id}/`);
  },

  async getUsers(params = {}) {
    const { data } = await apiClient.get('/admin/users/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async updateUserStatus(userId, isActive) {
    const { data } = await apiClient.patch(`/admin/users/${userId}/status/`, {
      is_active: isActive,
    });
    return data;
  },

  async getOrders(params = {}) {
    const { data } = await apiClient.get('/admin/orders/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async updateOrderStatus(orderId, payload) {
    const { data } = await apiClient.patch(`/admin/orders/${orderId}/status/`, payload);
    return data;
  },

  async getAnalytics() {
    const { data } = await apiClient.get('/admin/analytics/');
    return data;
  },
};
