"use client";

import { motion } from "framer-motion";
import { Database, Cpu, Search, Zap, ShieldCheck, Sparkles, ArrowRight } from "lucide-react";

export function LandingHowItWorks() {
  const steps = [
    {
      num: "01",
      title: "Telemetry Ingestion & Aggregation",
      agent: "Agent 01 (TelemetryIngestionAgent)",
      icon: Database,
      color: "from-blue-500/20 to-blue-500/5 text-blue-400 border-blue-500/30",
      desc: "Ingest four distinct silos — paid media, social, CRM and web analytics — through Pub/Sub into BigQuery, with DuckDB serving the interactive SQL console. Each silo keeps its own schema; the conformer maps them onto one model."
    },
    {
      num: "02",
      title: "Statistical Outlier Isolation",
      agent: "Agent 02 (AnomalyDetectionAgent)",
      icon: Search,
      color: "from-purple-500/20 to-purple-500/5 text-purple-400 border-purple-500/30",
      desc: "Scikit-Learn Isolation Forest fits multi-variate feature dimensions (Spend, Clicks, CPA, Bounce Rate). 95% clean traffic passes without LLM overhead."
    },
    {
      num: "03",
      title: "AI Root Cause Diagnosis",
      agent: "Agent 03 (RootCauseDiagnosticsAgent)",
      icon: Cpu,
      color: "from-amber-500/20 to-amber-500/5 text-amber-400 border-amber-500/30",
      desc: "Gemini 1.5 analyzes flagged outlier spikes, cross-referencing HTTP response codes, bot subnet ASNs, and bidding algorithms to pinpoint the root failure."
    },
    {
      num: "04",
      title: "Autonomous Remediation & Audit",
      agent: "Agent 04 & 05 (Remediation & Governance)",
      icon: ShieldCheck,
      color: "from-[#78D639]/20 to-[#78D639]/5 text-[#78D639] border-[#78D639]/30",
      desc: "Dispatches API commands to pause broken ad groups, quarantine bad IPs, or enforce bid caps. Every intervention is locked in a SHA-256 non-repudiable audit ledger."
    }
  ];

  return (
    <section id="how-it-works" className="py-24 px-4 sm:px-8 bg-[#0A0A0A] relative overflow-hidden text-white">
      
      <div className="max-w-6xl mx-auto space-y-16 relative z-10">
        
        {/* HEADER */}
        <div className="text-center space-y-4 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
            <Sparkles size={14} /> End-to-End Autonomous Flow
          </div>
          <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight">
            How AnomalyAI Resolves Spikes in{" "}
            <span className="bg-gradient-to-r from-[#78D639] to-[#F5DF4D] bg-clip-text text-transparent">
              1.4 Seconds Flat
            </span>
          </h2>
          <p className="text-sm sm:text-base text-gray-400">
            From raw telemetry stream tick to cryptographically sealed policy enforcement in 4 automated stages.
          </p>
        </div>

        {/* 4-STEP GRID */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {steps.map((step, idx) => (
            <motion.div
              key={step.num}
              initial={{ opacity: 0, y: 25 }}
              whileInView={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.12 }}
              viewport={{ once: true }}
              className="bg-[#141414] rounded-3xl border border-[#2b2b2b] p-6 shadow-xl flex flex-col justify-between space-y-6 relative group hover:border-[#78D639]/50 transition-all"
            >
              <div className="space-y-4">
                <div className="flex justify-between items-center">
                  <div className={`w-12 h-12 rounded-2xl bg-gradient-to-b ${step.color} border flex items-center justify-center`}>
                    <step.icon size={22} />
                  </div>
                  <span className="text-3xl font-black text-gray-700 font-mono">{step.num}</span>
                </div>

                <div className="space-y-1.5">
                  <span className="text-[10px] font-mono text-gray-400 block truncate">{step.agent}</span>
                  <h3 className="text-base font-bold text-white group-hover:text-[#78D639] transition-colors">{step.title}</h3>
                  <p className="text-xs text-gray-400 leading-relaxed">{step.desc}</p>
                </div>
              </div>

              <div className="pt-3 border-t border-[#222222] flex items-center gap-1 text-[11px] font-mono text-[#78D639] font-bold">
                <span>Stage {step.num} Verified</span>
                <ArrowRight size={12} />
              </div>
            </motion.div>
          ))}
        </div>

      </div>
    </section>
  );
}
