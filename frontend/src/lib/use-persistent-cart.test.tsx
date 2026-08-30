import { StrictMode } from "react";

import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CART_KEY, CartLine, usePersistentCart } from "./use-persistent-cart";


const SEEDED: CartLine[] = [
  { id: "air-max-97", size: "10", qty: 1 },
  { id: "pegasus-41", size: "9.5", qty: 2 },
];

/**
 * Records every write to CART_KEY so a test can assert on the *sequence* of
 * writes, not just the value left behind. The cart-wipe bug was invisible in
 * the final value under a single mount: the empty write was immediately
 * overwritten by the restore. Only the remount made it stick.
 */
function trackCartWrites() {
  const writes: string[] = [];
  const real = Storage.prototype.setItem;
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (
    this: Storage,
    k: string,
    v: string,
  ) {
    if (k === CART_KEY) writes.push(v);
    real.call(this, k, v);
  });
  return writes;
}

const renderCart = (strict: boolean) =>
  renderHook(() => usePersistentCart(), strict ? { wrapper: StrictMode } : undefined);

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("usePersistentCart", () => {
  it("restores a cart left by a previous session", () => {
    window.localStorage.setItem(CART_KEY, JSON.stringify(SEEDED));

    const { result } = renderCart(false);

    expect(result.current[0]).toEqual(SEEDED);
  });

  // The regression: StrictMode's dev remount re-runs the restore effect after
  // the persist effect has already written the initial empty cart, so the
  // second read finds "[]" and the shopper's bag is gone.
  it("restores a cart left by a previous session under StrictMode", () => {
    window.localStorage.setItem(CART_KEY, JSON.stringify(SEEDED));

    const { result } = renderCart(true);

    expect(result.current[0]).toEqual(SEEDED);
    expect(JSON.parse(window.localStorage.getItem(CART_KEY)!)).toEqual(SEEDED);
  });

  it("never writes an empty cart over a stored one while mounting", () => {
    window.localStorage.setItem(CART_KEY, JSON.stringify(SEEDED));
    const writes = trackCartWrites();

    renderCart(true);

    expect(writes).not.toContain("[]");
  });

  it("persists updates to the cart", () => {
    const { result } = renderCart(true);

    act(() => { result.current[1](SEEDED); });

    expect(JSON.parse(window.localStorage.getItem(CART_KEY)!)).toEqual(SEEDED);
  });

  it("starts empty when storage holds malformed JSON", () => {
    window.localStorage.setItem(CART_KEY, "{not json");

    const { result } = renderCart(true);

    expect(result.current[0]).toEqual([]);
  });

  it("starts empty when nothing is stored", () => {
    const { result } = renderCart(true);

    expect(result.current[0]).toEqual([]);
  });
});
