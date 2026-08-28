"use client";

import { AnimatedList } from "@/components/magicui/animated-list";
import { Flame, ShieldCheck, AlertTriangle, CheckCircle2, Lock, Zap } from "lucide-react";

interface IncidentItem {
  id: string;
  name: string;
  description: string;
  time: string;
  icon: string;
  color: string;
  rescued: string;
}

const incidents: IncidentItem[] = [
  {
    id: "INC-8492",
    name: "Payment Gateway 500 Outage in CMP_0002",
    description: "Budget pause recorded and signed — receipt ready for ad-platform write-back",
    time: "Just now",
    icon: "🚨",
    color: "bg-red-500/10 text-red-500 border-red-500/30",
    rescued: "+$12,600.00",
  },
  {
    id: "INC-8493",
    name: "2,500+ Proxy Clicks/Min from ASN 14902",
    description: "Cloudflare WAF Bot Shield IP Blacklist deployed",
    time: "2m ago",
    icon: "🛡️",
    color: "bg-amber-500/10 text-amber-500 border-amber-500/30",
    rescued: "+$8,700.00",
  },
  {
    id: "INC-8494",
    name: "Runaway Smart Bidding CPA Surge ($195 -> $14)",
    description: "Target CPA ceiling cap enforced via automated fast-path",
    time: "5m ago",
    icon: "⚡",
    color: "bg-blue-500/10 text-blue-400 border-blue-500/30",
    rescued: "+$3,550.00",
  },
  {
    id: "ACT-94821",
    name: "SHA-256 Non-Repudiable Receipt Generated",
    description: "Action receipt signed with a SHA-256 hash and written to the audit trail",
    time: "12m ago",
    icon: "🔒",
    color: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
    rescued: "+$142,500 Total",
  },
];

export function LiveAnomalyFeed() {
  return (
    <div className="w-full max-w-md bg-[#161616] border border-[#2b2b2b] rounded-3xl p-5 shadow-2xl space-y-3 font-sans">
      <div className="flex justify-between items-center pb-3 border-b border-[#222222]">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-[#78D639] animate-ping" />
          <span className="text-xs font-bold text-white uppercase tracking-wider font-mono">
            Live Anomaly Feed
          </span>
        </div>
        <span className="text-[10px] font-mono text-gray-500">100% In-Memory DuckDB</span>
      </div>

      <AnimatedList delay={2800}>
        {incidents.map((item) => (
          <div
            key={item.id}
            className="p-3.5 bg-[#1f1f1f] border border-[#333333] hover:border-[#78D639]/50 rounded-2xl flex items-center justify-between gap-3 transition-all shadow-md"
          >
            <div className="flex items-center gap-3 min-w-0">
              <div className={`w-9 h-9 rounded-xl border flex items-center justify-center text-sm flex-shrink-0 ${item.color}`}>
                {item.icon}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-bold text-white truncate">{item.name}</div>
                <div className="text-[10px] text-gray-400 truncate">{item.description}</div>
              </div>
            </div>

            <div className="text-right flex-shrink-0 font-mono">
              <div className="text-[11px] font-black text-[#78D639]">{item.rescued}</div>
              <div className="text-[9px] text-gray-500">{item.time}</div>
            </div>
          </div>
        ))}
      </AnimatedList>
    </div>
  );
}
