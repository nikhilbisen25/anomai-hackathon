"use client";

/**
 * "How it works" — the explainer screen.
 *
 * Every number, column name and worked example on this page was read out of the
 * running system, not written by hand:
 *
 *   row counts        wc -l on channel_*.csv / normalized_metrics.csv
 *   column names      the CSV header rows
 *   the CMP_0002      backend.routers.channels.cross_channel_incidents(min_channels=2)
 *   incident          -> total_correlated=10, single_channel_alerts=19
 *   agent names       backend/agents/orchestrator.py
 *
 * If the dataset is regenerated these will move. Re-read them rather than
 * editing them to look right.
 */

import {
  ArrowRight, Database, Layers, Search, Network, Cpu, ShieldCheck,
  AlertTriangle, CheckCircle2, Radio, Lock, Boxes, GitMerge,
} from "lucide-react";

/* ---------------------------------------------------------------- palette -- */

const CH = {
  paid:   { label: "Paid Media",      tint: "#F59E0B", file: "channel_paid.csv",   rows: "2,400", cols: 13 },
  social: { label: "Social / Organic", tint: "#38BDF8", file: "channel_social.csv", rows: "720",   cols: 13 },
  crm:    { label: "CRM Pipeline",    tint: "#A78BFA", file: "channel_crm.csv",    rows: "1,303", cols: 12 },
  web:    { label: "Web Analytics",   tint: "#F472B6", file: "channel_web.csv",    rows: "1,200", cols: 14 },
} as const;

type ChKey = keyof typeof CH;
const ORDER: ChKey[] = ["paid", "social", "crm", "web"];

/** The fields that make each silo genuinely incompatible with the others. */
const SIGNATURE_FIELDS: Record<ChKey, string[]> = {
  paid:   ["impressions", "clicks", "spend", "conversions", "cpa_$", "revenue"],
  social: ["engagements", "reactions", "shares", "follower_delta", "sentiment_score"],
  crm:    ["lead_id", "stage", "lifecycle_days", "mql_score", "deal_value", "churn_risk"],
  web:    ["sessions", "pageviews", "http_5xx_rate", "checkout_starts", "checkout_completions"],
};

const SYSTEM_OF_RECORD: Record<ChKey, string> = {
  paid:   "Ad platform reporting API",
  social: "Social platform insights API",
  crm:    "CRM (Salesforce / HubSpot equivalent)",
  web:    "Web analytics / RUM",
};

const WHY: Record<ChKey, string> = {
  paid:   "The only channel that carries money out, so budget drain shows up here first.",
  social: "Sentiment turns before revenue does — a backlash lands here hours early.",
  crm:    "Paid can report a conversion the pipeline never sees. That gap is attribution lying.",
  web:    "A 5xx spike here is the root cause behind the drain. This channel explains why.",
};

/* ----------------------------------------------------------------- shared -- */

function Section({
  step, title, lede, children,
}: { step: string; title: string; lede?: string; children: React.ReactNode }) {
  return (
    <section className="scroll-mt-24">
      <div className="flex items-baseline gap-3">
        <span className="font-mono text-[11px] font-bold tracking-widest text-[#78D639]">{step}</span>
        <h2 className="text-lg font-bold text-gray-900 dark:text-white">{title}</h2>
      </div>
      {lede && (
        <p className="mt-1.5 max-w-3xl text-[13px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
          {lede}
        </p>
      )}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function Card({ className = "", children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={`rounded-2xl border border-slate-200 bg-white dark:border-[#3a3a3a] dark:bg-[#181818] ${className}`}>
      {children}
    </div>
  );
}

function Chip({ children, tint }: { children: React.ReactNode; tint?: string }) {
  return (
    <span
      className="inline-block rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold"
      style={
        tint
          ? { background: `${tint}1F`, color: tint }
          : undefined
      }
    >
      {children}
    </span>
  );
}

/* ------------------------------------------------------------------- page -- */

export default function HowItWorks() {
  return (
    <div className="mx-auto max-w-[1180px] space-y-14 pb-8">

      {/* ---------------------------------------------------------- thesis -- */}
      <header>
        <div className="inline-flex items-center gap-2 rounded-full border border-[#78D639]/40 bg-[#78D639]/10 px-3 py-1">
          <span className="h-1.5 w-1.5 rounded-full bg-[#78D639]" />
          <span className="text-[11px] font-bold tracking-wide text-[#4d8f1f] dark:text-[#78D639]">
            HOW ANOMAI WORKS
          </span>
        </div>

        <h1 className="mt-4 max-w-4xl text-3xl font-bold leading-tight tracking-tight text-gray-900 dark:text-white md:text-4xl">
          Four marketing systems describe the same failure in four different
          vocabularies. AnomAI reads all four and reports{" "}
          <span className="bg-gradient-to-r from-[#78D639] to-[#F5DF4D] bg-clip-text text-transparent">
            one incident
          </span>
          .
        </h1>

        <p className="mt-4 max-w-3xl text-[15px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
          A single-channel tool watching ad spend sees budget burning. It cannot tell
          you the checkout is returning 5xx, so it raises an alert with no cause and
          no fix. This page walks the whole path — from four incompatible CSVs to a
          signed remediation receipt — in seven steps.
        </p>

        <div className="mt-7 grid gap-3 sm:grid-cols-3">
          {[
            { v: "4", l: "source silos, genuinely different schemas" },
            { v: "10", l: "windows where 2+ silos failed together" },
            { v: "19", l: "single-silo alerts a legacy tool would fire blind" },
          ].map((s) => (
            <Card key={s.l} className="p-5">
              <div className="font-mono text-3xl font-bold text-gray-900 dark:text-white">{s.v}</div>
              <div className="mt-1 text-[12px] leading-snug text-gray-500 dark:text-[#A0A0A0]">{s.l}</div>
            </Card>
          ))}
        </div>
      </header>

      {/* ------------------------------------------------- master flow SVG -- */}
      <Section
        step="THE FLOW"
        title="Seven stages, end to end"
        lede="Everything below is one pass through this pipeline. Stages 1–3 are data work; 4–7 are the agent pipeline."
      >
        <Card className="overflow-x-auto p-6">
          <FlowDiagram />
        </Card>
      </Section>

      {/* ------------------------------------------------ 1. the four silos -- */}
      <Section
        step="STAGE 01"
        title="Four silos that cannot be joined"
        lede="These are not four copies of one table with the channel name swapped. Each has its own grain, its own system of record, and its own idea of what a good outcome looks like — which is exactly why the incident is invisible from inside any one of them."
      >
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {ORDER.map((k) => {
            const c = CH[k];
            return (
              <Card key={k} className="flex flex-col p-5">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.tint }} />
                  <span className="text-sm font-bold text-gray-900 dark:text-white">{c.label}</span>
                </div>

                <div className="mt-1 font-mono text-[10px] text-gray-400 dark:text-[#777777]">
                  {c.file}
                </div>

                <div className="mt-3 flex gap-4 border-y border-slate-100 py-2.5 dark:border-[#2a2a2a]">
                  <div>
                    <div className="font-mono text-base font-bold text-gray-900 dark:text-white">{c.rows}</div>
                    <div className="text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#777777]">rows</div>
                  </div>
                  <div>
                    <div className="font-mono text-base font-bold text-gray-900 dark:text-white">{c.cols}</div>
                    <div className="text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#777777]">columns</div>
                  </div>
                </div>

                <div className="mt-3 text-[11px] font-semibold uppercase tracking-wider text-gray-400 dark:text-[#777777]">
                  Only this silo has
                </div>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {SIGNATURE_FIELDS[k].map((f) => (
                    <Chip key={f} tint={c.tint}>{f}</Chip>
                  ))}
                </div>

                <p className="mt-3 text-[12px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
                  {WHY[k]}
                </p>

                <div className="mt-auto pt-3 text-[10px] text-gray-400 dark:text-[#777777]">
                  Source: {SYSTEM_OF_RECORD[k]}
                </div>
              </Card>
            );
          })}
        </div>
      </Section>

      {/* --------------------------------------------------- 2. the conformer */}
      <Section
        step="STAGE 02"
        title="One conformer, one shared grain"
        lede="Each silo is mapped onto a common vocabulary. Nothing is thrown away — the original rows stay queryable — but every channel now answers the same seven questions, so they can be compared and joined."
      >
        <Card className="overflow-x-auto p-6">
          <ConformerDiagram />
        </Card>

        <div className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-[12px] text-gray-500 dark:text-[#A0A0A0]">
          <span className="flex items-center gap-1.5">
            <GitMerge size={13} className="text-[#78D639]" />
            2,400 + 720 + 1,303 + 1,200 = <strong className="font-mono text-gray-900 dark:text-white">5,623</strong> rows in
            <code className="font-mono text-[11px]">normalized_metrics.csv</code>
          </span>
          <span>No row is dropped in the conform step — the count reconciles exactly.</span>
        </div>
      </Section>

      {/* ------------------------------------------------------- 3. detection */}
      <Section
        step="STAGE 03"
        title="Detect inside each silo, in its own language"
        lede="A flagger runs per channel, phrased in that channel's own terms. This matters: 'spend against zero conversions' and '5xx on a landing path' are not the same test, and collapsing them into one generic z-score is how root cause gets lost."
      >
        <div className="grid gap-3 md:grid-cols-2">
          {([
            ["paid",   "Budget drain against zero conversions", "Also: click fraud, CPA escalation"],
            ["social", "Sentiment collapse and comment backlash", "Also: engagement farming, follower loss"],
            ["crm",    "Leads stalling untouched in a stage",   "Also: paid conversions with no CRM lead"],
            ["web",    "HTTP 5xx outages on a landing path",    "Also: checkout abandonment, bounce spikes"],
          ] as [ChKey, string, string][]).map(([k, primary, also]) => (
            <Card key={k} className="flex items-start gap-3 p-4">
              <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: CH[k].tint }} />
              <div className="min-w-0">
                <div className="text-[13px] font-bold text-gray-900 dark:text-white">{primary}</div>
                <div className="mt-0.5 text-[11px] text-gray-500 dark:text-[#A0A0A0]">{also}</div>
              </div>
              <span className="ml-auto shrink-0 font-mono text-[10px] text-gray-400 dark:text-[#777777]">
                {CH[k].label}
              </span>
            </Card>
          ))}
        </div>

        <Card className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 p-4">
          <Cpu size={15} className="text-[#78D639]" />
          <span className="text-[12px] text-gray-600 dark:text-[#A0A0A0]">
            Alongside the per-channel flaggers, an
            <strong className="text-gray-900 dark:text-white"> IsolationForest </strong>
            (scikit-learn) scores the unified telemetry for outliers that no single hand-written
            rule anticipated, and a forecast detector flags values that drift outside their
            predicted band.
          </span>
        </Card>
      </Section>

      {/* ----------------------------------------------------- 4. correlation */}
      <Section
        step="STAGE 04"
        title="Correlate on campaign + hour"
        lede="Flagged rows from every silo are bucketed by (campaign_id, hour). A bucket holding two or more channels is one incident with corroborating evidence. A bucket holding one is the alert a single-channel tool fires without a cause."
      >
        <div className="grid gap-4 lg:grid-cols-[1.25fr_1fr]">
          <Card className="p-6">
            <div className="text-[11px] font-bold uppercase tracking-wider text-gray-400 dark:text-[#777777]">
              Worked example — read live from the correlation endpoint
            </div>

            <div className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="font-mono text-xl font-bold text-gray-900 dark:text-white">CMP_0002</span>
              <span className="font-mono text-[12px] text-gray-500 dark:text-[#A0A0A0]">
                window 2026-08-22 00:00
              </span>
              <span className="rounded-full bg-red-500/10 px-2.5 py-0.5 text-[11px] font-bold text-red-500">
                3 silos agree
              </span>
            </div>

            <div className="mt-5 space-y-2.5">
              {([
                ["paid", "Spend continuing against zero conversions", "$234 spent · 0 conversions · 163 clicks"],
                ["crm",  "Leads arriving but stalling untouched",     "stage 'new' · 91% churn risk · 0 touches"],
                ["web",  "Landing path failing or bouncing",          "93% 5xx on /checkout · 0 checkouts"],
              ] as [ChKey, string, string][]).map(([k, signal, metric]) => (
                <div
                  key={k}
                  className="rounded-xl border-l-[3px] bg-slate-50 p-3 dark:bg-[#141414]"
                  style={{ borderLeftColor: CH[k].tint }}
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-[12px] font-bold text-gray-900 dark:text-white">{signal}</span>
                    <span className="shrink-0 font-mono text-[10px]" style={{ color: CH[k].tint }}>
                      {CH[k].label}
                    </span>
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-gray-500 dark:text-[#A0A0A0]">{metric}</div>
                </div>
              ))}
            </div>

            <div className="mt-5 rounded-xl border border-[#78D639]/30 bg-[#78D639]/[0.07] p-4">
              <div className="flex items-start gap-2.5">
                <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-[#78D639]" />
                <p className="text-[12.5px] leading-relaxed text-gray-700 dark:text-[#C8C8C8]">
                  Three independent systems, one hour, one campaign. The checkout broke; the site
                  kept serving ads into it; the leads that did arrive went untouched. That is a
                  root cause, not an alert — and no single silo could have produced it.
                </p>
              </div>
            </div>
          </Card>

          <Card className="p-6">
            <div className="text-[11px] font-bold uppercase tracking-wider text-gray-400 dark:text-[#777777]">
              Across the whole dataset
            </div>
            <CorrelationBars />
            <p className="mt-4 text-[12px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
              The 19 single-silo windows are not noise — they are the alerts a conventional tool
              would page someone about. The engine keeps them, but ranks the 10 corroborated
              incidents above them, because those are the ones that come with an explanation.
            </p>
          </Card>
        </div>
      </Section>

      {/* --------------------------------------------------- 5. agent pipeline */}
      <Section
        step="STAGE 05"
        title="Five agents carry it from signal to signed record"
        lede="The correlated incident enters a fixed five-stage pipeline. Stages 3, 4 and 5 additionally run on Google's Agent Development Kit behind default-off flags, proven byte-identical to the originals by golden tests."
      >
        <Card className="overflow-x-auto p-6">
          <AgentPipeline />
        </Card>
      </Section>

      {/* --------------------------------------------------- 6. act + record -- */}
      <Section
        step="STAGE 06"
        title="Act, then make the action provable"
        lede="Remediation and governance are separate stages on purpose: the thing that takes an action is not the thing that records it."
      >
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="p-5">
            <div className="flex items-center gap-2">
              <ShieldCheck size={16} className="text-[#78D639]" />
              <span className="text-sm font-bold text-gray-900 dark:text-white">Remediation</span>
            </div>
            <p className="mt-2 text-[12.5px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
              Selects an action code — pause budget, enable bot shield, throttle a placement —
              and either executes it automatically or stages it for human approval, depending on
              the guardrail policy set in Settings.
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {["PAUSE_BUDGET", "ENABLE_BOT_SHIELD", "STAGE_FOR_APPROVAL"].map((a) => (
                <Chip key={a} tint="#78D639">{a}</Chip>
              ))}
            </div>
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2">
              <Lock size={16} className="text-[#78D639]" />
              <span className="text-sm font-bold text-gray-900 dark:text-white">Governance ledger</span>
            </div>
            <p className="mt-2 text-[12.5px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
              Every action produces a receipt carrying the incident, the evidence, the actor
              (agent or human) and a SHA-256 digest of the record. Altering a stored receipt
              breaks its digest, so tampering is detectable per record.
            </p>
            <div className="mt-3 rounded-lg bg-slate-50 p-2.5 font-mono text-[10px] leading-relaxed text-gray-500 dark:bg-[#141414] dark:text-[#A0A0A0]">
              incident · action · actor · timestamp<br />
              → sha256(record) = 3f9a…c412
            </div>
          </Card>
        </div>
      </Section>

      {/* ------------------------------------------------- 7. the two screens -- */}
      <Section
        step="STAGE 07"
        title="The proof: two screens, one state"
        lede="The dashboard shows the incident as numbers. The demo storefront shows the same incident as the thing a shopper actually hits. Both read the same simulator state, so they cannot disagree — which is what makes the demo a demonstration rather than two synchronised scripts."
      >
        <Card className="overflow-x-auto p-6">
          <TwoScreenDiagram />
        </Card>

        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          {[
            ["Inject an anomaly", "Forensic Lab → pick a scenario", Radio],
            ["Watch both screens", "Dashboard alerts; storefront checkout starts failing", AlertTriangle],
            ["Remediate", "Action fires, receipt lands in the audit ledger", ShieldCheck],
          ].map(([t, d, Icon]) => {
            const I = Icon as typeof Radio;
            return (
              <Card key={t as string} className="p-4">
                <I size={15} className="text-[#78D639]" />
                <div className="mt-2 text-[13px] font-bold text-gray-900 dark:text-white">{t as string}</div>
                <div className="mt-0.5 text-[11.5px] leading-snug text-gray-500 dark:text-[#A0A0A0]">{d as string}</div>
              </Card>
            );
          })}
        </div>
      </Section>

      {/* ------------------------------------------------------------- stack -- */}
      <Section step="UNDER IT" title="What it is built on">
        <div className="grid gap-4 md:grid-cols-3">
          {[
            {
              h: "Data & detection", icon: Database,
              items: ["DuckDB over the channel CSVs", "pandas + scikit-learn IsolationForest", "Forecast detector behind one contract"],
            },
            {
              h: "Reasoning", icon: Cpu,
              items: ["Gemini 3.6 Flash for root-cause narrative", "Google Agent Development Kit (agents 03/04/05)", "Deterministic fallback if the model is unavailable"],
            },
            {
              h: "Surface & access", icon: Lock,
              items: ["FastAPI backend, Next.js 16 / React 19 front end", "PBKDF2 passwords, HMAC bearer tokens", "Per-brand row scoping on every route"],
            },
          ].map(({ h, icon: I, items }) => (
            <Card key={h} className="p-5">
              <div className="flex items-center gap-2">
                <I size={15} className="text-[#78D639]" />
                <span className="text-sm font-bold text-gray-900 dark:text-white">{h}</span>
              </div>
              <ul className="mt-3 space-y-1.5">
                {items.map((it) => (
                  <li key={it} className="flex gap-2 text-[12px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
                    <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-[#78D639]" />
                    {it}
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      </Section>

      {/* ------------------------------------------------------------ status -- */}
      <section>
        <Card className="p-6">
          <div className="flex items-center gap-2">
            <Boxes size={16} className="text-gray-400 dark:text-[#777777]" />
            <h2 className="text-sm font-bold text-gray-900 dark:text-white">
              What is running, and what is not
            </h2>
          </div>
          <p className="mt-2 max-w-3xl text-[12px] leading-relaxed text-gray-500 dark:text-[#A0A0A0]">
            Stated plainly, because a demo that overclaims is worth less than one that does not.
          </p>

          <div className="mt-4 grid gap-6 md:grid-cols-2">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#78D639]">Live in this build</div>
              <ul className="mt-2 space-y-1.5">
                {[
                  "Cross-channel conform + correlation over the four silos",
                  "IsolationForest detection and the five-agent pipeline",
                  "Gemini root-cause narrative through the ADK path",
                  "Auth, per-brand scoping, and the audit ledger",
                  "The storefront mirroring live simulator state",
                ].map((t) => (
                  <li key={t} className="flex gap-2 text-[12px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
                    <CheckCircle2 size={13} className="mt-0.5 shrink-0 text-[#78D639]" />
                    {t}
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-gray-400 dark:text-[#777777]">
                Built but not yet exercised
              </div>
              <ul className="mt-2 space-y-1.5">
                {[
                  "Terraform for staging + demo — written, never applied to GCP",
                  "BigQuery ML ARIMA_PLUS forecasting — never run against BigQuery",
                  "Ad-platform write-back — actions produce a receipt, not an API call",
                  "The audit ledger is tamper-evident per record, but not chained",
                ].map((t) => (
                  <li key={t} className="flex gap-2 text-[12px] leading-relaxed text-gray-600 dark:text-[#A0A0A0]">
                    <span className="mt-[6px] h-1.5 w-1.5 shrink-0 rounded-full border border-gray-400 dark:border-[#777777]" />
                    {t}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Card>
      </section>
    </div>
  );
}

/* =============================================================== diagrams == */

const AXIS = "#94a3b8";

/** Stage-by-stage pipeline. Authored at 1120x150; scales via viewBox. */
function FlowDiagram() {
  const stages = [
    { n: "01", t: "Ingest",    s: "4 silos" },
    { n: "02", t: "Conform",   s: "shared grain" },
    { n: "03", t: "Detect",    s: "per channel" },
    { n: "04", t: "Correlate", s: "campaign + hour" },
    { n: "05", t: "Diagnose",  s: "Gemini" },
    { n: "06", t: "Act",       s: "remediate" },
    { n: "07", t: "Record",    s: "signed ledger" },
  ];
  const W = 1120, H = 150, boxW = 132, gap = (W - stages.length * boxW) / (stages.length - 1);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[860px]" role="img"
         aria-label="Seven-stage pipeline: ingest, conform, detect, correlate, diagnose, act, record">
      <defs>
        <linearGradient id="hiw-flow" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#78D639" />
          <stop offset="100%" stopColor="#F5DF4D" />
        </linearGradient>
        <marker id="hiw-arrow" viewBox="0 0 10 10" refX="9" refY="5"
                markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill={AXIS} />
        </marker>
      </defs>

      {/* the spine */}
      <line x1="0" y1="60" x2={W} y2="60" stroke="url(#hiw-flow)" strokeWidth="2.5" opacity="0.35" />

      {stages.map((st, i) => {
        const x = i * (boxW + gap);
        return (
          <g key={st.n}>
            {i > 0 && (
              <line
                x1={x - gap + 6} y1="60" x2={x - 6} y2="60"
                stroke={AXIS} strokeWidth="1.5" markerEnd="url(#hiw-arrow)" opacity="0.8"
              />
            )}
            <rect x={x} y="26" width={boxW} height="68" rx="14"
                  className="fill-white stroke-slate-200 dark:fill-[#1f1f1f] dark:stroke-[#3a3a3a]" strokeWidth="1.5" />
            <circle cx={x + 20} cy="46" r="10" fill="url(#hiw-flow)" />
            <text x={x + 20} y="50" textAnchor="middle" className="fill-black"
                  fontSize="9" fontWeight="700" fontFamily="ui-monospace, monospace">
              {st.n}
            </text>
            <text x={x + 38} y="50" className="fill-gray-900 dark:fill-white" fontSize="13" fontWeight="700">
              {st.t}
            </text>
            <text x={x + 14} y="76" className="fill-gray-500 dark:fill-[#A0A0A0]"
                  fontSize="10.5" fontFamily="ui-monospace, monospace">
              {st.s}
            </text>
          </g>
        );
      })}

      <text x="0" y="128" className="fill-gray-400 dark:fill-[#777777]" fontSize="10.5">
        Data plane
      </text>
      <line x1="66" y1="124" x2="430" y2="124" stroke={AXIS} strokeWidth="1" opacity="0.45" />
      <text x="440" y="128" className="fill-gray-400 dark:fill-[#777777]" fontSize="10.5">
        Agent pipeline
      </text>
      <line x1="530" y1="124" x2={W} y2="124" stroke={AXIS} strokeWidth="1" opacity="0.45" />
    </svg>
  );
}

/** Four silos funnelling into the shared schema. Authored at 1120x330. */
function ConformerDiagram() {
  const W = 1120, H = 330;
  const rowY = [30, 100, 170, 240];
  const srcW = 300, srcH = 54;
  const midX = 470, outX = 700, outW = 400;

  const shared = [
    ["reach", "impressions · impressions · — · sessions"],
    ["interactions", "clicks · engagements · touches · pageviews"],
    ["conversions", "conversions · — · stage→won · checkout_completions"],
    ["spend", "spend · — · — · —"],
    ["value", "revenue · — · deal_value · —"],
    ["quality_score", "— · sentiment · mql_score · —"],
    ["failure_rate", "— · — · churn_risk · http_5xx_rate"],
  ];

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[900px]" role="img"
         aria-label="Four channel files mapped by a conformer into normalized_metrics with seven shared measures">
      <defs>
        <marker id="hiw-arrow2" viewBox="0 0 10 10" refX="9" refY="5"
                markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill={AXIS} />
        </marker>
      </defs>

      {ORDER.map((k, i) => {
        const c = CH[k];
        const y = rowY[i];
        return (
          <g key={k}>
            <rect x="0" y={y} width={srcW} height={srcH} rx="12"
                  className="fill-white stroke-slate-200 dark:fill-[#1f1f1f] dark:stroke-[#3a3a3a]" strokeWidth="1.5" />
            <rect x="0" y={y} width="4" height={srcH} rx="2" fill={c.tint} />
            <text x="18" y={y + 23} className="fill-gray-900 dark:fill-white" fontSize="12.5" fontWeight="700">
              {c.label}
            </text>
            <text x="18" y={y + 41} className="fill-gray-500 dark:fill-[#A0A0A0]"
                  fontSize="10.5" fontFamily="ui-monospace, monospace">
              {c.file} · {c.rows} rows · {c.cols} cols
            </text>
            <path
              d={`M${srcW + 8} ${y + srcH / 2} C ${srcW + 70} ${y + srcH / 2}, ${midX - 70} 165, ${midX - 10} 165`}
              fill="none" stroke={c.tint} strokeWidth="1.75" opacity="0.6"
            />
          </g>
        );
      })}

      {/* conformer */}
      <rect x={midX - 8} y="130" width="150" height="70" rx="14"
            className="fill-white stroke-[#78D639] dark:fill-[#1f1f1f]" strokeWidth="2" />
      <text x={midX + 67} y="158" textAnchor="middle" className="fill-gray-900 dark:fill-white"
            fontSize="12.5" fontWeight="700">
        Conformer
      </text>
      <text x={midX + 67} y="177" textAnchor="middle" className="fill-gray-500 dark:fill-[#A0A0A0]"
            fontSize="10" fontFamily="ui-monospace, monospace">
        channels.py
      </text>

      <line x1={midX + 148} y1="165" x2={outX - 10} y2="165"
            stroke={AXIS} strokeWidth="1.75" markerEnd="url(#hiw-arrow2)" />

      {/* unified table */}
      <rect x={outX} y="18" width={outW} height="294" rx="14"
            className="fill-white stroke-slate-200 dark:fill-[#1f1f1f] dark:stroke-[#3a3a3a]" strokeWidth="1.5" />
      <text x={outX + 18} y="44" className="fill-gray-900 dark:fill-white" fontSize="12.5" fontWeight="700">
        normalized_metrics.csv
      </text>
      <text x={outX + 18} y="62" className="fill-gray-500 dark:fill-[#A0A0A0]"
            fontSize="10.5" fontFamily="ui-monospace, monospace">
        5,623 rows · 11 columns · one grain
      </text>
      <line x1={outX + 18} y1="74" x2={outX + outW - 18} y2="74" stroke={AXIS} strokeWidth="1" opacity="0.3" />

      {shared.map(([name, from], i) => (
        <g key={name}>
          <text x={outX + 18} y={98 + i * 30} className="fill-gray-900 dark:fill-white"
                fontSize="11.5" fontWeight="600" fontFamily="ui-monospace, monospace">
            {name}
          </text>
          <text x={outX + 18} y={112 + i * 30} className="fill-gray-400 dark:fill-[#777777]" fontSize="9.5">
            {from}
          </text>
        </g>
      ))}
    </svg>
  );
}

/** 10 correlated vs 19 single-silo. */
function CorrelationBars() {
  const rows = [
    { label: "Correlated incidents", sub: "2+ silos, same campaign + hour", v: 10, tint: "#78D639" },
    { label: "Single-silo alerts", sub: "what a legacy tool fires, uncorroborated", v: 19, tint: "#94a3b8" },
  ];
  const max = 19;
  return (
    <div className="mt-4 space-y-4">
      {rows.map((r) => (
        <div key={r.label}>
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-[12.5px] font-bold text-gray-900 dark:text-white">{r.label}</span>
            <span className="font-mono text-lg font-bold" style={{ color: r.tint }}>{r.v}</span>
          </div>
          <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-[#262626]">
            <div className="h-full rounded-full" style={{ width: `${(r.v / max) * 100}%`, background: r.tint }} />
          </div>
          <div className="mt-1 text-[11px] text-gray-500 dark:text-[#A0A0A0]">{r.sub}</div>
        </div>
      ))}
    </div>
  );
}

/** The five orchestrator agents. Authored at 1120x120. */
function AgentPipeline() {
  const agents = [
    { id: "Agent_01_Ingestion",     t: "Ingestion",   d: "Loads telemetry",        adk: false },
    { id: "Agent_02_ML_Detector",   t: "Detection",   d: "IsolationForest scoring", adk: false },
    { id: "Agent_03_AI_Diagnostics", t: "Diagnostics", d: "Root cause via Gemini",  adk: true },
    { id: "Agent_04_Remediation",   t: "Remediation", d: "Chooses + fires action",  adk: true },
    { id: "Agent_05_Governance",    t: "Governance",  d: "Signs the audit record",  adk: true },
  ];
  const W = 1120, H = 120, boxW = 200, gap = (W - agents.length * boxW) / (agents.length - 1);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[900px]" role="img"
         aria-label="Five agents in sequence: ingestion, detection, diagnostics, remediation, governance">
      <defs>
        <marker id="hiw-arrow3" viewBox="0 0 10 10" refX="9" refY="5"
                markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill={AXIS} />
        </marker>
      </defs>

      {agents.map((a, i) => {
        const x = i * (boxW + gap);
        return (
          <g key={a.id}>
            {i > 0 && (
              <line x1={x - gap + 6} y1="48" x2={x - 6} y2="48"
                    stroke={AXIS} strokeWidth="1.5" markerEnd="url(#hiw-arrow3)" opacity="0.8" />
            )}
            <rect x={x} y="14" width={boxW} height="68" rx="14"
                  className="fill-white stroke-slate-200 dark:fill-[#1f1f1f] dark:stroke-[#3a3a3a]" strokeWidth="1.5" />
            <text x={x + 16} y="38" className="fill-gray-900 dark:fill-white" fontSize="13" fontWeight="700">
              {a.t}
            </text>
            <text x={x + 16} y="56" className="fill-gray-500 dark:fill-[#A0A0A0]" fontSize="10.5">
              {a.d}
            </text>
            <text x={x + 16} y="72" className="fill-gray-400 dark:fill-[#777777]"
                  fontSize="9" fontFamily="ui-monospace, monospace">
              {a.id}
            </text>
            {a.adk && (
              <>
                <rect x={x + boxW - 46} y="22" width="34" height="15" rx="7.5" fill="#78D639" opacity="0.18" />
                <text x={x + boxW - 29} y="33" textAnchor="middle" fill="#5da328"
                      fontSize="8.5" fontWeight="700" fontFamily="ui-monospace, monospace">
                  ADK
                </text>
              </>
            )}
          </g>
        );
      })}

      <text x="0" y="108" className="fill-gray-400 dark:fill-[#777777]" fontSize="10">
        ADK = also runs on Google&apos;s Agent Development Kit behind a default-off flag, proven byte-identical by golden tests
      </text>
    </svg>
  );
}

/** Dashboard and storefront reading one shared state. Authored at 1120x200. */
function TwoScreenDiagram() {
  const W = 1120, H = 200;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[820px]" role="img"
         aria-label="Dashboard and demo storefront both read the same simulator state endpoint">
      <defs>
        <marker id="hiw-arrow4" viewBox="0 0 10 10" refX="9" refY="5"
                markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill={AXIS} />
        </marker>
      </defs>

      {/* centre: shared state */}
      <rect x={W / 2 - 130} y="70" width="260" height="62" rx="14"
            className="fill-white stroke-[#78D639] dark:fill-[#1f1f1f]" strokeWidth="2" />
      <text x={W / 2} y="96" textAnchor="middle" className="fill-gray-900 dark:fill-white"
            fontSize="12.5" fontWeight="700">
        Simulator state
      </text>
      <text x={W / 2} y="115" textAnchor="middle" className="fill-gray-500 dark:fill-[#A0A0A0]"
            fontSize="10.5" fontFamily="ui-monospace, monospace">
        /api/mock/state
      </text>

      {/* left: dashboard */}
      <rect x="30" y="52" width="300" height="98" rx="14"
            className="fill-white stroke-slate-200 dark:fill-[#1f1f1f] dark:stroke-[#3a3a3a]" strokeWidth="1.5" />
      <text x="52" y="82" className="fill-gray-900 dark:fill-white" fontSize="13" fontWeight="700">
        Operator dashboard
      </text>
      <text x="52" y="102" className="fill-gray-500 dark:fill-[#A0A0A0]" fontSize="10.5">
        The incident as numbers: KPIs, alerts,
      </text>
      <text x="52" y="118" className="fill-gray-500 dark:fill-[#A0A0A0]" fontSize="10.5">
        agent trace, audit ledger
      </text>
      <line x1="340" y1="101" x2={W / 2 - 140} y2="101"
            stroke={AXIS} strokeWidth="1.5" markerEnd="url(#hiw-arrow4)" />

      {/* right: storefront */}
      <rect x={W - 330} y="52" width="300" height="98" rx="14"
            className="fill-white stroke-slate-200 dark:fill-[#1f1f1f] dark:stroke-[#3a3a3a]" strokeWidth="1.5" />
      <text x={W - 308} y="82" className="fill-gray-900 dark:fill-white" fontSize="13" fontWeight="700">
        Demo storefront
      </text>
      <text x={W - 308} y="102" className="fill-gray-500 dark:fill-[#A0A0A0]" fontSize="10.5">
        The same incident as a shopper hits it:
      </text>
      <text x={W - 308} y="118" className="fill-gray-500 dark:fill-[#A0A0A0]" fontSize="10.5">
        checkout 500s, bot queue, duplicate pixel
      </text>
      <line x1={W / 2 + 140} y1="101" x2={W - 340} y2="101"
            stroke={AXIS} strokeWidth="1.5" markerEnd="url(#hiw-arrow4)" />

      <text x={W / 2} y="34" textAnchor="middle" className="fill-gray-400 dark:fill-[#777777]" fontSize="10.5">
        Inject once — both surfaces change within one poll. Neither is scripted.
      </text>
      <text x={W / 2} y="172" textAnchor="middle" className="fill-gray-400 dark:fill-[#777777]" fontSize="10.5">
        Because they read one source of truth, the two screens cannot tell different stories.
      </text>
    </svg>
  );
}
