"use client";

import Link from "next/link";
import { Zap, ArrowRight, ShieldCheck, Sparkles } from "lucide-react";

export function LandingCta() {
  return (
    <section className="py-28 px-4 sm:px-8 bg-[#0A0A0A] relative overflow-hidden">
      
      {/* GLOWING ACCENT */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[850px] h-[550px] bg-gradient-to-r from-[#78D639]/15 via-[#F5DF4D]/10 to-transparent rounded-full blur-[190px] pointer-events-none" />

      <div className="max-w-5xl mx-auto bg-gradient-to-b from-[#1c1c1c] to-[#121212] rounded-3xl border border-[#333333] p-8 sm:p-14 text-center space-y-8 relative z-10 shadow-2xl">
        
        <div className="inline-flex items-center gap-2 px-5 py-2 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
          <Sparkles size={14} /> Ready to Protect Enterprise Marketing Budgets?
        </div>

        <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight max-w-2xl mx-auto leading-tight">
          Start Protecting Your Ad Spend in Under{" "}
          <span className="bg-gradient-to-r from-[#78D639] to-[#F5DF4D] bg-clip-text text-transparent">
            60 Seconds
          </span>
        </h2>

        <p className="text-sm sm:text-base text-gray-300 max-w-xl mx-auto leading-relaxed">
          Experience sub-millisecond DuckDB analytics, local Machine Learning anomaly detection, and 1.4-second automated mitigations.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-4">
          <Link
            href="/login"
            className="w-full sm:w-auto px-9 py-4 rounded-full bg-gradient-to-r from-[#78D639] to-[#F5DF4D] text-black font-black text-sm flex items-center justify-center gap-2.5 hover:scale-105 active:scale-95 transition-all shadow-xl shadow-[#78D639]/25 cursor-pointer"
          >
            <Zap size={18} className="fill-black" />
            <span>Launch Free Interactive Demo</span>
            <ArrowRight size={16} className="text-black font-bold" />
          </Link>

          <Link
            href="/signup"
            className="w-full sm:w-auto px-9 py-4 rounded-full bg-[#222222] hover:bg-[#2c2c2c] border border-[#3a3a3a] text-white font-bold text-sm flex items-center justify-center gap-2.5 transition-all cursor-pointer hover:scale-105 active:scale-95 shadow-lg"
          >
            <span>Create Enterprise Account</span>
          </Link>
        </div>

        <div className="pt-8 border-t border-[#262626] flex flex-wrap items-center justify-center gap-6 text-xs font-mono text-gray-400">
          <span className="flex items-center gap-1.5 font-semibold text-gray-300">
            <ShieldCheck size={16} className="text-[#78D639]" /> SHA-256 Signed Action Receipts
          </span>
          <span>•</span>
          <span>Zero GCP Cloud Token Waste</span>
          <span>•</span>
          <span>Pre-loaded Nike, Apple & Samsung Fleets</span>
        </div>

      </div>
    </section>
  );
}
