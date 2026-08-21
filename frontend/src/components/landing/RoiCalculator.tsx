"use client";

import { useState } from "react";
import Link from "next/link";
import { DollarSign, Zap, ArrowRight, Sparkles, ShieldCheck, Clock } from "lucide-react";

export function LandingRoiCalculator() {
  const [monthlySpend, setMonthlySpend] = useState(250000);

  // Industry telemetry benchmarks (11.5% average loss to checkout 500s, click fraud, and CPA spikes)
  const estimatedWasteRatio = 0.115;
  const rescuedAnnualCapital = monthlySpend * estimatedWasteRatio * 12;
  const hoursSavedPerYear = 4.2 * 52 * 4; // 4 incidents/mo * 4.2h baseline MTTR

  return (
    <section id="calculator" className="py-24 px-4 sm:px-8 bg-[#0D0D0D] relative overflow-hidden text-white">
      
      <div className="max-w-5xl mx-auto space-y-16 relative z-10">
        
        {/* HEADER */}
        <div className="text-center space-y-4 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
            <Sparkles size={14} /> Capital Preservation Modeling
          </div>
          <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight">
            Calculate Your Protected Ad Capital
          </h2>
          <p className="text-sm sm:text-base text-gray-400">
            See how much wasted budget AnomalyAI rescues annually from silent payment gateway outages, bot proxy traffic, and runaway bidding loops.
          </p>
        </div>

        {/* CALCULATOR CARD */}
        <div className="bg-[#141414] rounded-3xl border border-[#2e2e2e] p-8 sm:p-12 shadow-2xl space-y-8">
          
          {/* SLIDER INPUT */}
          <div className="space-y-4">
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
              <label className="text-sm font-bold text-gray-300 uppercase tracking-wider font-mono">
                Monthly Monitored Marketing Spend:
              </label>
              <span className="text-3xl font-black text-[#78D639] font-mono bg-black/50 px-4 py-1.5 rounded-2xl border border-[#333333]">
                ${monthlySpend.toLocaleString()} / mo
              </span>
            </div>

            <input
              type="range"
              min="25000"
              max="2000000"
              step="25000"
              value={monthlySpend}
              onChange={(e) => setMonthlySpend(parseInt(e.target.value))}
              className="w-full accent-[#78D639] h-2.5 bg-[#222222] rounded-lg cursor-pointer"
            />

            <div className="flex justify-between text-[11px] text-gray-500 font-mono">
              <span>$25k / mo (Growth Tier)</span>
              <span>$500k / mo (Mid-Market)</span>
              <span>$2,000,000 / mo (Global Enterprise)</span>
            </div>
          </div>

          {/* RESULTS 3-COLUMN METRICS */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 pt-4 border-t border-[#222222]">
            
            <div className="p-5 bg-[#181818] rounded-2xl border border-[#2b2b2b] space-y-1 text-left">
              <div className="text-xs font-mono text-gray-400">ESTIMATED RESCUED CAPITAL / YR</div>
              <div className="text-3xl font-black text-[#78D639] font-mono">
                +${Math.round(rescuedAnnualCapital).toLocaleString()}
              </div>
              <div className="text-[10px] text-gray-500 font-mono mt-1">Based on 11.5% verified failure rate</div>
            </div>

            <div className="p-5 bg-[#181818] rounded-2xl border border-[#2b2b2b] space-y-1 text-left">
              <div className="text-xs font-mono text-gray-400">INCIDENT MTTR REDUCTION</div>
              <div className="text-3xl font-black text-white font-mono">
                1.4s <span className="text-xs text-gray-500 font-normal">vs 4.2h baseline</span>
              </div>
              <div className="text-[10px] text-emerald-400 font-mono mt-1">99.9% faster resolution</div>
            </div>

            <div className="p-5 bg-[#181818] rounded-2xl border border-[#2b2b2b] space-y-1 text-left">
              <div className="text-xs font-mono text-gray-400">ON-CALL SECOPS TIME SAVED</div>
              <div className="text-3xl font-black text-blue-400 font-mono">
                {Math.round(hoursSavedPerYear)} Hours / yr
              </div>
              <div className="text-[10px] text-gray-500 font-mono mt-1">Zero manual log triage</div>
            </div>

          </div>

          {/* CTA */}
          <div className="pt-4 flex flex-col sm:flex-row items-center justify-between gap-4 bg-gradient-to-r from-[#78D639]/10 to-[#F5DF4D]/10 p-6 rounded-2xl border border-[#78D639]/30">
            <div>
              <div className="font-bold text-white text-base">Protect Your Campaign Spend in Real Time</div>
              <div className="text-xs text-gray-400">Test with our pre-loaded Nike, Apple, and Samsung datasets.</div>
            </div>
            <Link
              href="/login"
              className="px-6 py-3 bg-[#78D639] text-black font-extrabold text-xs rounded-xl hover:bg-[#65A30D] transition-all shadow-md shadow-[#78D639]/20 whitespace-nowrap flex items-center gap-1.5"
            >
              <span>Get Started Now</span>
              <ArrowRight size={14} />
            </Link>
          </div>

        </div>

      </div>
    </section>
  );
}
