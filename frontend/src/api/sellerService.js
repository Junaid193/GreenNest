import apiClient from './client';

export const sellerService = {
  async registerSeller(payload) {
    const { data } = await apiClient.post('/sellers/register/', payload);
    return data;
  },

  async getProfile() {
    const { data } = await apiClient.get('/sellers/profile/');
    return data;
  },

  async updateProfile(payload) {
    const { data } = await apiClient.patch('/sellers/profile/', payload);
    return data;
  },

  async uploadLogo(file) {
    const formData = new FormData();
    formData.append('logo', file);
    const { data } = await apiClient.post('/sellers/profile/logo/', formData, {
      headers: { 'Content-Type': undefined },
    });
    return data;
  },

  async getPublicStore(businessSlug) {
    const { data } = await apiClient.get(`/sellers/stores/${businessSlug}/`);
    return data;
  },

  async getDashboard() {
    const { data } = await apiClient.get('/sellers/dashboard/');
    return data;
  },

  async getProducts(params = {}) {
    const { data } = await apiClient.get('/sellers/products/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async createProduct(payload) {
    const { data } = await apiClient.post('/sellers/products/', payload);
    return data;
  },

  async updateProduct(id, payload) {
    const { data } = await apiClient.patch(`/sellers/products/${id}/`, payload);
    return data;
  },

  async deleteProduct(id) {
    await apiClient.delete(`/sellers/products/${id}/`);
  },

  async submitProduct(id) {
    const { data } = await apiClient.patch(`/sellers/products/${id}/submit/`);
    return data;
  },

  async duplicateProduct(id) {
    const { data } = await apiClient.post(`/sellers/products/${id}/duplicate/`);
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

    const { data } = await apiClient.post(`/sellers/products/${productId}/images/`, formData, {
      headers: {
        'Content-Type': undefined,
      },
    });
    return data;
  },

  async reorderProductImages(productId, imageIds) {
    const { data } = await apiClient.patch(`/sellers/products/${productId}/images/reorder/`, {
      image_ids: imageIds,
    });
    return data;
  },

  async updateProductImage(productId, imageId, payload) {
    const { data } = await apiClient.patch(
      `/sellers/products/${productId}/images/${imageId}/`,
      payload
    );
    return data;
  },

  async setPrimaryImage(productId, imageId) {
    const { data } = await apiClient.patch(
      `/sellers/products/${productId}/images/${imageId}/primary/`
    );
    return data;
  },

  async deleteProductImage(productId, imageId) {
    const { data } = await apiClient.delete(`/sellers/products/${productId}/images/${imageId}/`);
    return data;
  },

  async getOrders(params = {}) {
    const { data } = await apiClient.get('/sellers/orders/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
    };
  },

  async updateOrderStatus(suborderId, payload) {
    const { data } = await apiClient.patch(`/sellers/orders/${suborderId}/status/`, payload);
    return data;
  },

  async getAnalytics() {
    const { data } = await apiClient.get('/sellers/analytics/');
    return data;
  },

  async getReviews() {
    const { data } = await apiClient.get('/sellers/reviews/');
    return data;
  },

  async getNotices() {
    const { data } = await apiClient.get('/sellers/notices/');
    const items = Array.isArray(data?.results)
      ? data.results
      : Array.isArray(data)
        ? data
        : [];
    return {
      items,
      count: data?.count ?? items.length,
    };
  },

  async markNoticeRead(noticeId) {
    const { data } = await apiClient.patch(`/sellers/notices/${noticeId}/read/`);
    return data;
  },
};
