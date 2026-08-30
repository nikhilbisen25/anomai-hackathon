"use client";

import { useState } from "react";
import {
  Bot,
  CreditCard,
  ExternalLink,
  Loader2,
  RefreshCw,
  ServerCrash,
  ShoppingCart,
  Timer,
  Repeat,
  Zap,
} from "lucide-react";

import { HEALTHY_IMPACT, SCENARIOS, findScenario } from "@/lib/incident-scenarios";

/**
 * The fault injection sandbox.
 *
 * The previous version was one wrapping row of eight identically-weighted
 * pills: five scenarios in five unrelated colours, a test purchase, a link to
 * the storefront, and a gradient Reset that was the loudest control on screen.
 * Three problems worth naming, because the fixes below are answers to them:
 *
 *  1. It never showed what was already injected. `active_anomaly` was in state
 *     the whole time; the only hint was the HTTP badge. The scenario buttons
 *     are now a selectable set -- the running fault is filled and pulsing, the
 *     rest recede -- so the control bar states the system's condition instead
 *     of just offering to change it.
 *  2. Colour distinguished buttons rather than encoding anything. It now
 *     carries severity, using the same critical/warning split the storefront
 *     assigns to the same scenario keys.
 *  3. Injecting, verifying and resetting are three different kinds of act and
 *     looked like one. They are now three groups, and Reset is quiet.
 *
 * Requests are single-flight per control: a second click while one is in
 * flight is ignored, which the old handlers allowed.
 */

type SimSnapshot = {
  active_anomaly?: string;
  active_remediation?: string;
  kpis?: Record<string, number>;
};

type Props = {
  simState?: SimSnapshot;
  /** Revalidate the simulator SWR key. */
  onMutated: () => void;
  /** Extra teardown the dashboard owns (resolved alert ids, metrics). */
  onReset?: () => void;
  showToast: (message: string, tone?: "success" | "error" | "info") => void;
};

const ICONS: Record<string, typeof Zap> = {
  "500_OUTAGE": ServerCrash,
  BOT_FLOOD: Bot,
  PIXEL_LOOP: Repeat,
  PAYMENT_DECLINE: CreditCard,
  LATENCY_SPIKE: Timer,
};

const TONE_STYLES = {
  critical: {
    idle: "bg-white dark:bg-transparent border-red-200 text-red-700 hover:bg-red-50 dark:border-red-500/25 dark:text-red-400 dark:hover:bg-red-500/10",
    active: "border-red-500 bg-red-100 dark:bg-red-500/15 text-red-800 dark:text-red-300 ring-1 ring-red-500/40",
    dot: "bg-red-500",
  },
  warning: {
    idle: "bg-white dark:bg-transparent border-amber-200 text-amber-700 hover:bg-amber-50 dark:border-amber-500/25 dark:text-amber-400 dark:hover:bg-amber-500/10",
    active: "border-amber-500 bg-amber-100 dark:bg-amber-500/15 text-amber-900 dark:text-amber-300 ring-1 ring-amber-500/40",
    dot: "bg-amber-500",
  },
} as const;

const FOCUS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#78D639] focus-visible:ring-offset-2 focus-visible:ring-offset-white dark:focus-visible:ring-offset-[#181818]";

const GROUP_LABEL =
  "text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400 dark:text-[#6c6c6c]";

export default function FaultInjectionBar({ simState, onMutated, onReset, showToast }: Props) {
  const [pending, setPending] = useState<string | null>(null);

  const activeKey = (simState?.active_anomaly || "NONE").toUpperCase();
  const active = findScenario(activeKey);
  const mitigated = (simState?.active_remediation || "NONE") !== "NONE";
  const httpStatus = simState?.kpis?.active_http_status || 200;
  const isOutage = httpStatus === 500;

  /** Single-flight: a second click while one is in flight is dropped. */
  const run = async (id: string, work: () => Promise<void>) => {
    if (pending) return;
    setPending(id);
    try {
      await work();
    } catch {
      showToast("The simulator did not respond. Is the API running?", "error");
    } finally {
      setPending(null);
    }
  };

  const inject = (key: string) => {
    const scenario = SCENARIOS.find((s) => s.key === key)!;
    return run(key, async () => {
      await fetch("/api/mock/inject", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: key }),
      });
      onMutated();
      showToast(scenario.toast, scenario.tone === "critical" ? "error" : "info");
    });
  };

  const testPurchase = () =>
    run("purchase", async () => {
      await fetch("/api/mock/purchase", { method: "POST" });
      onMutated();
      showToast(
        isOutage ? "Checkout failed: 500 outage" : "Test order placed ($49.00). Telemetry logged.",
        isOutage ? "error" : "success",
      );
    });

  const reset = () =>
    run("reset", async () => {
      await fetch("/api/mock/reset", { method: "POST" });
      onReset?.();
      onMutated();
      showToast("Telemetry stream reset to baseline", "info");
    });

  return (
    <div className="bg-white dark:bg-[#181818] rounded-3xl border border-slate-200/90 dark:border-[#3a3a3a] p-5 shadow-sm hover:shadow-md transition-all flex flex-col gap-5">

      {/* Header: what this is, and what the system is doing right now. */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div
            className={`w-10 h-10 shrink-0 rounded-2xl flex items-center justify-center shadow-sm transition-colors ${
              active
                ? "bg-red-500/15 text-red-600 dark:text-red-400"
                : "bg-[#78D639]/15 text-slate-900 dark:text-[#78D639]"
            }`}
          >
            <Zap size={20} />
          </div>
          <div className="min-w-0">
            <span className="font-bold text-xs text-slate-900 dark:text-white uppercase tracking-wider">
              Live Anomaly &amp; Fault Injection Sandbox
            </span>
            {/* The impact line is the fault's own description, so the header
                says what is wrong rather than only that something is. */}
            <p className="text-[11px] text-slate-500 dark:text-[#A0A0A0] mt-1 max-w-[60ch]">
              {active ? active.impact : HEALTHY_IMPACT}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {mitigated && (
            <span className="text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full border bg-[#78D639]/10 text-[#4d8a20] dark:text-[#78D639] border-[#78D639]/30">
              MITIGATED
            </span>
          )}
          <span
            className={`text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full border ${
              isOutage
                ? "bg-red-500/20 text-red-600 dark:text-red-400 border-red-500/40 animate-pulse"
                : "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20"
            }`}
          >
            HTTP {httpStatus} {isOutage ? "OUTAGE" : "HEALTHY"}
          </span>
        </div>
      </div>

      {/* Group 1: the faults. A selectable set, not five buttons. */}
      <div className="flex flex-col gap-2">
        <span className={GROUP_LABEL}>Inject fault</span>
        <div className="flex flex-wrap gap-2">
          {SCENARIOS.map((scenario) => {
            const Icon = ICONS[scenario.key] ?? Zap;
            const isActive = activeKey === scenario.key;
            const isPending = pending === scenario.key;
            const tone = TONE_STYLES[scenario.tone];
            return (
              <button
                key={scenario.key}
                type="button"
                onClick={() => inject(scenario.key)}
                disabled={!!pending}
                aria-pressed={isActive}
                title={scenario.impact}
                className={`group px-3 py-2 rounded-full border text-xs font-bold transition-all flex items-center gap-1.5 shadow-sm cursor-pointer disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS} ${
                  isActive ? tone.active : tone.idle
                }`}
              >
                {isPending ? (
                  <Loader2 size={13} className="animate-spin" />
                ) : (
                  <Icon size={13} />
                )}
                {scenario.label}
                {isActive && (
                  <span className="flex items-center gap-1 ml-0.5 text-[10px] font-mono uppercase tracking-wide opacity-80">
                    <span className={`w-1.5 h-1.5 rounded-full ${tone.dot} animate-pulse`} />
                    live
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Group 2 and 3: how you check the fault landed, and how you clear it.
          Reset sits apart and is deliberately the quietest control here -- it
          throws away the incident everything else on this screen is about. */}
      <div className="flex flex-wrap items-end justify-between gap-4 pt-4 border-t border-slate-100 dark:border-[#262626]">
        <div className="flex flex-col gap-2">
          <span className={GROUP_LABEL}>Verify the blast radius</span>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={testPurchase}
              disabled={!!pending}
              className={`px-3.5 py-2 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-[#252525] dark:hover:bg-[#303030] text-xs font-bold text-slate-800 dark:text-white border border-slate-200 dark:border-[#3a3a3a] transition-all flex items-center gap-1.5 shadow-sm cursor-pointer disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS}`}
            >
              {pending === "purchase" ? (
                <Loader2 size={13} className="animate-spin" />
              ) : (
                <ShoppingCart size={13} className={isOutage ? "text-red-500" : "text-[#78D639]"} />
              )}
              {isOutage ? "Attempt purchase ($49)" : "Test purchase ($49)"}
            </button>

            {/* Opens the customer-facing mirror of whatever is injected. Both
                read the same /api/mock/state, so they cannot disagree. */}
            <a
              href="/storefront"
              target="_blank"
              rel="noopener noreferrer"
              className={`px-3.5 py-2 rounded-full bg-slate-900 hover:bg-black text-xs font-bold text-white dark:bg-white dark:hover:bg-slate-200 dark:text-black border border-slate-900 dark:border-white transition-all flex items-center gap-1.5 cursor-pointer shadow-sm ${FOCUS}`}
            >
              <ExternalLink size={13} /> Open live storefront
            </a>
          </div>
        </div>

        <button
          type="button"
          onClick={reset}
          disabled={!!pending}
          className={`px-3.5 py-2 rounded-full border border-slate-200 dark:border-[#3a3a3a] text-xs font-bold text-slate-500 dark:text-[#A0A0A0] hover:text-slate-900 hover:border-slate-300 dark:hover:text-white dark:hover:border-[#555] transition-all flex items-center gap-1.5 cursor-pointer disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS}`}
        >
          {pending === "reset" ? (
            <Loader2 size={13} className="animate-spin" />
          ) : (
            <RefreshCw size={13} />
          )}
          Reset baseline
        </button>
      </div>
    </div>
  );
}
