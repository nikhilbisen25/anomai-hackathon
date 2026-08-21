"use client";

import { Check, X, Sparkles, ShieldCheck } from "lucide-react";

export function LandingComparisonTable() {
  const rows = [
    {
      feature: "Analytical Query Latency",
      anomalyAi: "0.3ms (In-Memory DuckDB)",
      traditional: "30s - 2min (Cloud Warehouses)",
      manual: "Hours (Manual CSV Exports)",
    },
    {
      feature: "Outage & Spikes MTTR",
      anomalyAi: "1.4s (Autonomous Policy Dispatch)",
      traditional: "4.2 Hours (Slack Alert Fatigue)",
      manual: "Days Later (After Billing Invoice)",
    },
    {
      feature: "Zero-Waste AI Architecture",
      anomalyAi: "✅ 95% Free Inliers / 5% AI Diagnostics",
      traditional: "❌ 100% LLM Token Cloud Waste",
      manual: "❌ No Machine Learning",
    },
    {
      feature: "Remediation Action Execution",
      anomalyAi: "✅ Automated Google/Meta API v16 Pauses",
      traditional: "⚠️ Passive Webhook Alerts Only",
      manual: "❌ Manual Ad Account Logins",
    },
    {
      feature: "Compliance & FinOps Governance",
      anomalyAi: "✅ SHA-256 Cryptographic Nonces",
      traditional: "⚠️ Unstructured Log Dumps",
      manual: "❌ Excel Spreadsheets",
    },
    {
      feature: "Human-in-the-Loop Burn Floor",
      anomalyAi: "✅ Configurable ($500/hr threshold)",
      traditional: "❌ Rigid Global Rules",
      manual: "❌ Uncontrolled Overspend",
    },
  ];

  return (
    <section id="comparison" className="py-24 px-4 sm:px-8 bg-[#0A0A0A] relative overflow-hidden text-white">
      
      <div className="max-w-6xl mx-auto space-y-16 relative z-10">
        
        {/* HEADER */}
        <div className="text-center space-y-4 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
            <Sparkles size={14} /> Competitive Benchmark
          </div>
          <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight">
            Why Enterprise SecOps & FinOps Choose{" "}
            <span className="bg-gradient-to-r from-[#78D639] to-[#F5DF4D] bg-clip-text text-transparent">
              AnomalyAI
            </span>
          </h2>
          <p className="text-sm sm:text-base text-gray-400">
            See how our multi-agent architecture outperforms traditional static alert systems and legacy manual workflows.
          </p>
        </div>

        {/* COMPARISON TABLE */}
        <div className="bg-[#141414] rounded-3xl border border-[#2e2e2e] overflow-hidden shadow-2xl">
          
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead className="bg-[#181818] border-b border-[#2b2b2b] text-[11px] font-mono uppercase text-gray-400">
                <tr>
                  <th className="p-6 font-bold">Capability & SLA</th>
                  <th className="p-6 font-black text-[#78D639] bg-[#78D639]/10 border-x border-[#78D639]/20">
                    ⚡ AnomalyAI Platform
                  </th>
                  <th className="p-6 font-bold">Traditional Alert Tools</th>
                  <th className="p-6 font-bold">Manual Spreadsheets</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#222222]">
                {rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-[#181818]/50 transition-colors font-sans">
                    <td className="p-6 font-bold text-white">{row.feature}</td>
                    <td className="p-6 font-bold text-[#78D639] bg-[#78D639]/5 border-x border-[#78D639]/20">
                      {row.anomalyAi}
                    </td>
                    <td className="p-6 text-gray-400">{row.traditional}</td>
                    <td className="p-6 text-gray-500">{row.manual}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

        </div>

      </div>
    </section>
  );
}
