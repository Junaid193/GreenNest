import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { wishlistService } from '../api/wishlistService';
import { useAuth } from './AuthContext';

const WishlistContext = createContext(null);

export function WishlistProvider({ children }) {
  const { isAuthenticated } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);

  const fetchWishlist = useCallback(async () => {
    if (!isAuthenticated) {
      setItems([]);
      return;
    }

    setLoading(true);
    try {
      const data = await wishlistService.getWishlist();
      setItems(data);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    fetchWishlist();
  }, [fetchWishlist]);

  const wishlistedProductIds = useMemo(
    () => new Set(items.map((item) => item.product?.id).filter(Boolean)),
    [items]
  );

  const isWishlisted = useCallback(
    (productId) => wishlistedProductIds.has(productId),
    [wishlistedProductIds]
  );

  const addToWishlist = useCallback(async (productId) => {
    const newItem = await wishlistService.addToWishlist(productId);
    setItems((prev) => {
      if (prev.some((item) => item.product?.id === productId)) {
        return prev;
      }
      return [newItem, ...prev];
    });
    return newItem;
  }, []);

  const removeFromWishlist = useCallback(async (productId) => {
    await wishlistService.removeFromWishlist(productId);
    setItems((prev) => prev.filter((item) => item.product?.id !== productId));
  }, []);

  const toggleWishlist = useCallback(
    async (productId) => {
      if (wishlistedProductIds.has(productId)) {
        await removeFromWishlist(productId);
        return false;
      }
      await addToWishlist(productId);
      return true;
    },
    [wishlistedProductIds, addToWishlist, removeFromWishlist]
  );

  const value = useMemo(
    () => ({
      items,
      count: items.length,
      loading,
      isWishlisted,
      fetchWishlist,
      addToWishlist,
      removeFromWishlist,
      toggleWishlist,
    }),
    [items, loading, isWishlisted, fetchWishlist, addToWishlist, removeFromWishlist, toggleWishlist]
  );

  return <WishlistContext.Provider value={value}>{children}</WishlistContext.Provider>;
}

export function useWishlist() {
  const ctx = useContext(WishlistContext);
  if (!ctx) {
    throw new Error('useWishlist must be used within a WishlistProvider');
  }
  return ctx;
}
