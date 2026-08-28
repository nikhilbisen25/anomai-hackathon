"use client";

import Link from "next/link";
import { Zap, ShieldCheck, Lock } from "lucide-react";

export function LandingFooter() {
  return (
    <footer className="bg-[#080808] border-t border-[#222222] text-gray-400 font-sans py-20 px-4 sm:px-8">
      <div className="max-w-6xl mx-auto grid grid-cols-1 md:grid-cols-4 gap-12 pb-14 border-b border-[#222222]">
        
        {/* COL 1: BRAND */}
        <div className="space-y-4 md:col-span-1">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-[#78D639] to-[#F5DF4D] flex items-center justify-center shadow-md">
              <Zap className="text-black fill-black" size={18} />
            </div>
            <div>
              <span className="text-lg font-black tracking-tight text-white flex items-center">
                Anom<span className="text-[#78D639]">AI</span>
              </span>
            </div>
          </div>
          <p className="text-xs text-gray-400 leading-relaxed">
            Sub-millisecond marketing anomaly isolation and autonomous capital preservation platform powered by DuckDB and local ML.
          </p>
          <div className="flex items-center gap-2 text-xs font-mono text-[#78D639] font-bold pt-1">
            <span className="w-2.5 h-2.5 rounded-full bg-[#78D639] animate-pulse" />
            <span>Systems Operational: 100% SLA</span>
          </div>
        </div>

        {/* COL 2: PLATFORM */}
        <div className="space-y-3.5">
          <div className="text-sm font-bold text-white uppercase tracking-wider font-mono">Platform</div>
          <ul className="space-y-2.5 text-xs font-medium">
            <li><Link href="/admin/overview" className="hover:text-[#78D639] transition-colors">Telemetry Dashboard</Link></li>
            <li><Link href="/admin/orchestration" className="hover:text-[#78D639] transition-colors">Multi-Agent DAG Visualizer</Link></li>
            <li><Link href="/admin/alerts" className="hover:text-[#78D639] transition-colors">HITL Triage Queue</Link></li>
            <li><Link href="/admin/campaigns" className="hover:text-[#78D639] transition-colors">Campaigns Fleet Monitor</Link></li>
            <li><Link href="/admin/audit" className="hover:text-[#78D639] transition-colors">Audit Ledger</Link></li>
          </ul>
        </div>

        {/* COL 3: ARCHITECTURE */}
        <div className="space-y-3.5">
          <div className="text-sm font-bold text-white uppercase tracking-wider font-mono">Architecture</div>
          <ul className="space-y-2.5 text-xs font-medium">
            <li><a href="#architecture" className="hover:text-[#78D639] transition-colors">Data Beams & Ingestion</a></li>
            <li><a href="#features" className="hover:text-[#78D639] transition-colors">DuckDB Analytical Core</a></li>
            <li><a href="#how-it-works" className="hover:text-[#78D639] transition-colors">Isolation Forest Partitioning</a></li>
            <li><a href="#calculator" className="hover:text-[#78D639] transition-colors">ROI Modeling Engine</a></li>
            <li><Link href="/admin/settings" className="hover:text-[#78D639] transition-colors">Policy Guardrail Config</Link></li>
          </ul>
        </div>

        {/* COL 4: GOVERNANCE & SECURITY */}
        <div className="space-y-3.5">
          <div className="text-sm font-bold text-white uppercase tracking-wider font-mono">Security & FinOps</div>
          <ul className="space-y-2.5 text-xs font-medium">
            <li className="flex items-center gap-2 text-gray-300"><ShieldCheck size={15} className="text-[#78D639]" /> SHA-256 Signed Action Receipts</li>
            <li className="flex items-center gap-2 text-gray-300"><Lock size={15} className="text-blue-400" /> 256-bit TLS Nonce Ledger</li>
            <li><Link href="/login" className="hover:text-[#78D639] transition-colors">Admin Portal Access</Link></li>
            <li><Link href="/signup" className="hover:text-[#78D639] transition-colors">Enterprise Sign Up</Link></li>
          </ul>
        </div>

      </div>

      <div className="max-w-6xl mx-auto pt-8 flex flex-col sm:flex-row justify-between items-center gap-4 text-xs font-mono text-gray-500">
        <div>© 2026 AnomalyAI Enterprise Platform • Powered by DuckDB & Local Scikit-Learn Isolation Trees</div>
        <div className="flex gap-6">
          <Link href="/login" className="hover:text-gray-300 transition-colors">Privacy Policy</Link>
          <Link href="/login" className="hover:text-gray-300 transition-colors">Terms of Service</Link>
          <Link href="/login" className="hover:text-gray-300 transition-colors">Security Whitepaper</Link>
        </div>
      </div>
    </footer>
  );
}
