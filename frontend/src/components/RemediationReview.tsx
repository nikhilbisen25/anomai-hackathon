"use client";

/**
 * Staged remediation review.
 *
 * The default path executes a remediation on one click. This is the second
 * option: the operator is shown the discrete steps Agent_04 would take, ticks
 * the ones they authorise, and only then does anything run.
 *
 * Two things it deliberately does NOT do:
 *
 *   - It does not pretend a write reached an external system. Every write step
 *     is labelled SIMULATED, because this build has no ad-platform, tag-manager
 *     or WAF integration and the project's rules forbid implying one.
 *   - It does not pre-tick a high-risk step. Publishing a GTM container or
 *     pausing delivery is an opt-in, never an inherited default.
 *
 * Rendered only when /api/ai_status reports approval_flow_enabled, which tracks
 * ANOMAI_APPROVAL_FLOW_ENABLED on the server (default off).
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  X, ShieldCheck, AlertTriangle, Eye, Cpu, PenLine, Check, Loader2,
  RotateCcw, Lock, ChevronRight,
} from "lucide-react";

export interface PlanStep {
  id: string;
  title: string;
  detail: string;
  kind: "read" | "compute" | "write";
  system: string | null;
  scope: string | null;
  risk: "none" | "low" | "high";
  reversible: boolean;
  required: boolean;
  default_approved: boolean;
  simulated: boolean;
  duration_ms: number;
}

interface Plan {
  action_code: string;
  title: string;
  summary: string;
  generic: boolean;
  campaign: string;
  steps: PlanStep[];
  totals: { steps: number; writes: number; high_risk: number; required: number; estimated_ms: number };
  simulated_notice: string;
}

interface ExecutedStep extends PlanStep {
  outcome: "executed" | "skipped";
  note: string;
}

interface RunResult {
  executed: number;
  declined: number;
  writes_executed: number;
  high_risk_executed: number;
  state_changing: boolean;
  steps: ExecutedStep[];
}

type Phase = "loading" | "review" | "running" | "done" | "error";

const KIND_ICON = { read: Eye, compute: Cpu, write: PenLine } as const;

const KIND_LABEL: Record<PlanStep["kind"], string> = {
  read: "READ",
  compute: "COMPUTE",
  write: "WRITE",
};

function riskClasses(risk: PlanStep["risk"]) {
  if (risk === "high") return "bg-red-500/10 text-red-500 border-red-500/30";
  if (risk === "low") return "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30";
  return "bg-slate-500/10 text-slate-500 dark:text-[#A0A0A0] border-slate-400/30";
}

export default function RemediationReview({
  actionCode, alertId, campaignId, onClose, onComplete,
}: {
  actionCode: string;
  alertId?: string;
  campaignId?: string;
  onClose: () => void;
  onComplete: (msg: string, mitigated: boolean) => void;
}) {
  const [phase, setPhase] = useState<Phase>("loading");
  const [plan, setPlan] = useState<Plan | null>(null);
  const [approved, setApproved] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RunResult | null>(null);
  const [runningIndex, setRunningIndex] = useState(-1);

  /* ------------------------------------------------------------ load plan -- */
  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({ action_code: actionCode });
    if (alertId) params.set("alert_id", alertId);
    if (campaignId) params.set("campaign_id", campaignId);

    fetch(`/api/remediation_plan?${params}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`plan unavailable (${r.status})`))))
      .then((p: Plan) => {
        if (cancelled) return;
        setPlan(p);
        setApproved(new Set(p.steps.filter((s) => s.default_approved).map((s) => s.id)));
        setPhase("review");
      })
      .catch((e) => {
        if (cancelled) return;
        setError(e.message);
        setPhase("error");
      });
    return () => { cancelled = true; };
  }, [actionCode, alertId, campaignId]);

  /* ----------------------------------------------------- escape to close -- */
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && phase !== "running") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, phase]);

  const toggle = useCallback((step: PlanStep) => {
    if (step.required) return;
    setApproved((prev) => {
      const next = new Set(prev);
      if (next.has(step.id)) next.delete(step.id);
      else next.add(step.id);
      return next;
    });
  }, []);

  const summary = useMemo(() => {
    if (!plan) return null;
    const sel = plan.steps.filter((s) => approved.has(s.id));
    return {
      total: plan.steps.length,
      chosen: sel.length,
      writes: sel.filter((s) => s.kind === "write").length,
      highRisk: sel.filter((s) => s.risk === "high").length,
      seconds: (sel.reduce((a, s) => a + s.duration_ms, 0) / 1000).toFixed(1),
    };
  }, [plan, approved]);

  /* -------------------------------------------------------------- execute -- */
  const run = async () => {
    if (!plan) return;
    setPhase("running");
    setRunningIndex(0);

    // Walk the list so the operator watches it happen rather than seeing a
    // spinner and then a result. Only approved steps consume time.
    const chosen = plan.steps.map((s, i) => ({ s, i })).filter(({ s }) => approved.has(s.id));
    for (const { s, i } of chosen) {
      setRunningIndex(i);
      await new Promise((r) => setTimeout(r, Math.min(s.duration_ms, 700)));
    }
    setRunningIndex(plan.steps.length);

    try {
      const res = await fetch("/api/mock/remediate_staged", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action_code: actionCode,
          approved_steps: [...approved],
          alert_id: alertId,
          campaign_id: campaignId,
          triggered_by: "USER_OPERATOR_REVIEWED",
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || `execution failed (${res.status})`);
      }
      const json = await res.json();
      setResult(json.result);
      setPhase("done");
      onComplete(
        json.result.state_changing
          ? `Approved ${json.result.executed} of ${json.result.executed + json.result.declined} steps — incident mitigated and logged.`
          : `Review recorded. No write was approved, so the incident remains open.`,
        json.result.state_changing,
      );
    } catch (e: any) {
      setError(e.message);
      setPhase("error");
    }
  };

  /* ----------------------------------------------------------------- view -- */
  return (
    <div
      className="fixed inset-0 z-[170] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={(e) => { if (e.target === e.currentTarget && phase !== "running") onClose(); }}
      role="dialog"
      aria-modal="true"
      aria-label="Review remediation plan"
    >
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl dark:border-[#3a3a3a] dark:bg-[#181818]">

        {/* header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-6 py-5 dark:border-[#2a2a2a]">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <ShieldCheck size={16} className="text-[#78D639]" />
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#78D639]">
                Staged review — Agent_04_Remediation
              </span>
            </div>
            <h2 className="mt-1.5 truncate text-lg font-bold text-gray-900 dark:text-white">
              {plan?.title ?? "Loading plan…"}
            </h2>
            {alertId && (
              <div className="mt-0.5 font-mono text-[11px] text-gray-500 dark:text-[#A0A0A0]">
                {alertId} · {campaignId || plan?.campaign}
              </div>
            )}
          </div>
          <button
            onClick={onClose}
            disabled={phase === "running"}
            aria-label="Close"
            className="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-900 disabled:opacity-40 dark:hover:bg-[#2A2A2A] dark:hover:text-white"
          >
            <X size={18} />
          </button>
        </div>

        {/* body */}
        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-5">
          {phase === "loading" && (
            <div className="flex items-center gap-2 py-10 text-sm text-gray-500 dark:text-[#A0A0A0]">
              <Loader2 size={16} className="animate-spin" /> Building the execution plan…
            </div>
          )}

          {phase === "error" && (
            <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-4">
              <div className="flex items-center gap-2 text-sm font-bold text-red-500">
                <AlertTriangle size={15} /> Could not run the staged plan
              </div>
              <p className="mt-1.5 text-[12.5px] text-red-500/90">{error}</p>
            </div>
          )}

          {plan && phase !== "loading" && phase !== "error" && (
            <>
              <p className="text-[13px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
                {plan.summary}
              </p>

              <div className="mt-4 flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5">
                <Lock size={13} className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-400" />
                <p className="text-[11.5px] leading-relaxed text-amber-700 dark:text-amber-300">
                  {plan.simulated_notice}
                </p>
              </div>

              <div className="mt-5 space-y-2">
                {plan.steps.map((step, i) => {
                  const on = approved.has(step.id);
                  const Icon = KIND_ICON[step.kind];
                  const executed = result?.steps.find((s) => s.id === step.id);
                  const isRunning = phase === "running" && runningIndex === i && on;
                  const isDone = (phase === "running" && runningIndex > i && on)
                    || executed?.outcome === "executed";

                  return (
                    <div
                      key={step.id}
                      className={`rounded-2xl border p-3.5 transition-colors ${
                        on
                          ? "border-slate-300 bg-slate-50 dark:border-[#3a3a3a] dark:bg-[#1f1f1f]"
                          : "border-slate-200 bg-white opacity-60 dark:border-[#2a2a2a] dark:bg-[#141414]"
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <button
                          onClick={() => toggle(step)}
                          disabled={step.required || phase !== "review"}
                          aria-label={`${on ? "Decline" : "Approve"} step: ${step.title}`}
                          className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-md border-2 transition-all ${
                            on
                              ? "border-[#78D639] bg-[#78D639] text-black"
                              : "border-slate-300 dark:border-[#4d4d4d]"
                          } ${step.required || phase !== "review" ? "cursor-not-allowed opacity-70" : "cursor-pointer"}`}
                        >
                          {on && <Check size={13} strokeWidth={3.5} />}
                        </button>

                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                            <Icon size={13} className="shrink-0 text-gray-400 dark:text-[#777777]" />
                            <span className="text-[13px] font-bold text-gray-900 dark:text-white">
                              {step.title}
                            </span>
                            <span className="rounded bg-slate-200 px-1.5 py-0.5 font-mono text-[9px] font-bold text-slate-600 dark:bg-[#2a2a2a] dark:text-[#A0A0A0]">
                              {KIND_LABEL[step.kind]}
                            </span>
                            {step.risk !== "none" && (
                              <span className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-bold uppercase ${riskClasses(step.risk)}`}>
                                {step.risk} risk
                              </span>
                            )}
                            {step.required && (
                              <span className="rounded bg-[#78D639]/15 px-1.5 py-0.5 font-mono text-[9px] font-bold text-[#4d8f1f] dark:text-[#78D639]">
                                REQUIRED
                              </span>
                            )}
                            {isRunning && <Loader2 size={12} className="animate-spin text-[#78D639]" />}
                            {isDone && !isRunning && <Check size={12} className="text-[#78D639]" />}
                          </div>

                          <p className="mt-1 text-[12px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
                            {step.detail}
                          </p>

                          {step.kind === "write" && (
                            <div className="mt-2 flex flex-wrap items-center gap-1.5">
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[9.5px] text-slate-600 dark:bg-[#222222] dark:text-[#A0A0A0]">
                                {step.system}
                              </span>
                              <ChevronRight size={10} className="text-gray-400" />
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[9.5px] text-slate-600 dark:bg-[#222222] dark:text-[#A0A0A0]">
                                scope: {step.scope}
                              </span>
                              <span className="rounded bg-amber-500/10 px-1.5 py-0.5 font-mono text-[9.5px] font-bold text-amber-600 dark:text-amber-400">
                                SIMULATED
                              </span>
                              {step.reversible && (
                                <span className="flex items-center gap-1 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[9.5px] text-slate-600 dark:bg-[#222222] dark:text-[#A0A0A0]">
                                  <RotateCcw size={9} /> reversible
                                </span>
                              )}
                            </div>
                          )}

                          {executed?.outcome === "skipped" && (
                            <div className="mt-2 font-mono text-[10px] font-bold text-gray-400 dark:text-[#777777]">
                              DECLINED — not executed
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {phase === "done" && result && (
                <div className={`mt-5 rounded-2xl border p-4 ${
                  result.state_changing
                    ? "border-[#78D639]/40 bg-[#78D639]/10"
                    : "border-amber-500/30 bg-amber-500/10"
                }`}>
                  <div className="text-[13px] font-bold text-gray-900 dark:text-white">
                    {result.state_changing
                      ? "Executed and recorded"
                      : "Review recorded — nothing was changed"}
                  </div>
                  <p className="mt-1 text-[12px] leading-relaxed text-gray-700 dark:text-[#C8C8C8]">
                    {result.executed} step{result.executed === 1 ? "" : "s"} approved,{" "}
                    {result.declined} declined. {result.writes_executed} write
                    {result.writes_executed === 1 ? "" : "s"} performed
                    {result.high_risk_executed > 0
                      ? `, of which ${result.high_risk_executed} high risk.`
                      : ", none of them high risk."}{" "}
                    The receipt in the audit ledger records exactly which steps you declined.
                  </p>
                </div>
              )}
            </>
          )}
        </div>

        {/* footer */}
        {plan && (phase === "review" || phase === "running") && summary && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-6 py-4 dark:border-[#2a2a2a]">
            <div className="text-[11.5px] text-gray-500 dark:text-[#A0A0A0]">
              <span className="font-bold text-gray-900 dark:text-white">
                {summary.chosen}/{summary.total}
              </span>{" "}
              steps approved · {summary.writes} write{summary.writes === 1 ? "" : "s"}
              {summary.highRisk > 0 && (
                <span className="ml-1 font-bold text-red-500">
                  · {summary.highRisk} high risk
                </span>
              )}
              {" · ~"}{summary.seconds}s
            </div>
            <div className="flex gap-2">
              <button
                onClick={onClose}
                disabled={phase === "running"}
                className="rounded-xl border border-gray-300 px-4 py-2 text-xs font-semibold text-gray-700 transition-colors hover:bg-gray-100 disabled:opacity-40 dark:border-[#404040] dark:text-gray-300 dark:hover:bg-[#222222]"
              >
                Cancel
              </button>
              <button
                onClick={run}
                disabled={phase === "running"}
                className="flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#78D639] to-[#F5DF4D] px-5 py-2.5 text-xs font-extrabold text-black shadow-md shadow-[#78D639]/20 transition-all hover:scale-105 disabled:opacity-60 disabled:hover:scale-100"
              >
                {phase === "running"
                  ? <><Loader2 size={13} className="animate-spin" /> Executing…</>
                  : <><ShieldCheck size={13} /> Approve &amp; execute {summary.chosen} step{summary.chosen === 1 ? "" : "s"}</>}
              </button>
            </div>
          </div>
        )}

        {phase === "done" && (
          <div className="flex justify-end border-t border-slate-200 px-6 py-4 dark:border-[#2a2a2a]">
            <button
              onClick={onClose}
              className="rounded-xl bg-gradient-to-r from-[#78D639] to-[#F5DF4D] px-5 py-2.5 text-xs font-extrabold text-black"
            >
              Close
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
