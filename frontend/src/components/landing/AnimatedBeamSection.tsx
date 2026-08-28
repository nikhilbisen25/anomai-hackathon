"use client";

import React, { useRef } from "react";
import { AnimatedBeam } from "@/components/magicui/animated-beam";
import { 
  Zap, Database, ShieldCheck, BellRing, Sparkles, 
  Cpu, ShoppingCart, Globe, Lock, Flame
} from "lucide-react";

export function AnimatedBeamSection() {
  const containerRef = useRef<HTMLDivElement>(null);
  const divGoogleRef = useRef<HTMLDivElement>(null);
  const divMetaRef = useRef<HTMLDivElement>(null);
  const divCloudflareRef = useRef<HTMLDivElement>(null);
  const divShopifyRef = useRef<HTMLDivElement>(null);
  const divCenterRef = useRef<HTMLDivElement>(null);
  const divAutoPauseRef = useRef<HTMLDivElement>(null);
  const divAuditRef = useRef<HTMLDivElement>(null);
  const divSlackRef = useRef<HTMLDivElement>(null);

  return (
    <section id="architecture" className="py-24 px-4 sm:px-8 relative overflow-hidden bg-[#0A0A0A]">
      
      {/* AMBIENT MESH GRADIENTS */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[900px] h-[600px] bg-gradient-to-tr from-[#78D639]/10 via-[#F5DF4D]/5 to-transparent rounded-full blur-[190px] pointer-events-none" />

      <div className="max-w-6xl mx-auto space-y-12 relative z-10">
        
        {/* SECTION HEADER - CLEAN, SPACED, NO LIBRARY REFERENCES */}
        <div className="text-center space-y-4 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
            <Sparkles size={14} /> Real-Time Telemetry Ingestion Pipeline
          </div>
          <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight leading-tight">
            Multi-Source Ingestion to <br />
            <span className="bg-gradient-to-r from-[#78D639] to-[#F5DF4D] bg-clip-text text-transparent">
              Autonomous Capital Defense
            </span>
          </h2>
          <p className="text-sm sm:text-base text-gray-400 max-w-xl mx-auto">
            Watch telemetry stream in real-time through embedded DuckDB and local ML isolation trees, directly routing into automated budget shields.
          </p>
        </div>

        {/* DARK THEMED ANIMATED BEAM CANVAS */}
        <div
          ref={containerRef}
          className="relative flex h-[520px] w-full items-center justify-between overflow-hidden rounded-3xl border border-[#2c2c2c] bg-[#121212] p-8 sm:p-14 shadow-2xl"
        >
          {/* LEFT COLUMN: MULTI-SOURCE INPUTS (Text on left, Icon on right facing center) */}
          <div className="flex flex-col justify-between h-full z-10 space-y-6">
            
            {/* GOOGLE ADS */}
            <div className="flex items-center gap-3 justify-end">
              <div className="hidden sm:block text-right">
                <div className="text-sm font-bold text-white">Paid Media</div>
                <div className="text-xs text-gray-400 font-mono">$4.5M Spend Stream</div>
              </div>
              <div
                ref={divGoogleRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Ad platform write-back (planned)"
              >
                <div className="text-2xl">🌐</div>
              </div>
            </div>

            {/* META GRAPH API */}
            <div className="flex items-center gap-3 justify-end">
              <div className="hidden sm:block text-right">
                <div className="text-sm font-bold text-white">Social</div>
                <div className="text-xs text-gray-400 font-mono">133k Conversions</div>
              </div>
              <div
                ref={divMetaRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Social channel"
              >
                <div className="text-2xl">⚡</div>
              </div>
            </div>

            {/* CLOUDFLARE WAF */}
            <div className="flex items-center gap-3 justify-end">
              <div className="hidden sm:block text-right">
                <div className="text-sm font-bold text-white">Cloudflare WAF</div>
                <div className="text-xs text-gray-400 font-mono">Bot & Proxy Clicks</div>
              </div>
              <div
                ref={divCloudflareRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Cloudflare WAF Bot Shield"
              >
                <div className="text-2xl">🛡️</div>
              </div>
            </div>

            {/* SHOPIFY CHECKOUT 500s */}
            <div className="flex items-center gap-3 justify-end">
              <div className="hidden sm:block text-right">
                <div className="text-sm font-bold text-white">Shopify Gateway</div>
                <div className="text-xs text-gray-400 font-mono">HTTP 500 Outages</div>
              </div>
              <div
                ref={divShopifyRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Shopify / Checkout Webhooks"
              >
                <div className="text-2xl">🛒</div>
              </div>
            </div>

          </div>

          {/* CENTER CORE: ANOMAI ENGINE (Steady, No Flickering/Pulse) */}
          <div className="z-10 flex flex-col items-center justify-center text-center">
            
            <div
              ref={divCenterRef}
              className="z-10 flex h-24 w-24 sm:h-28 sm:w-28 items-center justify-center rounded-3xl bg-gradient-to-tr from-[#78D639] to-[#F5DF4D] p-1 shadow-2xl shadow-[#78D639]/20"
            >
              <div className="flex h-full w-full flex-col items-center justify-center rounded-2xl bg-[#141414] p-2 text-center">
                <Cpu size={26} className="text-[#78D639] mb-1" />
                <span className="text-xs font-black text-white leading-none">Anom<span className="text-[#78D639]">AI</span></span>
                <span className="text-[9px] font-mono font-bold text-[#78D639] mt-0.5">DuckDB Core</span>
              </div>
            </div>

            <div className="mt-3 bg-black/80 px-3.5 py-1.5 rounded-full border border-[#333333] text-xs font-mono text-gray-300">
              0.3ms Query • ML Trees
            </div>
          </div>

          {/* RIGHT COLUMN: OUTCOMES & ACTIONS (Icon on left facing center, Text on right) */}
          <div className="flex flex-col justify-between h-full z-10 space-y-6">
            
            {/* AUTONOMOUS API PAUSE */}
            <div className="flex items-center gap-3 justify-start">
              <div
                ref={divAutoPauseRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Autonomous Remediation Fast-Path"
              >
                <div className="text-2xl">⚡</div>
              </div>
              <div className="hidden sm:block text-left">
                <div className="text-sm font-bold text-white">Auto-Pause API v16</div>
                <div className="text-xs text-emerald-400 font-mono font-bold">1.4s Instant Action</div>
              </div>
            </div>

            {/* SHA-256 RECEIPT LEDGER */}
            <div className="flex items-center gap-3 justify-start">
              <div
                ref={divAuditRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Cryptographically Sealed SHA-256 Ledger"
              >
                <div className="text-2xl">🔒</div>
              </div>
              <div className="hidden sm:block text-left">
                <div className="text-sm font-bold text-white">SHA-256 Receipt Ledger</div>
                <div className="text-xs text-[#78D639] font-mono font-bold">+$142.5k Rescued</div>
              </div>
            </div>

            {/* SECOPS ALERT DISPATCH */}
            <div className="flex items-center gap-3 justify-start">
              <div
                ref={divSlackRef}
                className="z-10 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl border border-[#333333] bg-[#1a1a1a] p-3 shadow-xl hover:border-[#78D639]/60 transition-all hover:scale-105"
                title="Real-Time Webhook Alert Dispatch"
              >
                <div className="text-2xl">💬</div>
              </div>
              <div className="hidden sm:block text-left">
                <div className="text-sm font-bold text-white">SecOps Dispatch</div>
                <div className="text-xs text-purple-400 font-mono font-bold">Slack & PagerDuty</div>
              </div>
            </div>

          </div>

          {/* SYNCHRONOUS ANIMATED BEAMS FROM LEFT INPUTS TO CENTER CORE */}
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divGoogleRef}
            toRef={divCenterRef}
            curvature={-45}
            duration={2.5}
            delay={0}
          />
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divMetaRef}
            toRef={divCenterRef}
            curvature={-15}
            duration={2.5}
            delay={0}
          />
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divCloudflareRef}
            toRef={divCenterRef}
            curvature={15}
            duration={2.5}
            delay={0}
          />
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divShopifyRef}
            toRef={divCenterRef}
            curvature={45}
            duration={2.5}
            delay={0}
          />

          {/* SYNCHRONOUS ANIMATED BEAMS FROM CENTER CORE TO RIGHT OUTCOMES */}
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divCenterRef}
            toRef={divAutoPauseRef}
            curvature={-35}
            duration={2.5}
            delay={0}
          />
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divCenterRef}
            toRef={divAuditRef}
            curvature={0}
            duration={2.5}
            delay={0}
          />
          <AnimatedBeam
            containerRef={containerRef}
            fromRef={divCenterRef}
            toRef={divSlackRef}
            curvature={35}
            duration={2.5}
            delay={0}
          />

        </div>

      </div>
    </section>
  );
}
