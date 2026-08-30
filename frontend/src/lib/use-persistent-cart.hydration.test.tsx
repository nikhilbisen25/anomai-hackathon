import { StrictMode } from "react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";

import { act } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { CART_KEY, CartLine, readStoredCart, usePersistentCart } from "./use-persistent-cart";


const SEEDED: CartLine[] = [
  { id: "air-max-97", size: "10", qty: 1 },
  { id: "pegasus-41", size: "9.5", qty: 2 },
];

/** Stands in for the item-count badge in the storefront nav. */
function Bag() {
  const [cart] = usePersistentCart();
  return <span>{cart.reduce((n, l) => n + l.qty, 0)} items</span>;
}

/** `next build` prerenders /storefront, so the first HTML is produced without a window. */
function renderOnServer() {
  vi.stubGlobal("window", undefined);
  try {
    return renderToString(<Bag />);
  } finally {
    vi.unstubAllGlobals();
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
  window.localStorage.clear();
});

it("reads no storage when there is no window", () => {
  vi.stubGlobal("window", undefined);

  expect(() => readStoredCart()).not.toThrow();
  expect(readStoredCart()).toEqual([]);
});

// The prerendered HTML always says "0 items" -- there is no window at build
// time to say otherwise. So the first *client* render has to say "0 items"
// too, whatever localStorage holds, or React throws the server HTML away.
it("hydrates the prerendered markup without a mismatch, then restores the cart", async () => {
  window.localStorage.setItem(CART_KEY, JSON.stringify(SEEDED));
  const container = document.createElement("div");
  container.innerHTML = renderOnServer();
  document.body.appendChild(container);
  expect(container.textContent).toBe("0 items");

  const recoverable: unknown[] = [];
  let root: ReturnType<typeof hydrateRoot> | undefined;
  await act(async () => {
    root = hydrateRoot(container, <StrictMode><Bag /></StrictMode>, {
      onRecoverableError: (e) => { recoverable.push(e); },
    });
  });

  expect(recoverable).toEqual([]);
  expect(container.textContent).toBe("3 items");
  expect(JSON.parse(window.localStorage.getItem(CART_KEY)!)).toEqual(SEEDED);

  await act(async () => { root!.unmount(); });
});
