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
      next: data.next ?? null,
      previous: data.previous ?? null,
    };
  },

  async updateSellerStatus(sellerId, payload) {
    const { data } = await apiClient.patch(`/admin/sellers/${sellerId}/status/`, payload);
    return data;
  },

  async getSellerDetail(sellerId) {
    const { data } = await apiClient.get(`/admin/sellers/${sellerId}/`);
    return data;
  },

  async getSellerNotices(sellerId) {
    const { data } = await apiClient.get(`/admin/sellers/${sellerId}/notices/`);
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async createSellerNotice(sellerId, payload) {
    const { data } = await apiClient.post(`/admin/sellers/${sellerId}/notices/`, payload);
    return data;
  },

  async getProducts(params = {}) {
    const { data } = await apiClient.get('/admin/products/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
      next: data.next ?? null,
      previous: data.previous ?? null,
    };
  },

  async getProduct(productId) {
    const { data } = await apiClient.get(`/admin/products/${productId}/`);
    return data;
  },

  async createProduct(payload) {
    const { data } = await apiClient.post('/admin/products/', payload);
    return data;
  },

  async updateProduct(productId, payload) {
    const { data } = await apiClient.patch(`/admin/products/${productId}/`, payload);
    return data;
  },

  async deleteProduct(productId) {
    await apiClient.delete(`/admin/products/${productId}/`);
  },

  async updateProductStatus(productId, payload) {
    const { data } = await apiClient.patch(`/admin/products/${productId}/status/`, payload);
    return data;
  },

  async uploadProductImages(productId, files, primaryIndex = null, altText = '') {
    const formData = new FormData();
    Array.from(files).forEach((file) => {
      formData.append('images', file);
    });
    if (primaryIndex !== null && primaryIndex !== undefined) {
      formData.append('primary_index', String(primaryIndex));
    }
    if (altText) {
      formData.append('alt_text', altText);
    }
    const { data } = await apiClient.post(`/admin/products/${productId}/images/`, formData, {
      headers: { 'Content-Type': undefined },
    });
    return data;
  },

  async reorderProductImages(productId, imageIds) {
    const { data } = await apiClient.patch(`/admin/products/${productId}/images/reorder/`, {
      image_ids: imageIds,
    });
    return data;
  },

  async updateProductImage(productId, imageId, payload) {
    const { data } = await apiClient.patch(
      `/admin/products/${productId}/images/${imageId}/`,
      payload
    );
    return data;
  },

  async setPrimaryImage(productId, imageId) {
    const { data } = await apiClient.patch(
      `/admin/products/${productId}/images/${imageId}/primary/`
    );
    return data;
  },

  async deleteProductImage(productId, imageId) {
    const { data } = await apiClient.delete(`/admin/products/${productId}/images/${imageId}/`);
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
