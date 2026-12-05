import apiClient from './client';

export const reviewsService = {
  async getProductReviews(productId) {
    const { data } = await apiClient.get(`/reviews/products/${productId}/`);
    return data;
  },

  async submitProductReview(productId, payload) {
    const { data } = await apiClient.post(`/reviews/products/${productId}/`, payload);
    return data;
  },

  async getSellerReviews(businessSlug) {
    const { data } = await apiClient.get(`/reviews/stores/${businessSlug}/`);
    return data;
  },

  async submitSellerReview(businessSlug, payload) {
    const { data } = await apiClient.post(`/reviews/stores/${businessSlug}/`, payload);
    return data;
  },
};
