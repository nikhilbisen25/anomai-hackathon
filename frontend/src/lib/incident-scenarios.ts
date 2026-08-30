/**
 * The faults an operator can inject, described for an operator.
 *
 * The storefront has its own table keyed by these same scenario keys
 * (src/app/storefront/page.tsx, PROFILES) which describes the identical
 * incidents from the shopper's side -- "everyone who reaches payment sees an
 * error" rather than "conversions stop, spend continues". Two audiences, two
 * voices; the keys are what must stay aligned, not the wording.
 *
 * `tone` is severity, not decoration: critical means shoppers are blocked or
 * money is burning, warning means the numbers are wrong but the store works.
 * It matches the tone the storefront assigns to the same key.
 */

export type ScenarioTone = "critical" | "warning";

export type Scenario = {
  key: string;
  label: string;
  /** What the fault does to the system, in one line. */
  impact: string;
  tone: ScenarioTone;
  /** Shown as a toast the moment it is injected. */
  toast: string;
};

export const SCENARIOS: Scenario[] = [
  {
    key: "500_OUTAGE",
    label: "500 Outage",
    impact: "Checkout gateway returns HTTP 500. Conversions stop; ad spend continues.",
    tone: "critical",
    toast: "Injected 500 outage — checkout is now failing",
  },
  {
    key: "BOT_FLOOD",
    label: "Bot Flood",
    impact: "21k requests/min from a single ASN. Clicks bill, nothing converts.",
    tone: "critical",
    toast: "Injected bot flood — traffic is now 91% automated",
  },
  {
    key: "PAYMENT_DECLINE",
    label: "Payment Decline",
    impact: "Processor refuses valid cards. Carts reach payment and are abandoned.",
    tone: "critical",
    toast: "Injected payment decline — valid cards are being refused",
  },
  {
    key: "PIXEL_LOOP",
    label: "Pixel Loop",
    impact: "Conversion pixel fires ~4x per purchase. Shoppers are fine; reporting is not.",
    tone: "warning",
    toast: "Injected pixel loop — conversions are being over-counted",
  },
  {
    key: "LATENCY_SPIKE",
    label: "Latency Spike",
    impact: "Product API at ~9s. Most sessions abandon before the page paints.",
    tone: "warning",
    toast: "Injected latency spike — the product API is at 9s",
  },
];

export const HEALTHY_IMPACT =
  "No fault injected. Inject one below, then watch the agents triage it in real time.";

export function findScenario(key?: string): Scenario | undefined {
  if (!key || key === "NONE") return undefined;
  return SCENARIOS.find((s) => s.key === key.toUpperCase());
}
