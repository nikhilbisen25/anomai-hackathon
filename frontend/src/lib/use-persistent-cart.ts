"use client";

import { useCallback, useSyncExternalStore, type Dispatch, type SetStateAction } from "react";

export type CartLine = { id: string; size: string; qty: number };

export const CART_KEY = "anomai_demo_cart";

const EMPTY: CartLine[] = [];

/**
 * The cart lives in localStorage, not in component state, so there is never a
 * commit where React holds an empty cart that could be written back over the
 * saved one. That window is what used to lose the bag: a restore effect and a
 * persist effect both ran against the same empty first render, the persist
 * effect wrote `[]`, and StrictMode's dev remount then re-read what it wrote.
 *
 * `useSyncExternalStore` is the supported way to read a store like this: it
 * takes a separate server snapshot, so the prerendered HTML and the first
 * client render agree (no hydration mismatch) and the real cart arrives on the
 * commit right after hydration.
 */

const listeners = new Set<() => void>();

/**
 * Snapshots must be referentially stable or React re-renders forever, so the
 * parse is cached against the exact string it came from.
 */
let cachedRaw: string | null = null;
let cachedValue: CartLine[] = EMPTY;
/** Set when storage refuses writes (private mode); the cart then lives in memory. */
let memoryOnly = false;

function readRaw(): string | null {
  try {
    return window.localStorage.getItem(CART_KEY);
  } catch {
    return null;
  }
}

function parse(raw: string | null): CartLine[] {
  if (!raw) return EMPTY;
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : EMPTY;
  } catch {
    return EMPTY;
  }
}

/**
 * Safe to call during a prerender: `next build` emits /storefront as static
 * HTML, where there is no window and so no saved cart.
 */
export function readStoredCart(): CartLine[] {
  if (typeof window === "undefined") return EMPTY;
  if (memoryOnly) return cachedValue;
  const raw = readRaw();
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    cachedValue = parse(raw);
  }
  return cachedValue;
}

/** The cart the prerender sees. Constant, because a build has no shopper. */
function getServerSnapshot(): CartLine[] {
  return EMPTY;
}

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  // A second tab of the same demo store shares the bag.
  window.addEventListener("storage", onChange);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

export function writeStoredCart(next: CartLine[]) {
  const json = JSON.stringify(next);
  cachedRaw = json;
  cachedValue = next;
  try {
    window.localStorage.setItem(CART_KEY, json);
  } catch {
    memoryOnly = true;
  }
  for (const onChange of listeners) onChange();
}

/**
 * The storefront cart, persisted across reloads. Same shape as `useState`, so
 * both `setCart(next)` and `setCart(prev => next)` work.
 */
export function usePersistentCart(): [CartLine[], Dispatch<SetStateAction<CartLine[]>>] {
  const cart = useSyncExternalStore(subscribe, readStoredCart, getServerSnapshot);

  const setCart = useCallback<Dispatch<SetStateAction<CartLine[]>>>((update) => {
    writeStoredCart(typeof update === "function" ? update(readStoredCart()) : update);
  }, []);

  return [cart, setCart];
}
