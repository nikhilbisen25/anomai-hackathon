"use client";

import { motion } from "framer-motion";
import { 
  Database, ShieldCheck, Zap, Sliders, Lock, 
  Terminal, Sparkles, CheckCircle2, ArrowUpRight, BarChart3
} from "lucide-react";

export function LandingBentoGrid() {
  return (
    <section id="features" className="py-24 px-4 sm:px-8 bg-[#0D0D0D] relative overflow-hidden text-white">
      
      <div className="max-w-6xl mx-auto space-y-16 relative z-10">
        
        {/* HEADER */}
        <div className="text-center space-y-4 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
            <Sparkles size={14} /> Core Architectural Pillars
          </div>
          <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight">
            Engineered for Massive Scale &{" "}
            <span className="bg-gradient-to-r from-[#78D639] to-[#F5DF4D] bg-clip-text text-transparent">
              Zero Cloud Billing Spikes
            </span>
          </h2>
          <p className="text-sm sm:text-base text-gray-400">
            Four foundational innovations engineered to protect enterprise marketing budgets with speed, security, and cryptographic governance.
          </p>
        </div>

        {/* BENTO GRID (4 CARDS) */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
          
          {/* CARD 1: SUB-MILLISECOND DUCKDB SQL (SPAN 7 COLS) */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="md:col-span-7 bg-[#141414] rounded-3xl border border-[#2a2a2a] p-8 shadow-xl relative overflow-hidden flex flex-col justify-between group hover:border-[#78D639]/40 transition-all"
          >
            <div className="space-y-4 z-10">
              <div className="w-12 h-12 rounded-2xl bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 flex items-center justify-center">
                <Database size={24} />
              </div>
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <h3 className="text-xl font-bold text-white">Sub-Millisecond DuckDB Analytics</h3>
                  <span className="text-[10px] font-mono font-bold bg-[#78D639] text-black px-2 py-0.5 rounded-full">0.3ms</span>
                </div>
                <p className="text-xs text-gray-400 leading-relaxed">
                  Query 50,000 live telemetry rows in-memory without spinning up costly external data warehouses.
                </p>
              </div>
            </div>

            {/* EMBEDDED CODE FRAME PREVIEW */}
            <div className="mt-6 bg-[#0A0A0A] rounded-2xl p-4 border border-[#222222] font-mono text-xs space-y-2">
              <div className="flex items-center justify-between text-gray-500 text-[10px] pb-2 border-b border-[#1c1c1c]">
                <span>DUCKDB SQL WORKBENCH</span>
                <span className="text-[#78D639]">QUERY TIME: 0.31ms</span>
              </div>
              <div className="text-gray-300 text-[11px]">
                <span className="text-purple-400">SELECT</span> campaign_id, spend, cpa_$ <br />
                <span className="text-purple-400">FROM</span> &apos;client_nike.csv&apos; <br />
                <span className="text-purple-400">WHERE</span> bounce_rate &gt; 0.95 <span className="text-purple-400">AND</span> clicks &gt; 1000;
              </div>
            </div>
          </motion.div>

          {/* CARD 2: CONDITIONAL BRANCHING (SPAN 5 COLS) */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            viewport={{ once: true }}
            className="md:col-span-5 bg-[#141414] rounded-3xl border border-[#2a2a2a] p-8 shadow-xl flex flex-col justify-between group hover:border-[#78D639]/40 transition-all"
          >
            <div className="space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-blue-500/15 text-blue-400 border border-blue-500/30 flex items-center justify-center">
                <Zap size={24} />
              </div>
              <div className="space-y-1">
                <h3 className="text-xl font-bold text-white">Zero-Waste Conditional Branching</h3>
                <p className="text-xs text-gray-400 leading-relaxed">
                  95% of normal telemetry passes locally through Isolation Forest trees. Zero LLM API calls are wasted on healthy traffic.
                </p>
              </div>
            </div>

            <div className="mt-6 p-4 bg-[#0A0A0A] rounded-2xl border border-[#222222] space-y-2 font-mono text-xs">
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-gray-400">Normal Baseline Traffic</span>
                <span className="text-emerald-400 font-bold">95% (0 GCP Cost)</span>
              </div>
              <div className="w-full h-2 bg-[#222222] rounded-full overflow-hidden">
                <div className="w-[95%] h-full bg-[#78D639]" />
              </div>
              <div className="flex justify-between items-center text-[10px] text-gray-500 pt-1">
                <span>Flagged Outliers</span>
                <span className="text-amber-400 font-bold">5% (Deep AI Diagnosis)</span>
              </div>
            </div>
          </motion.div>

          {/* CARD 3: HITL SAFE AUTOPILOT (SPAN 5 COLS) */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            viewport={{ once: true }}
            className="md:col-span-5 bg-[#141414] rounded-3xl border border-[#2a2a2a] p-8 shadow-xl flex flex-col justify-between group hover:border-[#78D639]/40 transition-all"
          >
            <div className="space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-amber-500/15 text-amber-400 border border-amber-500/30 flex items-center justify-center">
                <Sliders size={24} />
              </div>
              <div className="space-y-1">
                <h3 className="text-xl font-bold text-white">Human-in-the-Loop Guardrails</h3>
                <p className="text-xs text-gray-400 leading-relaxed">
                  Configurable hourly burn rate floors (&gt;$500/hr). Routine leaks auto-mitigate instantly; critical budget overrides stage in the HITL triage queue.
                </p>
              </div>
            </div>

            <div className="mt-6 p-4 bg-[#0A0A0A] rounded-2xl border border-[#222222] space-y-2">
              <div className="flex justify-between items-center text-xs font-mono">
                <span className="text-gray-400">Escalation Floor:</span>
                <span className="text-[#78D639] font-bold">&gt;$500.00 / hr</span>
              </div>
              <div className="flex items-center gap-2 text-[10px] text-emerald-400 font-mono">
                <CheckCircle2 size={12} /> 1-Click Fast Approval Modal Enabled
              </div>
            </div>
          </motion.div>

          {/* CARD 4: CRYPTOGRAPHIC AUDIT TRAIL (SPAN 7 COLS) */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            viewport={{ once: true }}
            className="md:col-span-7 bg-[#141414] rounded-3xl border border-[#2a2a2a] p-8 shadow-xl flex flex-col justify-between group hover:border-[#78D639]/40 transition-all"
          >
            <div className="space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 flex items-center justify-center">
                <ShieldCheck size={24} />
              </div>
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <h3 className="text-xl font-bold text-white">SOC2 Cryptographic Nonce Ledger</h3>
                  <span className="text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-400 px-2 py-0.5 rounded-full border border-emerald-500/30">
                    Non-Repudiable
                  </span>
                </div>
                <p className="text-xs text-gray-400 leading-relaxed">
                  Every auto-pause, bid reduction, and WAF IP block is signed with a 64-character SHA-256 hash. 100% auditable for enterprise FinOps.
                </p>
              </div>
            </div>

            <div className="mt-6 p-4 bg-[#0A0A0A] rounded-2xl border border-[#222222] font-mono text-[11px] space-y-1.5 text-gray-300">
              <div className="text-gray-500 text-[10px]">LATEST VERIFIED RECORD:</div>
              <div className="text-[#78D639] font-bold truncate">
                sha256:7f3a91ce8b29d47a10fbc892305a411082c918341b590e8a716c21e0b19284fa
              </div>
              <div className="text-gray-400 text-[10px]">
                Actor: Agent_04_Remediation • Action: Pause CMP_0002 (+$12.6k Saved)
              </div>
            </div>
          </motion.div>

        </div>

      </div>
    </section>
  );
}
