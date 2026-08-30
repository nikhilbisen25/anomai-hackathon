/**
 * Product catalogue and generated artwork for the demo storefront.
 *
 * Art is drawn as inline SVG rather than loaded from image files. Three reasons:
 * it works with no network and no external asset host, it survives a strict CSP,
 * and it avoids putting somebody else's product photography in this repository.
 * Each product supplies a colourway and the same parametric drawing renders it.
 */

export type Product = {
  id: string;
  name: string;
  subtitle: string;
  category: "shoes" | "apparel" | "accessories";
  price: number;
  rating: number;
  reviews: number;
  colourway: { upper: string; mid: string; sole: string; accent: string };
  badge?: string;
  sizes: string[];
  description: string;
  /** Which simulated campaign drives this product's traffic. */
  campaign: string;
};

export const SHOE_SIZES = ["6", "7", "8", "9", "10", "11", "12"];
export const APPAREL_SIZES = ["XS", "S", "M", "L", "XL"];

export const CATALOG: Product[] = [
  {
    id: "AM97-TRIPLE-BLACK",
    name: "Air Max 97",
    subtitle: "Men's Shoes",
    category: "shoes",
    price: 164.95,
    rating: 4.7,
    reviews: 2841,
    colourway: { upper: "#1C1C1E", mid: "#2E2E33", sole: "#0E0E10", accent: "#E4572E" },
    badge: "Best Seller",
    sizes: SHOE_SIZES,
    description:
      "Layered lines and a full-length visible Air unit. The 97 keeps its ripple-inspired upper and adds a reflective trim for low light.",
    campaign: "CMP_0002",
  },
  {
    id: "PEG-41-VOLT",
    name: "Pegasus 41",
    subtitle: "Men's Road Running Shoes",
    category: "shoes",
    price: 129.95,
    rating: 4.8,
    reviews: 5120,
    colourway: { upper: "#F5F5F7", mid: "#DDE3EA", sole: "#C9D3DD", accent: "#B7E43B" },
    badge: "New",
    sizes: SHOE_SIZES,
    description:
      "Responsive foam underfoot with a breathable engineered mesh. Built for daily mileage on road and treadmill.",
    campaign: "CMP_0001",
  },
  {
    id: "DUNK-LOW-COBALT",
    name: "Dunk Low Retro",
    subtitle: "Men's Shoes",
    category: "shoes",
    price: 109.95,
    rating: 4.6,
    reviews: 1930,
    colourway: { upper: "#F7F7F9", mid: "#2551C4", sole: "#EDEDF0", accent: "#2551C4" },
    sizes: SHOE_SIZES,
    description:
      "A court classic returned in its original proportions. Padded collar, leather upper, rubber cupsole.",
    campaign: "CMP_0003",
  },
  {
    id: "VMFLY-CRIMSON",
    name: "Vaporfly 3",
    subtitle: "Road Racing Shoes",
    category: "shoes",
    price: 259.95,
    rating: 4.9,
    reviews: 812,
    colourway: { upper: "#E33B4E", mid: "#F0F0F2", sole: "#1B1B1E", accent: "#FFD23F" },
    badge: "Race Day",
    sizes: SHOE_SIZES,
    description:
      "A carbon plate between two layers of lightweight foam. Built for personal bests over the marathon distance.",
    campaign: "CMP_0004",
  },
  {
    id: "TECH-FLEECE-HOODIE",
    name: "Tech Fleece Hoodie",
    subtitle: "Men's Full-Zip Hoodie",
    category: "apparel",
    price: 109.95,
    rating: 4.5,
    reviews: 3402,
    colourway: { upper: "#3A3A3F", mid: "#4A4A50", sole: "#26262A", accent: "#8A8A92" },
    sizes: APPAREL_SIZES,
    description:
      "Lightweight double-knit fleece with a smooth face and brushed back. Zip pockets and a scuba hood.",
    campaign: "CMP_0005",
  },
  {
    id: "DRIFIT-TEE-SLATE",
    name: "Dri-FIT Training Tee",
    subtitle: "Men's Short-Sleeve Top",
    category: "apparel",
    price: 34.95,
    rating: 4.4,
    reviews: 6210,
    colourway: { upper: "#2F4858", mid: "#3B5A6E", sole: "#243844", accent: "#7FD1D8" },
    sizes: APPAREL_SIZES,
    description: "Sweat-wicking fabric with a standard fit and set-in sleeves for unrestricted movement.",
    campaign: "CMP_0006",
  },
  {
    id: "HERITAGE-BACKPACK",
    name: "Heritage Backpack",
    subtitle: "Backpack (25L)",
    category: "accessories",
    price: 44.95,
    rating: 4.3,
    reviews: 1104,
    colourway: { upper: "#1F2933", mid: "#2C3A46", sole: "#151C23", accent: "#F0A202" },
    sizes: ["One Size"],
    description: "A padded laptop sleeve, a zip front pocket and adjustable straps. Built for daily carry.",
    campaign: "CMP_0007",
  },
  {
    id: "EVERYDAY-SOCKS",
    name: "Everyday Cushioned Socks",
    subtitle: "Training Crew Socks (3 Pairs)",
    category: "accessories",
    price: 19.95,
    rating: 4.6,
    reviews: 8940,
    colourway: { upper: "#E8E8EC", mid: "#D2D2D9", sole: "#BFBFC7", accent: "#1C1C1E" },
    sizes: ["S", "M", "L"],
    description: "Cushioned under the foot with a snug arch band. Sold as a three-pack.",
    campaign: "CMP_0008",
  },
];

export function findProduct(id: string): Product | undefined {
  return CATALOG.find((p) => p.id === id);
}

export function money(n: number): string {
  return `£${n.toFixed(2)}`;
}

/**
 * Parametric product artwork.
 *
 * Returns an SVG string so it can be dropped into a data URI or rendered inline.
 * Shoes get a side-profile silhouette; apparel and accessories get their own
 * shapes, so a grid of products does not look like one repeated icon.
 *
 * Every path below is authored in a fixed ART_W x ART_H coordinate space, so
 * the viewBox is pinned to that space and only the width/height attributes vary.
 * They used to be `viewBox="0 0 ${w} ${h}"`, which cropped rather than scaled:
 * at 160x120 the product is drawn almost entirely outside the box, so cart and
 * checkout thumbnails rendered as near-empty grey rectangles.
 */
const ART_W = 400;
const ART_H = 300;

export function productArt(p: Product, w = ART_W, h = ART_H): string {
  const { upper, mid, sole, accent } = p.colourway;
  const bg = `
    <defs>
      <linearGradient id="bg-${p.id}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#F2F2F5"/>
        <stop offset="100%" stop-color="#E2E2E8"/>
      </linearGradient>
      <linearGradient id="up-${p.id}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${upper}"/>
        <stop offset="100%" stop-color="${mid}"/>
      </linearGradient>
    </defs>
    <rect width="${ART_W}" height="${ART_H}" fill="url(#bg-${p.id})"/>`;

  if (p.category === "shoes") {
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${ART_W} ${ART_H}" width="${w}" height="${h}" role="img" aria-label="${p.name}">
      ${bg}
      <ellipse cx="200" cy="248" rx="132" ry="12" fill="#000" opacity="0.10"/>
      <!-- sole -->
      <path d="M56 232 C60 244 78 248 104 248 L300 248 C332 248 348 240 348 228 C348 220 338 214 318 212 L96 200 C70 198 54 214 56 232 Z" fill="${sole}"/>
      <path d="M60 226 L344 226" stroke="#FFFFFF" stroke-opacity="0.25" stroke-width="3"/>
      <!-- midsole air unit -->
      <path d="M78 214 C120 206 190 202 250 206 L318 212 C334 214 342 218 344 224 L64 224 C64 218 68 216 78 214 Z" fill="${mid}"/>
      <circle cx="120" cy="216" r="7" fill="#FFFFFF" opacity="0.5"/>
      <circle cx="152" cy="215" r="7" fill="#FFFFFF" opacity="0.5"/>
      <circle cx="184" cy="214" r="7" fill="#FFFFFF" opacity="0.5"/>
      <!-- upper -->
      <path d="M96 200 C104 158 132 128 176 116 C214 106 246 112 268 128 C288 142 300 164 314 182 C322 192 332 198 344 202 L344 210 L96 200 Z" fill="url(#up-${p.id})"/>
      <!-- collar + heel -->
      <path d="M300 132 C316 146 322 166 326 186 L312 188 C306 168 298 150 288 138 Z" fill="${mid}"/>
      <!-- swoosh-free accent stripe: a diagonal speed flash -->
      <path d="M140 190 C176 172 214 158 258 152 L262 166 C220 172 182 186 148 202 Z" fill="${accent}"/>
      <!-- laces -->
      <g stroke="#FFFFFF" stroke-opacity="0.85" stroke-width="4" stroke-linecap="round">
        <line x1="176" y1="132" x2="206" y2="146"/>
        <line x1="186" y1="124" x2="216" y2="138"/>
        <line x1="196" y1="117" x2="226" y2="131"/>
      </g>
      <path d="M168 122 C186 112 208 110 226 116 L222 126 C206 121 188 122 172 130 Z" fill="#FFFFFF" opacity="0.9"/>
    </svg>`;
  }

  if (p.category === "apparel") {
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${ART_W} ${ART_H}" width="${w}" height="${h}" role="img" aria-label="${p.name}">
      ${bg}
      <ellipse cx="200" cy="262" rx="96" ry="10" fill="#000" opacity="0.10"/>
      <path d="M148 60 L120 76 L92 116 L118 138 L136 118 L136 250 L264 250 L264 118 L282 138 L308 116 L280 76 L252 60 C240 76 216 82 200 82 C184 82 160 76 148 60 Z" fill="url(#up-${p.id})"/>
      <path d="M200 82 L200 250" stroke="${sole}" stroke-width="3" opacity="0.55"/>
      <path d="M164 66 C176 84 224 84 236 66 L228 60 C216 74 184 74 172 60 Z" fill="${sole}"/>
      <rect x="150" y="176" width="40" height="7" rx="3.5" fill="${accent}"/>
      <rect x="210" y="176" width="40" height="7" rx="3.5" fill="${accent}" opacity="0.55"/>
    </svg>`;
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${ART_W} ${ART_H}" width="${w}" height="${h}" role="img" aria-label="${p.name}">
    ${bg}
    <ellipse cx="200" cy="258" rx="88" ry="10" fill="#000" opacity="0.10"/>
    <rect x="132" y="92" width="136" height="158" rx="26" fill="url(#up-${p.id})"/>
    <path d="M158 92 C158 62 242 62 242 92" stroke="${sole}" stroke-width="12" fill="none" stroke-linecap="round"/>
    <rect x="150" y="150" width="100" height="52" rx="12" fill="${sole}" opacity="0.55"/>
    <rect x="176" y="118" width="48" height="8" rx="4" fill="${accent}"/>
    <circle cx="200" cy="176" r="9" fill="${accent}"/>
  </svg>`;
}

export function artDataUri(p: Product, w?: number, h?: number): string {
  return `data:image/svg+xml;utf8,${encodeURIComponent(productArt(p, w, h))}`;
}
