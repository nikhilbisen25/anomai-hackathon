"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { WordRotate } from "@/components/magicui/word-rotate";
import { TextAnimate } from "@/components/magicui/text-animate";
import { NumberTicker } from "@/components/magicui/number-ticker";
import { LiveAnomalyFeed } from "@/components/landing/LiveAnomalyFeed";
import { 
  Zap, ArrowRight, ShieldCheck, Play, Sparkles, 
  Activity, CheckCircle2, DollarSign, Database, Flame, Lock
} from "lucide-react";

export function LandingHero() {
  const words = [
    "Checkout 500 Outages",
    "Bot Click Fraud",
    "Runaway CPA Surges",
    "Broken GTM Pixels",
    "Publisher Ad Drain",
  ];

  return (
    <section className="pt-36 pb-24 px-4 sm:px-8 relative overflow-hidden bg-[#0A0A0A] text-white">
      
      {/* RICH AMBIENT BACKGROUND GRADIENT ORBS */}
      <div className="absolute top-[-5%] left-[20%] w-[750px] h-[750px] bg-gradient-to-tr from-[#78D639]/15 via-[#F5DF4D]/10 to-transparent rounded-full blur-[190px] pointer-events-none" />
      <div className="absolute top-[25%] right-[5%] w-[650px] h-[650px] bg-gradient-to-bl from-[#F5DF4D]/10 via-[#78D639]/5 to-transparent rounded-full blur-[190px] pointer-events-none" />

      <div className="max-w-6xl mx-auto space-y-12 relative z-10 text-center">
        
        {/* TOP STATUS BADGE */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="inline-flex items-center gap-2.5 px-5 py-2 rounded-full bg-[#161616] border border-[#333333] shadow-lg text-xs font-mono"
        >
          <span className="w-2.5 h-2.5 rounded-full bg-[#78D639] animate-pulse" />
          <span className="text-gray-300">Autonomous Marketing Anomaly Engine v2.4</span>
          <span className="text-[#78D639] font-bold">100% Non-Repudiable</span>
        </motion.div>

        {/* HERO HEADLINE WITH COMBINATION OF TEXT ANIMATE AND WORD ROTATE */}
        <div className="space-y-4 max-w-4xl mx-auto">
          <h1 className="text-4xl sm:text-6xl md:text-7xl font-black tracking-tight leading-[1.12] text-white">
            <TextAnimate
              animation="blurInUp"
              by="word"
              duration={0.45}
              staggerDelay={0.05}
              className="text-white inline-block"
            >
              Stop Bleeding Ad Spend on
            </TextAnimate>
            <br />
            <span className="inline-block min-h-[1.25em] mt-2">
              <WordRotate
                words={words}
                duration={3000}
                animation="blurInUp"
                by="text"
                transitionDuration={0.4}
                className="bg-gradient-to-r from-[#78D639] via-[#F5DF4D] to-white bg-clip-text text-transparent drop-shadow-[0_0_35px_rgba(120,214,57,0.3)]"
              />
            </span>
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="text-base sm:text-lg text-gray-300 max-w-2xl mx-auto leading-relaxed pt-2"
          >
            Multi-agent AI defense platform that partitions 50,000 telemetry rows in <strong>0.3ms with DuckDB</strong>, isolates anomalies via local Machine Learning, and autonomously halts runaway spend in <strong>1.4 seconds</strong>.
          </motion.p>
        </div>

        {/* CLEAN SOLID GRADIENT CALL TO ACTION BUTTONS */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.2 }}
          className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-2"
        >
          <Link
            href="/login"
            className="w-full sm:w-auto px-8 py-4 rounded-full bg-gradient-to-r from-[#78D639] to-[#F5DF4D] text-black font-black text-sm flex items-center justify-center gap-2.5 hover:scale-105 active:scale-95 transition-all shadow-xl shadow-[#78D639]/25 cursor-pointer"
          >
            <Zap size={18} className="fill-black" />
            <span>Launch Live Admin Dashboard</span>
            <ArrowRight size={16} className="text-black font-bold" />
          </Link>

          <a
            href="#architecture"
            className="w-full sm:w-auto px-8 py-4 rounded-full bg-[#181818] hover:bg-[#222222] border border-[#333333] hover:border-[#78D639] text-white font-bold text-sm flex items-center justify-center gap-2.5 transition-all cursor-pointer shadow-lg hover:scale-105 active:scale-95"
          >
            <Play size={16} className="text-[#78D639]" />
            <span>Inspect Telemetry Pipeline</span>
          </a>
        </motion.div>

        {/* HERO LIVE METRICS & ANIMATED FEED GRID */}
        <motion.div
          initial={{ opacity: 0, y: 40 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.3 }}
          className="pt-8 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center text-left"
        >
          
          {/* LEFT 7 COLS: KPI HERO METRIC CARDS WITH NUMBER TICKER */}
          <div className="lg:col-span-7 bg-[#141414] rounded-3xl border border-[#2b2b2b] p-6 sm:p-8 space-y-6 shadow-2xl">
            
            <div className="flex justify-between items-center pb-4 border-b border-[#222222]">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
                <span className="text-xs font-mono font-bold text-gray-300">
                  Nike Global Marketing Fleet • 50,000 Monitored Rows
                </span>
              </div>
              <span className="text-[10px] font-mono text-[#78D639] bg-[#78D639]/10 px-3 py-1 rounded-full border border-[#78D639]/20">
                0.3ms DuckDB Core
              </span>
            </div>

            {/* 3 BIG METRICS */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              
              <div className="p-4 bg-[#1a1a1a] rounded-2xl border border-[#2a2a2a] space-y-1">
                <div className="text-[10px] font-mono text-gray-400 uppercase font-bold">Total Ad Spend</div>
                <div className="text-2xl font-black text-white font-mono flex items-center">
                  $<NumberTicker value={4540085} delay={0.2} />
                </div>
                <div className="text-[10px] text-gray-500 font-mono">10 Campaigns Guarded</div>
              </div>

              <div className="p-4 bg-[#1a1a1a] rounded-2xl border border-[#2a2a2a] space-y-1">
                <div className="text-[10px] font-mono text-gray-400 uppercase font-bold">Rescued Capital</div>
                <div className="text-2xl font-black text-[#78D639] font-mono flex items-center">
                  +$<NumberTicker value={142500} delay={0.3} />
                </div>
                <div className="text-[10px] text-emerald-500 font-mono">SHA-256 Nonce Verified</div>
              </div>

              <div className="p-4 bg-[#1a1a1a] rounded-2xl border border-[#2a2a2a] space-y-1">
                <div className="text-[10px] font-mono text-gray-400 uppercase font-bold">Autonomous MTTR</div>
                <div className="text-2xl font-black text-white font-mono">
                  1.4s
                </div>
                <div className="text-[10px] text-gray-400 font-mono">vs 4.2h Industry Baseline</div>
              </div>

            </div>

            <div className="p-4 bg-[#181818] rounded-2xl border border-[#262626] flex items-center justify-between text-xs">
              <div className="flex items-center gap-2.5">
                <ShieldCheck size={16} className="text-[#78D639]" />
                <span className="text-gray-300">Fast-Path Auto-Mitigations Active (Outage Pauses, WAF Bot Shield, CPA Cap)</span>
              </div>
              <Link href="/admin/overview" className="text-xs font-bold text-[#78D639] hover:underline whitespace-nowrap">
                View Fleet →
              </Link>
            </div>

          </div>

          {/* RIGHT 5 COLS: ANIMATED LIST FEED */}
          <div className="lg:col-span-5 flex justify-center">
            <LiveAnomalyFeed />
          </div>

        </motion.div>

      </div>
    </section>
  );
}
