import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  shopGetWishlist, shopSetWishlist, shopGetCart, shopAddCart, shopSetCart,
  shopConfirmOrder, shopListOrders, shopGetOrder,
} from "./api.js";

import { planCartRows } from "./shoppingPlan.mjs";

const ShopContext = createContext(null);
export const emptyCart = {items:[], total_quantity:0, total_egp:0, revision:null, can_checkout:false};

export function ShopProvider({ user, children }) {
  const signedIn = Boolean(user?.sub);
  const [wishlist, setWishlist] = useState([]);
  const [cart, setCart] = useState(emptyCart);
  const [loading, setLoading] = useState(signedIn);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const action = useRef(false);
  const live = useRef(true);
  const readCount = useRef(0);
  const checkoutKey = useRef(null);

  const requireSignIn = useCallback((returnHash = window.location.hash || "#/") => {
    window.location.hash = "#/login?next=" + encodeURIComponent(returnHash);
  }, []);
  const reload = useCallback(async () => {
    if (!signedIn || action.current) return;
    const readId = ++readCount.current;
    setLoading(true);
    setError(null);
    try {
      const [nextWishlist, nextCart] = await Promise.all([shopGetWishlist(), shopGetCart()]);
      if (!live.current || readCount.current !== readId) return;
      setWishlist(nextWishlist.items);
      setCart(nextCart);
    } catch (problem) {
      if (live.current && readCount.current === readId) setError(problem);
    } finally {
      if (live.current && readCount.current === readId) setLoading(false);
    }
  }, [signedIn]);
  useEffect(() => {
    live.current = true;
    reload();
    return () => { live.current = false; readCount.current++; };
  }, [reload]);

  const savedIds = useMemo(() => new Set(wishlist.map(p => Number(p.id))), [wishlist]);
  async function mutate(run) {
    if (!signedIn) {
      requireSignIn();
      return null;
    }
    if (action.current || loading) return null;
    action.current = true;
    setBusy(true);
    setError(null);
    try { return await run(); }
    finally {
      action.current = false;
      if (live.current) setBusy(false);
    }
  }
  async function toggleWishlist(product) {
    return mutate(async () => {
      const result = await shopSetWishlist(product.id, !savedIds.has(Number(product.id)));
      if (live.current) setWishlist(result.items);
      return result.items;
    });
  }
  async function addRows(items) {
    return mutate(async () => {
      const result = await shopAddCart(items);
      if (live.current) setCart(result);
      return result;
    });
  }
  const addToCart = (product, quantity = 1) => addRows([{product_id:Number(product.id), quantity}]);
  const addPlan = products => addRows(planCartRows(products));
  async function setQuantity(productId, quantity) {
    return mutate(async () => {
      const result = await shopSetCart(productId, quantity);
      if (live.current) setCart(result);
      return result;
    });
  }
  async function checkout() {
    return mutate(async () => {
      if (!cart.revision || !cart.items.length) return null;
      const storage = "souqsmart:checkout:" + user.sub;
      let previous = checkoutKey.current;
      try { previous ||= JSON.parse(sessionStorage.getItem(storage)); } catch { /* no storage */ }
      const key = previous?.revision === cart.revision && previous?.key
        ? previous.key : globalThis.crypto.randomUUID();
      checkoutKey.current = {revision:cart.revision, key};
      try { sessionStorage.setItem(storage, JSON.stringify(checkoutKey.current)); } catch { /* keep in memory */ }
      try {
        const result = await shopConfirmOrder(key, cart.revision);
        if (live.current) setCart(result.cart);
        checkoutKey.current = null;
        try { sessionStorage.removeItem(storage); } catch { /* no storage */ }
        return result.order;
      } catch (problem) {
        if (live.current && problem.status === 409) {
          try { const latest = await shopGetCart(); if (live.current) setCart(latest); } catch { /* keep existing cart */ }
        }
        throw problem;
      }
    });
  }
  const listOrders = useCallback(async () => (await shopListOrders()).items, []);
  const getOrder = useCallback(id => shopGetOrder(id), []);

  return <ShopContext.Provider value={{
    signedIn, wishlist, savedIds, cart, loading, error, busy, reload, requireSignIn,
    toggleWishlist, addToCart, addPlan, setQuantity, checkout, listOrders, getOrder,
  }}>{children}</ShopContext.Provider>;
}
export function useShop() {
  const shop = useContext(ShopContext);
  if (!shop) throw new Error("ShopProvider is missing");
  return shop;
}
