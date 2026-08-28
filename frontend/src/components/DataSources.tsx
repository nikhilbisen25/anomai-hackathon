"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import { X, Database, Layers, AlertTriangle, ArrowRight } from "lucide-react";

/**
 * Data Sources explorer.
 *
 * Explains the four silos AnomAI unifies, what each one measures, and where
 * they disagree. Every number here is read from the live API -- nothing on this
 * screen is hardcoded copy.
 */

type Field = { name: string; type: string; description: string; unit?: string };
type Stat = { label: string; value: string };

type Channel = {
  key: string;
  label: string;
  icon: string;
  file: string;
  system_of_record: string;
  grain: string;
  summary: string;
  why_it_matters: string;
  detects: string[];
  fields: Field[];
  available: boolean;
  stats: { rows: number; window?: { from: string; to: string }; headline?: Stat[] };
};

type Normalized = {
  label: string;
  icon: string;
  file: string;
  summary: string;
  why_it_matters: string;
  mapping: Record<string, string>;
  fields: Field[];
  available: boolean;
  stats: { rows: number; by_channel?: Record<string, number>; null_spend_rows?: number };
};

type ForecastRow = {
  timestamp: string; campaign_id: string; metric: string;
  actual: number; forecast: number; lower_bound: number; upper_bound: number;
  anomaly_probability: number;
};
type Forecast = {
  backend: "local" | "bigquery";
  engine: string;
  metric: string;
  confidence: number;
  anomalies: ForecastRow[];
  total_anomalies: number;
  evaluated_points: number;
  note: string;
  bigquery_error?: string;
};

type Evidence = { channel: string; label: string; icon: string; signal: string; metric: string };
type Incident = {
  campaign_id: string;
  window: string;
  channel_count: number;
  channels: string[];
  evidence: Evidence[];
};

const fetcher = (url: string) => fetch(url).then((r) => r.json());

const CARD =
  "rounded-2xl border border-gray-200 dark:border-[#262626] bg-white dark:bg-[#0F0F0F]";
const MUTED = "text-gray-500 dark:text-[#888888]";
const LABEL =
  "font-mono text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#666666]";

export default function DataSources() {
  const { data: catalog } = useSWR<{ channels: Channel[]; normalized: Normalized }>(
    "/api/channels",
    fetcher
  );
  const { data: incidents } = useSWR<{
    incidents: Incident[];
    total_correlated: number;
    single_channel_alerts: number;
    explanation: string;
    note?: string;
  }>("/api/cross_channel_incidents", fetcher);

  const { data: forecast } = useSWR<Forecast>("/api/forecast_anomalies", fetcher);

  const [openKey, setOpenKey] = useState<string | null>(null);
  const [detail, setDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  useEffect(() => {
    if (!openKey || openKey === "__normalized__") return;
    let cancelled = false;
    setLoadingDetail(true);
    fetch(`/api/channels/${openKey}?sample=6`)
      .then((r) => r.json())
      .then((d) => !cancelled && setDetail(d))
      .catch(() => !cancelled && setDetail(null))
      .finally(() => !cancelled && setLoadingDetail(false));
    return () => {
      cancelled = true;
    };
  }, [openKey]);

  // Close on Escape, the way a dialog should behave.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpenKey(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const scope = (catalog as any)?.scope as { campaigns: string[]; is_admin: boolean } | undefined;
  const channels = catalog?.channels ?? [];
  const normalized = catalog?.normalized;
  const openChannel = channels.find((c) => c.key === openKey) ?? null;

  return (
    <div className="space-y-6">
      {/* WHY THIS SCREEN EXISTS */}
      <div className={`${CARD} p-5`}>
        <div className="flex items-start gap-3">
          <div className="mt-0.5 rounded-xl bg-blue-500/10 p-2">
            <Database className="h-4 w-4 text-blue-500" />
          </div>
          <div className="min-w-0">
            <h2 className="text-base font-bold text-gray-900 dark:text-white">
              Four silos, one model
            </h2>
            {scope && (
              <div className="mt-1.5 inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-2.5 py-1 dark:border-[#262626] dark:bg-[#141414]">
                <span className={`h-1.5 w-1.5 rounded-full ${scope.is_admin ? "bg-blue-500" : "bg-amber-500"}`} />
                <span className="font-mono text-[10px] uppercase tracking-wide text-gray-600 dark:text-[#999]">
                  {scope.is_admin
                    ? `All brands · ${scope.campaigns.length} campaigns`
                    : `Your scope · ${scope.campaigns.length} campaigns (${scope.campaigns.join(", ")})`}
                </span>
              </div>
            )}
            <p className={`mt-2 max-w-3xl text-sm leading-relaxed ${MUTED}`}>
              Marketing data does not arrive in one shape. Paid media has spend and CPA. Social has
              sentiment but no spend at all. CRM has pipeline stages and no clicks. Web analytics has
              errors and sessions but no money. Reconciling those four is the work this product
              replaces &mdash; click any source to see exactly what it holds.
            </p>
          </div>
        </div>
      </div>

      {/* CHANNEL CARDS */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {channels.map((c) => (
          <button
            key={c.key}
            onClick={() => setOpenKey(c.key)}
            className={`${CARD} group p-4 text-left transition hover:border-blue-500/50 hover:shadow-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500`}
          >
            <div className="flex items-start justify-between gap-2">
              <span className="text-2xl leading-none">{c.icon}</span>
              <span
                className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                  c.available
                    ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                    : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
                }`}
              >
                {c.available ? `${c.stats.rows.toLocaleString()} rows` : "not generated"}
              </span>
            </div>
            <h3 className="mt-3 text-sm font-bold text-gray-900 dark:text-white">{c.label}</h3>
            <p className={`mt-1 line-clamp-3 text-xs leading-relaxed ${MUTED}`}>{c.summary}</p>

            {c.stats.headline && (
              <div className="mt-3 space-y-1 border-t border-gray-100 pt-3 dark:border-[#1c1c1c]">
                {c.stats.headline.map((h) => (
                  <div key={h.label} className="flex items-center justify-between gap-2">
                    <span className={LABEL}>{h.label}</span>
                    <span className="font-mono text-xs font-semibold text-gray-900 dark:text-white">
                      {h.value}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <div className="mt-3 flex items-center gap-1 text-[11px] font-semibold text-blue-600 opacity-0 transition group-hover:opacity-100 dark:text-blue-400">
              Explain this dataset <ArrowRight className="h-3 w-3" />
            </div>
          </button>
        ))}
      </div>

      {/* CONFORMED MODEL */}
      {normalized && (
        <button
          onClick={() => setOpenKey("__normalized__")}
          className={`${CARD} w-full p-5 text-left transition hover:border-blue-500/50 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500`}
        >
          <div className="flex flex-wrap items-center gap-3">
            <Layers className="h-4 w-4 text-blue-500" />
            <h3 className="text-sm font-bold text-gray-900 dark:text-white">{normalized.label}</h3>
            <span className="rounded-full bg-blue-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-blue-600 dark:text-blue-400">
              {normalized.stats.rows.toLocaleString()} conformed rows
            </span>
            {typeof normalized.stats.null_spend_rows === "number" && (
              <span className={`font-mono text-[10px] ${MUTED}`}>
                {normalized.stats.null_spend_rows.toLocaleString()} rows carry no spend &mdash; kept null, not guessed
              </span>
            )}
          </div>
          <p className={`mt-2 max-w-3xl text-xs leading-relaxed ${MUTED}`}>{normalized.summary}</p>
        </button>
      )}

      {/* FORECAST DETECTION */}
      {forecast && (
        <div className={`${CARD} p-5`}>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <h2 className="text-base font-bold text-gray-900 dark:text-white">
                Forecast anomaly detection
              </h2>
              <p className={`mt-1 max-w-3xl text-sm leading-relaxed ${MUTED}`}>
                Each campaign&rsquo;s {forecast.metric === "cvr" ? "conversion rate" : forecast.metric} is
                compared against a seasonal forecast. Points outside the prediction interval at{" "}
                {(forecast.confidence * 100).toFixed(0)}% confidence are flagged &mdash;{" "}
                <strong>{forecast.total_anomalies}</strong> of {forecast.evaluated_points.toLocaleString()} points.
              </p>
            </div>
            <span
              title={forecast.note}
              className={`shrink-0 rounded-full px-2.5 py-1 font-mono text-[10px] font-semibold uppercase tracking-wide ${
                forecast.backend === "bigquery"
                  ? "bg-blue-500/10 text-blue-600 dark:text-blue-400"
                  : "bg-amber-500/10 text-amber-600 dark:text-amber-400"
              }`}
            >
              {forecast.backend === "bigquery" ? "BigQuery ML ARIMA_PLUS" : "Local forecast"}
            </span>
          </div>

          {forecast.backend === "local" && (
            <p className={`mt-2 text-[11px] leading-snug ${MUTED}`}>
              Running in-process because no BigQuery credentials are configured. This is not
              BigQuery ML &mdash; set <code>FORECAST_BACKEND=bigquery</code> with GCP credentials to
              run the real ARIMA_PLUS pipeline over the same contract.
              {forecast.bigquery_error ? ` BigQuery was tried and failed: ${forecast.bigquery_error}` : ""}
            </p>
          )}

          <div className="mt-4 overflow-x-auto rounded-xl border border-gray-200 dark:border-[#262626]">
            <table className="w-full min-w-[620px] text-left">
              <thead className="bg-gray-50 dark:bg-[#141414]">
                <tr>
                  {["Campaign", "When", "Actual", "Forecast", "Expected range", "Confidence"].map((h) => (
                    <th key={h} className={`px-3 py-2 ${LABEL}`}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {forecast.anomalies.slice(0, 8).map((a, i) => (
                  <tr key={`${a.campaign_id}-${a.timestamp}-${i}`} className="border-t border-gray-100 dark:border-[#1c1c1c]">
                    <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] font-semibold text-gray-900 dark:text-white">{a.campaign_id}</td>
                    <td className={`whitespace-nowrap px-3 py-2 font-mono text-[11px] ${MUTED}`}>{a.timestamp}</td>
                    <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] font-semibold text-rose-600 dark:text-rose-400">{a.actual.toFixed(4)}</td>
                    <td className={`whitespace-nowrap px-3 py-2 font-mono text-[11px] ${MUTED}`}>{a.forecast.toFixed(4)}</td>
                    <td className={`whitespace-nowrap px-3 py-2 font-mono text-[11px] ${MUTED}`}>
                      {a.lower_bound.toFixed(4)} &ndash; {a.upper_bound.toFixed(4)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] text-gray-900 dark:text-white">
                      {(a.anomaly_probability * 100).toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CROSS-CHANNEL INCIDENTS */}
      <div className={`${CARD} p-5`}>
        <div className="flex items-start gap-3">
          <div className="mt-0.5 rounded-xl bg-rose-500/10 p-2">
            <AlertTriangle className="h-4 w-4 text-rose-500" />
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="text-base font-bold text-gray-900 dark:text-white">
              Where the silos agree something is wrong
            </h2>
            <p className={`mt-1 max-w-3xl text-sm leading-relaxed ${MUTED}`}>
              {incidents?.explanation ??
                incidents?.note ??
                "Correlating each channel's own distress signal on campaign and hour…"}
            </p>

            <div className="mt-4 space-y-3">
              {(incidents?.incidents ?? []).slice(0, 6).map((inc) => (
                <div
                  key={`${inc.campaign_id}-${inc.window}`}
                  className="rounded-xl border border-gray-200 bg-gray-50 p-3.5 dark:border-[#262626] dark:bg-[#141414]"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-gray-900 dark:text-white">
                      {inc.campaign_id}
                    </span>
                    <span className={`font-mono text-[11px] ${MUTED}`}>{inc.window}</span>
                    <span className="rounded-full bg-rose-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-rose-600 dark:text-rose-400">
                      {inc.channel_count} silos agree
                    </span>
                  </div>
                  <div className="mt-2.5 grid gap-2 sm:grid-cols-3">
                    {inc.evidence.map((e) => (
                      <div key={e.channel} className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span>{e.icon}</span>
                          <span className="truncate text-[11px] font-semibold text-gray-900 dark:text-white">
                            {e.label}
                          </span>
                        </div>
                        <p className={`mt-0.5 text-[11px] leading-snug ${MUTED}`}>{e.signal}</p>
                        <p className="mt-0.5 font-mono text-[10px] text-gray-400 dark:text-[#666]">
                          {e.metric}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
              {incidents && incidents.incidents.length === 0 && (
                <p className={`text-xs ${MUTED}`}>No multi-silo incidents in the current dataset.</p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* EXPLAINER MODAL */}
      {openKey && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-0 backdrop-blur-sm sm:items-center sm:p-6"
          onClick={() => setOpenKey(null)}
          role="dialog"
          aria-modal="true"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="max-h-[88vh] w-full max-w-3xl overflow-y-auto rounded-t-2xl border border-gray-200 bg-white p-6 shadow-2xl dark:border-[#262626] dark:bg-[#0F0F0F] sm:rounded-2xl"
          >
            {openKey === "__normalized__" && normalized ? (
              <>
                <ModalHeader
                  icon={normalized.icon}
                  title={normalized.label}
                  subtitle={normalized.file}
                  onClose={() => setOpenKey(null)}
                />
                <p className="mt-3 text-sm leading-relaxed text-gray-700 dark:text-[#C0C0C0]">
                  {normalized.summary}
                </p>
                <Section title="Why it is shaped this way">
                  <p className={`text-sm leading-relaxed ${MUTED}`}>{normalized.why_it_matters}</p>
                </Section>
                <Section title="How each silo maps in">
                  <div className="space-y-2">
                    {Object.entries(normalized.mapping).map(([k, v]) => (
                      <div key={k} className="rounded-lg bg-gray-50 p-2.5 dark:bg-[#141414]">
                        <div className="font-mono text-[10px] font-bold uppercase text-blue-600 dark:text-blue-400">
                          {k}
                        </div>
                        <div className={`mt-0.5 font-mono text-[11px] ${MUTED}`}>{v}</div>
                      </div>
                    ))}
                  </div>
                </Section>
                <SchemaTable fields={normalized.fields} />
              </>
            ) : openChannel ? (
              <>
                <ModalHeader
                  icon={openChannel.icon}
                  title={openChannel.label}
                  subtitle={`${openChannel.file} · ${openChannel.grain}`}
                  onClose={() => setOpenKey(null)}
                />
                <p className="mt-3 text-sm leading-relaxed text-gray-700 dark:text-[#C0C0C0]">
                  {openChannel.summary}
                </p>

                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <Info label="System of record" value={openChannel.system_of_record} />
                  <Info label="Row grain" value={openChannel.grain} />
                </div>

                <Section title="Why this channel matters">
                  <p className={`text-sm leading-relaxed ${MUTED}`}>{openChannel.why_it_matters}</p>
                </Section>

                <Section title="What it lets the engine detect">
                  <ul className="space-y-1.5">
                    {openChannel.detects.map((d) => (
                      <li key={d} className={`flex gap-2 text-sm ${MUTED}`}>
                        <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-blue-500" />
                        {d}
                      </li>
                    ))}
                  </ul>
                </Section>

                <SchemaTable fields={openChannel.fields} />

                <Section title="Live sample rows">
                  {loadingDetail && <p className={`text-xs ${MUTED}`}>Loading&hellip;</p>}
                  {!loadingDetail && detail?.sample_rows?.length > 0 && (
                    <div className="overflow-x-auto rounded-xl border border-gray-200 dark:border-[#262626]">
                      <table className="w-full min-w-[640px] text-left">
                        <thead className="bg-gray-50 dark:bg-[#141414]">
                          <tr>
                            {detail.columns.slice(0, 8).map((c: string) => (
                              <th key={c} className={`px-2.5 py-2 ${LABEL}`}>
                                {c}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {detail.sample_rows.map((row: any, i: number) => (
                            <tr key={i} className="border-t border-gray-100 dark:border-[#1c1c1c]">
                              {detail.columns.slice(0, 8).map((c: string) => (
                                <td
                                  key={c}
                                  className="whitespace-nowrap px-2.5 py-1.5 font-mono text-[11px] text-gray-700 dark:text-[#C0C0C0]"
                                >
                                  {String(row[c])}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </Section>
              </>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}

function ModalHeader({
  icon,
  title,
  subtitle,
  onClose,
}: {
  icon: string;
  title: string;
  subtitle: string;
  onClose: () => void;
}) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="flex items-center gap-3">
        <span className="text-3xl leading-none">{icon}</span>
        <div>
          <h3 className="text-lg font-bold text-gray-900 dark:text-white">{title}</h3>
          <p className="font-mono text-[11px] text-gray-400 dark:text-[#666]">{subtitle}</p>
        </div>
      </div>
      <button
        onClick={onClose}
        aria-label="Close"
        className="rounded-lg p-1.5 text-gray-400 transition hover:bg-gray-100 hover:text-gray-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:hover:bg-[#1c1c1c] dark:hover:text-white"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mt-5">
      <div className="mb-2 font-mono text-[10px] font-bold uppercase tracking-wider text-gray-400 dark:text-[#666]">
        {title}
      </div>
      {children}
    </div>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-gray-50 p-3 dark:bg-[#141414]">
      <div className="font-mono text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#666]">
        {label}
      </div>
      <div className="mt-0.5 text-xs font-semibold text-gray-900 dark:text-white">{value}</div>
    </div>
  );
}

function SchemaTable({ fields }: { fields: Field[] }) {
  return (
    <Section title={`Schema · ${fields.length} fields`}>
      <div className="overflow-x-auto rounded-xl border border-gray-200 dark:border-[#262626]">
        <table className="w-full min-w-[560px] text-left">
          <thead className="bg-gray-50 dark:bg-[#141414]">
            <tr>
              <th className="px-3 py-2 font-mono text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#666]">
                Field
              </th>
              <th className="px-3 py-2 font-mono text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#666]">
                Type
              </th>
              <th className="px-3 py-2 font-mono text-[10px] uppercase tracking-wider text-gray-400 dark:text-[#666]">
                Meaning
              </th>
            </tr>
          </thead>
          <tbody>
            {fields.map((f) => (
              <tr key={f.name} className="border-t border-gray-100 dark:border-[#1c1c1c]">
                <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] font-semibold text-gray-900 dark:text-white">
                  {f.name}
                </td>
                <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] text-blue-600 dark:text-blue-400">
                  {f.type}
                  {f.unit ? ` · ${f.unit}` : ""}
                </td>
                <td className="px-3 py-2 text-[11px] leading-snug text-gray-600 dark:text-[#999]">
                  {f.description}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  );
}
