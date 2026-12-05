import apiClient from './client';

export const wishlistService = {
  async getWishlist() {
    const { data } = await apiClient.get('/wishlist/');
    return Array.isArray(data) ? data : data.results ?? [];
  },

  async addToWishlist(productId) {
    const { data } = await apiClient.post('/wishlist/', {
      product_id: productId,
    });
    return data.item ?? data;
  },

  async removeFromWishlist(productId) {
    const { data } = await apiClient.delete(`/wishlist/${productId}/remove/`);
    return data;
  },
};
