import apiClient from './client';

export const catalogService = {
  async getCategories(params = {}) {
    const { data } = await apiClient.get('/categories/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
      next: data.next ?? null,
      previous: data.previous ?? null,
    };
  },

  async getCategoryBySlug(slug) {
    const { data } = await apiClient.get(`/categories/${slug}/`);
    return data;
  },

  async getProducts(params = {}) {
    const { data } = await apiClient.get('/products/', { params });
    return {
      items: data.results ?? data,
      count: data.count ?? (Array.isArray(data) ? data.length : 0),
      next: data.next ?? null,
      previous: data.previous ?? null,
    };
  },

  async getProductBySlug(slug) {
    const { data } = await apiClient.get(`/products/${slug}/`);
    return data;
  },
};
