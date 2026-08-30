"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import useSWR from "swr";
import Link from "next/link";

import { CATALOG, Product, artDataUri, findProduct, money } from "@/lib/storefront-catalog";

/**
 * Demo storefront: the customer-facing side of an anomaly.
 *
 * The dashboard shows an incident as numbers. This shows the same incident as
 * the thing a shopper actually hits -- a checkout that returns 500, a queue in
 * front of a bot flood, a pixel that fires four times per purchase.
 *
 * It reads the SAME simulator state the Forensic Lab writes to
 * (/api/mock/state), so injecting an anomaly there changes this within one
 * poll. Nothing here is scripted independently, which is the point: the two
 * screens cannot disagree.
 *
 * It is a real shopping flow, not a mockup -- browse, size, cart (persisted),
 * checkout -- so the failure lands where a failure actually hurts.
 */

type SimState = {
  active_anomaly?: string;
  active_remediation?: string;
  active_brand?: string;
  auto_remediate_enabled?: boolean;
  kpis?: Record<string, number>;
};

type CartLine = { id: string; size: string; qty: number };
type View = { name: "home" | "shop" | "product" | "cart" | "checkout" | "health"; id?: string };

const CART_KEY = "anomai_demo_cart";

/**
 * Attaches the token explicitly rather than relying on the global interceptor,
 * which installs in a useEffect and therefore lands after SWR's first request.
 */
const fetcher = async (url: string) => {
  const headers: Record<string, string> = {};
  try {
    const t = window.localStorage.getItem("anomai_token");
    if (t) headers.Authorization = `Bearer ${t}`;
  } catch {
    /* private mode */
  }
  const res = await fetch(url, { headers });
  if (!res.ok) throw new Error(`${url} → ${res.status}`);
  return res.json();
};

// --- Incident profiles ------------------------------------------------------

type Profile = {
  key: string;
  label: string;
  impact: string;
  httpStatus: number;
  errorRate: number;
  latencyMs: number;
  botShare: number;
  reqPerMin: number;
  convPerMin: number;
  checkout: "ok" | "error" | "declined" | "slow" | "duplicated";
  tone: "ok" | "critical" | "warning";
};

const HEALTHY: Profile = {
  key: "NONE", label: "All systems nominal",
  impact: "Shoppers are checking out normally.",
  httpStatus: 200, errorRate: 0.002, latencyMs: 148, botShare: 0.04,
  reqPerMin: 1840, convPerMin: 57, checkout: "ok", tone: "ok",
};

const PROFILES: Record<string, Profile> = {
  "500_OUTAGE": {
    key: "500_OUTAGE", label: "Checkout gateway returning HTTP 500",
    impact: "Everyone who reaches payment sees an error. Ad spend continues regardless.",
    httpStatus: 500, errorRate: 0.94, latencyMs: 31, botShare: 0.05,
    reqPerMin: 1780, convPerMin: 0, checkout: "error", tone: "critical",
  },
  BOT_FLOOD: {
    key: "BOT_FLOOD", label: "Automated traffic flood from a single ASN",
    impact: "Real shoppers are queued behind bot traffic. Clicks bill, nothing converts.",
    httpStatus: 200, errorRate: 0.03, latencyMs: 890, botShare: 0.91,
    reqPerMin: 21400, convPerMin: 2, checkout: "slow", tone: "critical",
  },
  PIXEL_LOOP: {
    key: "PIXEL_LOOP", label: "Conversion pixel firing repeatedly",
    impact: "Shoppers are fine. Analytics are lying — one purchase reported four times.",
    httpStatus: 200, errorRate: 0.004, latencyMs: 162, botShare: 0.05,
    reqPerMin: 1910, convPerMin: 228, checkout: "duplicated", tone: "warning",
  },
  PAYMENT_DECLINE: {
    key: "PAYMENT_DECLINE", label: "Payment processor declining valid cards",
    impact: "Carts reach payment and are refused. Shoppers abandon and do not return.",
    httpStatus: 402, errorRate: 0.71, latencyMs: 410, botShare: 0.05,
    reqPerMin: 1760, convPerMin: 4, checkout: "declined", tone: "critical",
  },
  LATENCY_SPIKE: {
    key: "LATENCY_SPIKE", label: "Severe latency on the product API",
    impact: "Pages take nine seconds. Most shoppers leave before the page paints.",
    httpStatus: 200, errorRate: 0.06, latencyMs: 9120, botShare: 0.06,
    reqPerMin: 640, convPerMin: 6, checkout: "slow", tone: "warning",
  },
};

function profileFor(state?: SimState): Profile {
  const key = (state?.active_anomaly || "NONE").toUpperCase();
  const remediated = (state?.active_remediation || "NONE") !== "NONE";
  const base = PROFILES[key] ?? (key === "NONE" ? HEALTHY : {
    ...HEALTHY, key, label: key.replace(/_/g, " ").toLowerCase(),
    impact: "An injected scenario is active on the live stream.", tone: "warning" as const,
  });
  if (base.key === "NONE" || !remediated) return base;
  return {
    ...base,
    label: `${base.label} — mitigated`,
    impact: "Automated remediation applied. Traffic shielded and spend frozen while the fix lands.",
    errorRate: base.errorRate * 0.08,
    botShare: Math.min(base.botShare, 0.09),
    reqPerMin: Math.round(base.reqPerMin * (base.key === "BOT_FLOOD" ? 0.09 : 0.98)),
    checkout: base.key === "PIXEL_LOOP" ? "ok" : base.checkout === "error" ? "slow" : base.checkout,
    tone: "warning",
  };
}

const PATHS = ["/", "/shop", "/product/air-max-97", "/cart", "/checkout", "/api/checkout/session"];
const ASNS = ["AS14902", "AS14902", "AS49505", "AS14902"];

// --- Page -------------------------------------------------------------------

export default function Storefront() {
  const { data: state, error } = useSWR<SimState>("/api/mock/state", fetcher, {
    refreshInterval: 3000,
    shouldRetryOnError: true,
    // This page is meant to sit on a second screen beside the dashboard, so it
    // must keep polling while it is not the focused tab. SWR pauses by default.
    refreshWhenHidden: true,
  });

  const profile = useMemo(() => profileFor(state), [state]);
  const [view, setView] = useState<View>({ name: "home" });
  const [cart, setCart] = useState<CartLine[]>([]);
  const [toast, setToast] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | Product["category"]>("all");

  // Cart persists across reloads, like a real store.
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(CART_KEY);
      if (raw) setCart(JSON.parse(raw));
    } catch { /* ignore */ }
  }, []);
  useEffect(() => {
    try { window.localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* ignore */ }
  }, [cart]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 2600);
    return () => clearTimeout(t);
  }, [toast]);

  const addToCart = useCallback((id: string, size: string) => {
    setCart((prev) => {
      const found = prev.find((l) => l.id === id && l.size === size);
      if (found) return prev.map((l) => (l === found ? { ...l, qty: l.qty + 1 } : l));
      return [...prev, { id, size, qty: 1 }];
    });
    setToast("Added to bag");
  }, []);

  const lines = cart
    .map((l) => ({ line: l, product: findProduct(l.id) }))
    .filter((x): x is { line: CartLine; product: Product } => Boolean(x.product));
  const subtotal = lines.reduce((s, { line, product }) => s + product.price * line.qty, 0);
  const itemCount = cart.reduce((s, l) => s + l.qty, 0);

  const go = (v: View) => { setView(v); window.scrollTo({ top: 0 }); };

  return (
    <div className="flex min-h-screen flex-col bg-white text-[#111]">
      <IncidentBanner profile={profile} error={!!error} />

      <Nav
        brand={state?.active_brand || "Nike"}
        itemCount={itemCount}
        view={view}
        go={go}
        tone={profile.tone}
      />

      <main className="mx-auto w-full max-w-[1180px] flex-1 px-5 pb-24 pt-6">
        {view.name === "home" && <Home go={go} setFilter={setFilter} />}
        {view.name === "shop" && <Shop go={go} filter={filter} setFilter={setFilter} />}
        {view.name === "product" && (
          <ProductDetail id={view.id!} go={go} addToCart={addToCart} profile={profile} />
        )}
        {view.name === "cart" && (
          <Cart lines={lines} subtotal={subtotal} setCart={setCart} go={go} />
        )}
        {view.name === "checkout" && (
          <Checkout lines={lines} subtotal={subtotal} profile={profile} go={go} clear={() => setCart([])} />
        )}
        {view.name === "health" && <StoreHealth profile={profile} state={state} />}
      </main>

      <Footer />

      {toast && (
        <div className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-full bg-black px-5 py-2.5 text-sm font-semibold text-white shadow-xl">
          {toast}
        </div>
      )}
    </div>
  );
}

// --- Chrome -----------------------------------------------------------------

function IncidentBanner({ profile, error }: { profile: Profile; error: boolean }) {
  const cls =
    profile.tone === "critical" ? "bg-[#D42E12] text-white"
    : profile.tone === "warning" ? "bg-[#FFB800] text-black"
    : "bg-[#0F7B3E] text-white";
  return (
    <div className={`px-4 py-2 text-center text-[12px] font-bold tracking-wide ${error ? "bg-[#333] text-white" : cls}`}>
      {error
        ? "Not signed in — sign in to the AnomAI dashboard in this browser, then reload"
        : profile.key === "NONE"
        ? "● STORE HEALTHY — mirroring live simulator state"
        : `● INCIDENT LIVE — ${profile.label}`}
    </div>
  );
}

function Nav({ brand, itemCount, view, go, tone }: {
  brand: string; itemCount: number; view: View; go: (v: View) => void; tone: Profile["tone"];
}) {
  const link = (label: string, v: View) => (
    <button
      key={label}
      onClick={() => go(v)}
      className={`text-[15px] font-medium transition hover:opacity-60 ${
        view.name === v.name ? "underline underline-offset-8 decoration-2" : ""
      }`}
    >
      {label}
    </button>
  );
  return (
    <>
      {/* Full-bleed band, but the text tracks the same 1180px column as the nav,
          main and footer -- it used to be right-aligned to the viewport, which
          threw it ~300px past everything else on a wide monitor. */}
      <div className="border-b border-[#E5E5E5] bg-[#F5F5F5] py-1.5 text-[11px] text-[#707072]">
        <div className="mx-auto max-w-[1180px] px-5 text-right">
          Demo environment · synthetic data · not a real store
        </div>
      </div>
      <header className="sticky top-0 z-40 border-b border-[#E5E5E5] bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1180px] items-center gap-6 px-5 py-3.5">
          <button onClick={() => go({ name: "home" })} className="flex items-baseline gap-2">
            <span className="text-2xl font-black italic tracking-tighter">{brand.toUpperCase()}</span>
            <span className="rounded bg-[#111] px-1.5 py-0.5 text-[9px] font-bold tracking-widest text-white">
              DEMO
            </span>
          </button>

          <nav className="ml-4 hidden items-center gap-6 md:flex">
            {link("New & Featured", { name: "home" })}
            {link("Shop All", { name: "shop" })}
            {link("Bag", { name: "cart" })}
          </nav>

          <div className="ml-auto flex items-center gap-3">
            <button
              onClick={() => go({ name: "health" })}
              className={`flex items-center gap-1.5 rounded-full px-3 py-1.5 text-[12px] font-bold transition ${
                tone === "critical" ? "bg-[#FDE8E4] text-[#B32410]"
                : tone === "warning" ? "bg-[#FFF4D6] text-[#8A6100]"
                : "bg-[#E7F5EC] text-[#0F7B3E]"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${
                tone === "critical" ? "bg-[#D42E12]" : tone === "warning" ? "bg-[#FFB800]" : "bg-[#0F7B3E]"
              }`} />
              Store Health
            </button>
            <button
              onClick={() => go({ name: "cart" })}
              className="relative rounded-full p-2 transition hover:bg-[#F5F5F5]"
              aria-label="Bag"
            >
              <span className="text-lg">🛍️</span>
              {itemCount > 0 && (
                <span className="absolute -right-0.5 -top-0.5 grid h-5 w-5 place-items-center rounded-full bg-[#111] text-[10px] font-bold text-white">
                  {itemCount}
                </span>
              )}
            </button>
          </div>
        </div>
      </header>
    </>
  );
}

function Footer() {
  return (
    <footer className="border-t border-[#E5E5E5] bg-[#111] px-5 py-10 text-[#B0B0B3]">
      <div className="mx-auto flex max-w-[1180px] flex-wrap items-start justify-between gap-8">
        <div className="max-w-sm">
          <div className="text-sm font-bold text-white">Demo storefront</div>
          <p className="mt-2 text-[12px] leading-relaxed">
            Built to demonstrate the AnomAI anomaly engine. Every product, price and order here is
            synthetic. Nothing is for sale and no payment is processed.
          </p>
        </div>
        <Link href="/admin/simulator" className="text-[12px] font-semibold text-white underline underline-offset-4">
          ← Back to Forensic Lab
        </Link>
      </div>
    </footer>
  );
}

// --- Views ------------------------------------------------------------------

function Home({ go, setFilter }: { go: (v: View) => void; setFilter: (c: any) => void }) {
  const hero = CATALOG[0];
  return (
    <>
      <section className="relative overflow-hidden rounded-lg bg-[#111]">
        <div className="grid items-center gap-6 md:grid-cols-2">
          <div className="p-8 md:p-12">
            <p className="text-[12px] font-bold uppercase tracking-[0.2em] text-[#B7E43B]">Just In</p>
            <h1 className="mt-3 text-4xl font-black uppercase italic leading-[0.95] tracking-tighter text-white md:text-6xl">
              Move<br />Differently
            </h1>
            <p className="mt-4 max-w-sm text-sm leading-relaxed text-[#B0B0B3]">
              The {hero.name} returns with its layered upper and full-length Air. Built for the street,
              tested on it.
            </p>
            <button
              onClick={() => go({ name: "product", id: hero.id })}
              className="mt-6 rounded-full bg-white px-7 py-3 text-sm font-bold text-black transition hover:bg-[#E5E5E5]"
            >
              Shop the {hero.name}
            </button>
          </div>
          <img src={artDataUri(hero, 560, 420)} alt={hero.name} className="h-full w-full object-cover" />
        </div>
      </section>

      <div className="mt-10 flex items-baseline justify-between">
        <h2 className="text-xl font-bold">Featured</h2>
        <button onClick={() => { setFilter("all"); go({ name: "shop" }); }} className="text-sm font-semibold underline underline-offset-4">
          Shop All
        </button>
      </div>
      <Grid products={CATALOG.slice(0, 4)} go={go} />

      <div className="mt-10 grid gap-4 sm:grid-cols-3">
        {(["shoes", "apparel", "accessories"] as const).map((c) => (
          <button
            key={c}
            onClick={() => { setFilter(c); go({ name: "shop" }); }}
            className="group relative overflow-hidden rounded-lg bg-[#F5F5F5] p-8 text-left transition hover:bg-[#EDEDED]"
          >
            <div className="text-lg font-bold capitalize">{c}</div>
            <div className="mt-1 text-sm text-[#707072]">
              {CATALOG.filter((p) => p.category === c).length} products
            </div>
            <span className="mt-4 inline-block text-sm font-semibold underline underline-offset-4">Shop</span>
          </button>
        ))}
      </div>
    </>
  );
}

function Shop({ go, filter, setFilter }: { go: (v: View) => void; filter: string; setFilter: (c: any) => void }) {
  const items = filter === "all" ? CATALOG : CATALOG.filter((p) => p.category === filter);
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Shop All <span className="text-[#707072]">({items.length})</span></h1>
        <div className="flex gap-2">
          {(["all", "shoes", "apparel", "accessories"] as const).map((c) => (
            <button
              key={c}
              onClick={() => setFilter(c)}
              className={`rounded-full border px-3.5 py-1.5 text-[13px] font-semibold capitalize transition ${
                filter === c ? "border-[#111] bg-[#111] text-white" : "border-[#E5E5E5] hover:border-[#111]"
              }`}
            >
              {c}
            </button>
          ))}
        </div>
      </div>
      <Grid products={items} go={go} />
    </>
  );
}

function Grid({ products, go }: { products: Product[]; go: (v: View) => void }) {
  return (
    <div className="mt-5 grid gap-x-4 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
      {products.map((p) => (
        <button key={p.id} onClick={() => go({ name: "product", id: p.id })} className="group text-left">
          <div className="relative overflow-hidden rounded-lg bg-[#F5F5F5]">
            <img src={artDataUri(p)} alt={p.name} className="w-full transition duration-300 group-hover:scale-[1.04]" />
            {p.badge && (
              <span className="absolute left-3 top-3 rounded bg-white px-2 py-1 text-[10px] font-bold uppercase tracking-wide text-[#D42E12]">
                {p.badge}
              </span>
            )}
          </div>
          <div className="mt-3">
            <div className="font-semibold">{p.name}</div>
            <div className="text-sm text-[#707072]">{p.subtitle}</div>
            <div className="mt-1.5 font-semibold">{money(p.price)}</div>
          </div>
        </button>
      ))}
    </div>
  );
}

function Stars({ rating }: { rating: number }) {
  return (
    <span className="text-[13px] text-[#707072]">
      {"★".repeat(Math.round(rating))}
      <span className="text-[#D5D5D7]">{"★".repeat(5 - Math.round(rating))}</span>
    </span>
  );
}

function ProductDetail({ id, go, addToCart, profile }: {
  id: string; go: (v: View) => void; addToCart: (id: string, size: string) => void; profile: Profile;
}) {
  const p = findProduct(id);
  const [size, setSize] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!p) return <p>Product not found.</p>;

  const slow = profile.latencyMs > 1500;

  const onAdd = async () => {
    if (!size) { setErr("Please select a size."); return; }
    setErr(null);
    setLoading(true);
    // Latency incidents are felt here too, not only at checkout.
    await new Promise((r) => setTimeout(r, Math.min(profile.latencyMs, 2600)));
    setLoading(false);
    addToCart(p.id, size);
  };

  return (
    <>
      <button onClick={() => go({ name: "shop" })} className="mb-4 text-sm text-[#707072] hover:underline">
        ← Back to Shop All
      </button>
      <div className="grid gap-8 md:grid-cols-[1.15fr_1fr]">
        <div className="space-y-3">
          <img src={artDataUri(p, 720, 540)} alt={p.name} className="w-full rounded-lg bg-[#F5F5F5]" />
          <div className="grid grid-cols-4 gap-3">
            {[0, 1, 2, 3].map((i) => (
              <img key={i} src={artDataUri(p, 180, 140)} alt="" className="w-full rounded bg-[#F5F5F5] opacity-90" />
            ))}
          </div>
        </div>

        <div>
          <h1 className="text-2xl font-bold">{p.name}</h1>
          <p className="text-[#707072]">{p.subtitle}</p>
          <div className="mt-2 flex items-center gap-2">
            <Stars rating={p.rating} />
            <span className="text-[13px] text-[#707072]">{p.rating} · {p.reviews.toLocaleString()} reviews</span>
          </div>
          <div className="mt-4 text-xl font-semibold">{money(p.price)}</div>

          <div className="mt-6">
            <div className="mb-2 text-sm font-semibold">Select Size</div>
            <div className="grid grid-cols-4 gap-2">
              {p.sizes.map((s) => (
                <button
                  key={s}
                  onClick={() => { setSize(s); setErr(null); }}
                  className={`rounded border py-2.5 text-sm font-medium transition ${
                    size === s ? "border-[#111] bg-[#111] text-white" : "border-[#D5D5D7] hover:border-[#111]"
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
            {err && <p className="mt-2 text-sm font-medium text-[#D42E12]">{err}</p>}
          </div>

          <button
            onClick={onAdd}
            disabled={loading}
            className="mt-6 w-full rounded-full bg-[#111] py-3.5 text-sm font-bold text-white transition hover:bg-[#333] disabled:opacity-60"
          >
            {loading ? (slow ? `Adding… (${(profile.latencyMs / 1000).toFixed(1)}s)` : "Adding…") : "Add to Bag"}
          </button>
          <button
            onClick={() => go({ name: "cart" })}
            className="mt-2 w-full rounded-full border border-[#D5D5D7] py-3.5 text-sm font-bold transition hover:border-[#111]"
          >
            View Bag
          </button>

          {slow && (
            <p className="mt-3 rounded bg-[#FFF4D6] px-3 py-2 text-[12px] text-[#8A6100]">
              Product API is responding in {(profile.latencyMs / 1000).toFixed(1)}s. Pages will feel slow.
            </p>
          )}

          <p className="mt-6 text-sm leading-relaxed text-[#4A4A4E]">{p.description}</p>
          <p className="mt-3 font-mono text-[11px] text-[#9A9A9E]">
            Attributed campaign: {p.campaign} · SKU {p.id}
          </p>
        </div>
      </div>
    </>
  );
}

function Cart({ lines, subtotal, setCart, go }: {
  lines: { line: CartLine; product: Product }[];
  subtotal: number;
  setCart: (fn: (prev: CartLine[]) => CartLine[]) => void;
  go: (v: View) => void;
}) {
  if (lines.length === 0) {
    return (
      <div className="py-16 text-center">
        <h1 className="text-2xl font-bold">Your bag is empty</h1>
        <p className="mt-2 text-[#707072]">Add something to see the checkout flow.</p>
        <button onClick={() => go({ name: "shop" })} className="mt-6 rounded-full bg-[#111] px-7 py-3 text-sm font-bold text-white">
          Shop All
        </button>
      </div>
    );
  }
  const setQty = (l: CartLine, qty: number) =>
    setCart((prev) => qty <= 0
      ? prev.filter((x) => !(x.id === l.id && x.size === l.size))
      : prev.map((x) => (x.id === l.id && x.size === l.size ? { ...x, qty } : x)));

  return (
    <div className="grid gap-10 lg:grid-cols-[1.4fr_1fr]">
      <div>
        <h1 className="text-2xl font-bold">Bag</h1>
        <div className="mt-5 divide-y divide-[#E5E5E5]">
          {lines.map(({ line, product }) => (
            <div key={`${line.id}-${line.size}`} className="flex gap-4 py-5">
              <img src={artDataUri(product, 160, 120)} alt={product.name} className="h-24 w-32 rounded bg-[#F5F5F5] object-cover" />
              <div className="flex-1">
                <div className="flex justify-between gap-4">
                  <div>
                    <div className="font-semibold">{product.name}</div>
                    <div className="text-sm text-[#707072]">{product.subtitle}</div>
                    <div className="text-sm text-[#707072]">Size {line.size}</div>
                  </div>
                  <div className="font-semibold">{money(product.price * line.qty)}</div>
                </div>
                <div className="mt-3 flex items-center gap-3">
                  <div className="flex items-center rounded-full border border-[#D5D5D7]">
                    <button onClick={() => setQty(line, line.qty - 1)} className="px-3 py-1 text-lg leading-none">−</button>
                    <span className="w-8 text-center text-sm tabular-nums">{line.qty}</span>
                    <button onClick={() => setQty(line, line.qty + 1)} className="px-3 py-1 text-lg leading-none">+</button>
                  </div>
                  <button onClick={() => setQty(line, 0)} className="text-sm text-[#707072] underline underline-offset-4">
                    Remove
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <aside className="h-fit rounded-lg border border-[#E5E5E5] p-6">
        <h2 className="text-lg font-bold">Summary</h2>
        <dl className="mt-4 space-y-2 text-sm">
          <div className="flex justify-between"><dt>Subtotal</dt><dd className="tabular-nums">{money(subtotal)}</dd></div>
          <div className="flex justify-between"><dt>Delivery</dt><dd>Free</dd></div>
          <div className="flex justify-between border-t border-[#E5E5E5] pt-2 text-base font-bold">
            <dt>Total</dt><dd className="tabular-nums">{money(subtotal)}</dd>
          </div>
        </dl>
        <button
          onClick={() => go({ name: "checkout" })}
          className="mt-5 w-full rounded-full bg-[#111] py-3.5 text-sm font-bold text-white transition hover:bg-[#333]"
        >
          Checkout
        </button>
      </aside>
    </div>
  );
}

function Checkout({ lines, subtotal, profile, go, clear }: {
  lines: { line: CartLine; product: Product }[];
  subtotal: number; profile: Profile; go: (v: View) => void; clear: () => void;
}) {
  const [status, setStatus] = useState<"idle" | "processing" | "done" | "failed">("idle");
  const [failure, setFailure] = useState<{ code: number; title: string; detail: string; trace: string } | null>(null);
  const [pixelEvents, setPixelEvents] = useState(0);

  const placeOrder = async () => {
    setStatus("processing");
    setFailure(null);
    // The incident is felt as real latency, then a real outcome.
    await new Promise((r) => setTimeout(r, Math.min(Math.max(profile.latencyMs, 600), 3200)));

    if (profile.checkout === "error") {
      setFailure({
        code: 500, title: "Checkout unavailable",
        detail: "We couldn't process your order. Please try again later.",
        trace: "POST /api/checkout/session → 500\n  upstream: payment-gateway\n  error: connection reset by peer",
      });
      setStatus("failed"); return;
    }
    if (profile.checkout === "declined") {
      setFailure({
        code: 402, title: "Payment declined",
        detail: "Your card was declined. Try a different payment method.",
        trace: "POST /api/checkout/session → 402\n  processor_response: DO_NOT_HONOUR\n  decline_rate_5m: 71%",
      });
      setStatus("failed"); return;
    }
    if (profile.checkout === "duplicated") setPixelEvents(4);
    setStatus("done");
    clear();
  };

  if (lines.length === 0 && status !== "done") {
    return (
      <div className="py-16 text-center">
        <h1 className="text-2xl font-bold">Nothing to check out</h1>
        <button onClick={() => go({ name: "shop" })} className="mt-5 rounded-full bg-[#111] px-7 py-3 text-sm font-bold text-white">
          Shop All
        </button>
      </div>
    );
  }

  if (status === "done") {
    return (
      <div className="mx-auto max-w-lg py-14 text-center">
        <div className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-[#E7F5EC] text-2xl">✓</div>
        <h1 className="mt-4 text-2xl font-bold">Order confirmed</h1>
        <p className="mt-2 text-[#707072]">
          Order ORD-88421 · payment authorised in {profile.latencyMs}ms. A confirmation email is on its way.
        </p>
        {pixelEvents > 0 && (
          <div className="mt-6 rounded-lg border border-[#FFB800] bg-[#FFF4D6] p-4 text-left">
            <div className="text-sm font-bold text-[#8A6100]">Analytics recorded {pixelEvents} purchases</div>
            <p className="mt-1 text-[12px] text-[#8A6100]">
              The shopper bought once. The conversion pixel fired {pixelEvents} times, so reported revenue is
              inflated {pixelEvents}× for this order.
            </p>
            <pre className="mt-2 overflow-x-auto rounded bg-white/70 p-2 font-mono text-[10px] text-[#8A6100]">
{`gtag('event','purchase',{id:'ORD-88421'}) ✓
gtag('event','purchase',{id:'ORD-88421'}) ✗ duplicate
gtag('event','purchase',{id:'ORD-88421'}) ✗ duplicate
gtag('event','purchase',{id:'ORD-88421'}) ✗ duplicate`}
            </pre>
          </div>
        )}
        <button onClick={() => go({ name: "home" })} className="mt-7 rounded-full bg-[#111] px-7 py-3 text-sm font-bold text-white">
          Continue shopping
        </button>
      </div>
    );
  }

  return (
    <div className="grid gap-10 lg:grid-cols-[1.3fr_1fr]">
      <div>
        <h1 className="text-2xl font-bold">Checkout</h1>

        <section className="mt-6">
          <h2 className="text-sm font-bold uppercase tracking-wide text-[#707072]">Delivery</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <Field label="First name" value="Sam" />
            <Field label="Last name" value="Rivera" />
            <Field label="Address" value="14 Queensway" wide />
            <Field label="City" value="Reading" />
            <Field label="Postcode" value="RG1 3HD" />
          </div>
        </section>

        <section className="mt-8">
          <h2 className="text-sm font-bold uppercase tracking-wide text-[#707072]">Payment</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <Field label="Card number" value="•••• •••• •••• 4242" wide />
            <Field label="Expiry" value="04 / 28" />
            <Field label="CVC" value="•••" />
          </div>
          <p className="mt-2 text-[11px] text-[#9A9A9E]">
            Demo only — no card details are collected, sent or stored. These fields are not editable.
          </p>
        </section>

        {failure && (
          <div className="mt-7 rounded-lg border border-[#F3B9AE] bg-[#FDE8E4] p-5">
            <div className="flex items-center gap-2">
              <span className="rounded bg-[#D42E12] px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                HTTP {failure.code}
              </span>
              <span className="font-bold text-[#B32410]">{failure.title}</span>
            </div>
            <p className="mt-2 text-sm text-[#8A3020]">{failure.detail}</p>
            <pre className="mt-3 overflow-x-auto rounded bg-white/70 p-3 font-mono text-[11px] text-[#B32410]">{failure.trace}</pre>
            <button
              onClick={placeOrder}
              className="mt-3 rounded-full border border-[#B32410] px-5 py-2 text-[13px] font-bold text-[#B32410]"
            >
              Try again
            </button>
          </div>
        )}
      </div>

      <aside className="h-fit rounded-lg border border-[#E5E5E5] p-6">
        <h2 className="text-lg font-bold">In your bag</h2>
        <div className="mt-3 space-y-3">
          {lines.map(({ line, product }) => (
            <div key={`${line.id}-${line.size}`} className="flex items-center gap-3">
              <img src={artDataUri(product, 80, 60)} alt="" className="h-12 w-16 rounded bg-[#F5F5F5]" />
              <div className="flex-1 text-sm">
                <div className="font-medium">{product.name}</div>
                <div className="text-[#707072]">Size {line.size} · Qty {line.qty}</div>
              </div>
              <div className="text-sm tabular-nums">{money(product.price * line.qty)}</div>
            </div>
          ))}
        </div>
        <dl className="mt-4 space-y-2 border-t border-[#E5E5E5] pt-4 text-sm">
          <div className="flex justify-between"><dt>Subtotal</dt><dd className="tabular-nums">{money(subtotal)}</dd></div>
          <div className="flex justify-between font-bold"><dt>Total</dt><dd className="tabular-nums">{money(subtotal)}</dd></div>
        </dl>
        <button
          onClick={placeOrder}
          disabled={status === "processing"}
          className="mt-5 w-full rounded-full bg-[#111] py-3.5 text-sm font-bold text-white transition hover:bg-[#333] disabled:opacity-60"
        >
          {status === "processing"
            ? profile.latencyMs > 1500 ? `Processing… ${(profile.latencyMs / 1000).toFixed(1)}s` : "Processing…"
            : "Place Order"}
        </button>
        {status === "processing" && (
          <div className="mt-3 h-1 w-full overflow-hidden rounded-full bg-[#EDEDED]">
            <div className="h-full w-2/3 animate-pulse rounded-full bg-[#111]" />
          </div>
        )}
      </aside>
    </div>
  );
}

function Field({ label, value, wide }: { label: string; value: string; wide?: boolean }) {
  return (
    <label className={`block ${wide ? "sm:col-span-2" : ""}`}>
      <span className="text-[12px] text-[#707072]">{label}</span>
      <input
        readOnly
        value={value}
        className="mt-1 w-full rounded border border-[#D5D5D7] bg-[#FAFAFA] px-3 py-2.5 text-sm text-[#4A4A4E]"
      />
    </label>
  );
}

// --- Store Health -----------------------------------------------------------

function StoreHealth({ profile, state }: { profile: Profile; state?: SimState }) {
  const [log, setLog] = useState<{ id: number; path: string; status: number; ms: number; bot: boolean }[]>([]);
  const n = useRef(0);

  useEffect(() => {
    const t = setInterval(() => {
      const isErr = Math.random() < profile.errorRate;
      const isBot = Math.random() < profile.botShare;
      n.current += 1;
      setLog((prev) => [{
        id: n.current,
        path: isErr ? "/api/checkout/session" : PATHS[Math.floor(Math.random() * PATHS.length)],
        status: isErr ? profile.httpStatus : 200,
        ms: Math.max(8, Math.round(profile.latencyMs * (0.6 + Math.random() * 0.9))),
        bot: isBot,
      }, ...prev].slice(0, 14));
    }, 400);
    return () => clearInterval(t);
  }, [profile]);

  const affected = CATALOG.filter((p) => profile.key !== "NONE").slice(0, 3);

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Store Health</h1>
          <p className="text-sm text-[#707072]">
            Live view of what the storefront is doing right now, from the same telemetry the AnomAI
            engine reads.
          </p>
        </div>
        <span className={`rounded-full px-3 py-1.5 text-[12px] font-bold ${
          profile.tone === "critical" ? "bg-[#FDE8E4] text-[#B32410]"
          : profile.tone === "warning" ? "bg-[#FFF4D6] text-[#8A6100]"
          : "bg-[#E7F5EC] text-[#0F7B3E]"
        }`}>
          {profile.key === "NONE" ? "Healthy" : profile.key.replace(/_/g, " ")}
        </span>
      </div>

      {profile.key !== "NONE" && (
        <div className="mt-5 rounded-lg border-l-4 border-[#D42E12] bg-[#FDE8E4] p-5">
          <div className="font-bold text-[#B32410]">{profile.label}</div>
          <p className="mt-1 text-sm text-[#8A3020]">{profile.impact}</p>
          {(state?.active_remediation || "NONE") !== "NONE" && (
            <p className="mt-2 inline-block rounded bg-white/70 px-2 py-1 font-mono text-[11px] text-[#8A3020]">
              remediation: {state?.active_remediation}
            </p>
          )}
        </div>
      )}

      <div className="mt-6 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <Stat label="Requests / min" value={profile.reqPerMin.toLocaleString()} bad={profile.reqPerMin > 5000} />
        <Stat label="Error rate" value={`${(profile.errorRate * 100).toFixed(1)}%`} bad={profile.errorRate > 0.1} />
        <Stat label="p95 latency" value={`${profile.latencyMs.toLocaleString()}ms`} bad={profile.latencyMs > 800} />
        <Stat label="Bot share" value={`${(profile.botShare * 100).toFixed(0)}%`} bad={profile.botShare > 0.3} />
        <Stat label="Conv / min" value={String(profile.convPerMin)} bad={profile.convPerMin < 10} />
        <Stat label="Auto-remediate" value={state?.auto_remediate_enabled ? "on" : "off"} />
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <section className="rounded-lg border border-[#E5E5E5] p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#707072]">Live request stream</div>
          <div className="mt-2 space-y-1">
            {log.map((l) => (
              <div key={l.id} className="flex items-center gap-2 font-mono text-[11px]">
                <span className={`w-9 shrink-0 font-bold ${
                  l.status >= 500 ? "text-[#D42E12]" : l.status >= 400 ? "text-[#B8860B]" : "text-[#0F7B3E]"
                }`}>{l.status}</span>
                <span className="min-w-0 flex-1 truncate text-[#4A4A4E]">{l.path}</span>
                {l.bot && (
                  <span className="shrink-0 rounded bg-[#FDE8E4] px-1.5 text-[9px] font-bold text-[#B32410]">
                    BOT {ASNS[l.id % ASNS.length]}
                  </span>
                )}
                <span className="w-14 shrink-0 text-right text-[#9A9A9E]">{l.ms}ms</span>
              </div>
            ))}
            {log.length === 0 && <div className="text-[11px] text-[#9A9A9E]">waiting for traffic…</div>}
          </div>
        </section>

        <section className="rounded-lg border border-[#E5E5E5] p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#707072]">Affected products</div>
          {affected.length === 0 ? (
            <p className="mt-2 text-sm text-[#707072]">No products are currently impacted.</p>
          ) : (
            <div className="mt-2 space-y-2">
              {affected.map((p) => (
                <div key={p.id} className="flex items-center gap-3">
                  <img src={artDataUri(p, 80, 60)} alt="" className="h-10 w-14 rounded bg-[#F5F5F5]" />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">{p.name}</div>
                    <div className="font-mono text-[10px] text-[#9A9A9E]">{p.campaign}</div>
                  </div>
                  <span className="rounded bg-[#FDE8E4] px-2 py-0.5 text-[10px] font-bold text-[#B32410]">
                    at risk
                  </span>
                </div>
              ))}
            </div>
          )}
          <p className="mt-4 text-[11px] leading-relaxed text-[#9A9A9E]">
            This page polls <code>/api/mock/state</code> every 3 seconds. Inject an anomaly from the
            Forensic Lab and it lands here within one poll — the two views are the same incident,
            not two scripts.
          </p>
        </section>
      </div>
    </>
  );
}

function Stat({ label, value, bad }: { label: string; value: string; bad?: boolean }) {
  return (
    <div className="rounded-lg border border-[#E5E5E5] p-3">
      <div className="text-[10px] font-bold uppercase tracking-wider text-[#9A9A9E]">{label}</div>
      <div className={`mt-0.5 font-mono text-lg font-bold tabular-nums ${bad ? "text-[#D42E12]" : ""}`}>{value}</div>
    </div>
  );
}
