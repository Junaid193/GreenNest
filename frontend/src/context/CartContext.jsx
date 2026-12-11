import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { cartService } from '../api/cartService';
import { useAuth } from './AuthContext';

const CartContext = createContext(null);

const EMPTY_CART = {
  id: null,
  items: [],
  total_items: 0,
  total_price: '0.00',
};

export function CartProvider({ children }) {
  const { isAuthenticated } = useAuth();
  const [cart, setCart] = useState(EMPTY_CART);
  const [loading, setLoading] = useState(false);

  const fetchCart = useCallback(async () => {
    if (!isAuthenticated) {
      setCart(EMPTY_CART);
      return;
    }

    setLoading(true);
    try {
      const data = await cartService.getCart();
      setCart(data);
    } catch {
      setCart(EMPTY_CART);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    fetchCart();
  }, [fetchCart]);

  const addToCart = useCallback(async (productId, quantity = 1) => {
    const updated = await cartService.addToCart(productId, quantity);
    setCart(updated);
    return updated;
  }, []);

  const updateItemQuantity = useCallback(async (itemId, quantity) => {
    const updated = await cartService.updateItem(itemId, quantity);
    setCart(updated);
    return updated;
  }, []);

  const removeItem = useCallback(async (itemId) => {
    const updated = await cartService.removeItem(itemId);
    setCart(updated);
    return updated;
  }, []);

  const clearCart = useCallback(async () => {
    await cartService.clearCart();
    setCart((prev) => ({ ...prev, items: [], total_items: 0, total_price: '0.00' }));
  }, []);

  const value = useMemo(
    () => ({
      cart,
      items: cart?.items ?? [],
      totalItems: cart?.total_items ?? 0,
      totalPrice: cart?.total_price ?? '0.00',
      loading,
      fetchCart,
      addToCart,
      updateItemQuantity,
      removeItem,
      clearCart,
    }),
    [cart, loading, fetchCart, addToCart, updateItemQuantity, removeItem, clearCart]
  );

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart() {
  const ctx = useContext(CartContext);
  if (!ctx) {
    throw new Error('useCart must be used within a CartProvider');
  }
  return ctx;
}
