import apiClient from './client';

export const cartService = {
  async getCart() {
    const { data } = await apiClient.get('/cart/');
    return data;
  },

  async addToCart(productId, quantity = 1) {
    const { data } = await apiClient.post('/cart/add/', {
      product_id: productId,
      quantity,
    });
    return data;
  },

  async updateItem(itemId, quantity) {
    const { data } = await apiClient.patch(`/cart/items/${itemId}/`, {
      quantity,
    });
    return data;
  },

  async removeItem(itemId) {
    const { data } = await apiClient.delete(`/cart/items/${itemId}/remove/`);
    return data;
  },

  async clearCart() {
    const { data } = await apiClient.delete('/cart/clear/');
    return data;
  },
};
