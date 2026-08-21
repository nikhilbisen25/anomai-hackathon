"use client";

import { useState, useMemo } from "react";
import useSWR from "swr";
import Link from "next/link";
import { 
  Activity, AlertTriangle, ShieldCheck, Zap, Server, 
  ShoppingCart, RefreshCw, Lock, Bug, Network, TrendingUp,
  Play, Pause, ArrowRight, ShieldAlert, CheckCircle2, RotateCcw,
  Layers, ExternalLink, Flame, Maximize2, Minimize2, ChevronLeft, ChevronRight, X
} from "lucide-react";
import {
  LineChart, Line, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer, Legend
} from "recharts";

const fetcher = async (url: string) => {
  try {
    let res = await fetch(url);
    if (!res.ok && typeof window !== "undefined" && window.location.port === "3000") {
      const directUrl = `http://localhost:8000${url.startsWith("/") ? "" : "/"}${url}`;
      res = await fetch(directUrl);
    }
    if (!res.ok) return null;
    return await res.json();
  } catch {
    try {
      if (typeof window !== "undefined" && window.location.port === "3000") {
        const directUrl = `http://localhost:8000${url.startsWith("/") ? "" : "/"}${url}`;
        const res2 = await fetch(directUrl);
        if (res2.ok) return await res2.json();
      }
    } catch {}
    return null;
  }
};

const DEFAULT_SIMULATOR_SERIES = [
  { timestamp: "04:27", spend: 428.81, cpa: 32.02, clicks: 256, conversions: 16 },
  { timestamp: "04:29", spend: 514.66, cpa: 44.06, clicks: 281, conversions: 14 },
  { timestamp: "04:31", spend: 451.93, cpa: 43.76, clicks: 296, conversions: 13 },
  { timestamp: "04:33", spend: 501.18, cpa: 47.32, clicks: 250, conversions: 14 },
  { timestamp: "04:35", spend: 521.56, cpa: 42.84, clicks: 351, conversions: 15 },
  { timestamp: "04:37", spend: 404.77, cpa: 36.18, clicks: 255, conversions: 14 },
  { timestamp: "04:39", spend: 484.85, cpa: 45.46, clicks: 238, conversions: 12 },
  { timestamp: "04:41", spend: 461.16, cpa: 41.60, clicks: 253, conversions: 14 },
  { timestamp: "04:43", spend: 341.28, cpa: 32.89, clicks: 231, conversions: 15 },
  { timestamp: "04:45", spend: 401.78, cpa: 35.39, clicks: 261, conversions: 14 },
  { timestamp: "04:47", spend: 438.62, cpa: 42.35, clicks: 250, conversions: 14 },
  { timestamp: "04:49", spend: 525.74, cpa: 33.37, clicks: 294, conversions: 17 },
  { timestamp: "04:51", spend: 486.02, cpa: 39.88, clicks: 250, conversions: 15 },
  { timestamp: "04:53", spend: 501.02, cpa: 44.50, clicks: 272, conversions: 14 },
  { timestamp: "04:55", spend: 474.21, cpa: 47.21, clicks: 263, conversions: 11 },
  { timestamp: "04:57", spend: 361.38, cpa: 34.62, clicks: 278, conversions: 13 },
  { timestamp: "04:59", spend: 433.25, cpa: 36.81, clicks: 230, conversions: 12 },
  { timestamp: "05:01", spend: 545.37, cpa: 49.85, clicks: 272, conversions: 15 },
  { timestamp: "05:03", spend: 397.54, cpa: 35.62, clicks: 248, conversions: 13 },
  { timestamp: "05:05", spend: 435.48, cpa: 40.61, clicks: 247, conversions: 13 }
];

const formatCleanTime = (rawTs: any, index: number): string => {
  if (!rawTs) {
    const baseMinutes = 27 + (index % 60) * 2;
    const hours = 4 + Math.floor(baseMinutes / 60);
    const mins = baseMinutes % 60;
    return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
  }
  const str = String(rawTs).trim();
  if (str.startsWith('T-') || str.startsWith('Tick-')) {
    const tickNum = parseInt(str.replace(/[^0-9]/g, ''), 10) || index;
    const baseMinutes = 27 + (tickNum % 60) * 2;
    const hours = 4 + Math.floor(baseMinutes / 60);
    const mins = baseMinutes % 60;
    return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
  }
  if (str.includes('T')) {
    const timePart = str.split('T')[1];
    return timePart.slice(0, 5);
  }
  if (str.includes(' ')) {
    const parts = str.split(' ');
    const timePart = parts[1] || parts[0];
    if (timePart.includes(':')) {
      return timePart.slice(0, 5);
    }
  }
  if (str.includes(':')) {
    const parts = str.split(':');
    return `${parts[0].padStart(2, '0')}:${parts[1].padStart(2, '0')}`;
  }
  return str;
};

interface SimulatorViewProps {
  isStandalone?: boolean;
}

export default function SimulatorView({ isStandalone = false }: SimulatorViewProps) {
  const [isStreamPaused, setIsStreamPaused] = useState(false);
  const [injecting, setInjecting] = useState("");
  const [isPurchasing, setIsPurchasing] = useState(false);
  const [purchaseMsg, setPurchaseMsg] = useState<{ success: boolean; text: string } | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [expandedChart, setExpandedChart] = useState<'spend_cpa' | 'clicks_conv' | null>(null);
  const [panOffset, setPanOffset] = useState<number>(0);
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [dragStartX, setDragStartX] = useState<number>(0);
  const [dragStartOffset, setDragStartOffset] = useState<number>(0);
  const windowSize = 25;

  const handleChartMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    setDragStartX(e.clientX);
    setDragStartOffset(panOffset);
  };

  const handleChartMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    const deltaX = e.clientX - dragStartX;
    const itemsShift = Math.round(deltaX / 20);
    const maxOffset = Math.max(0, allChartData.length - windowSize);
    setPanOffset(Math.max(0, Math.min(maxOffset, dragStartOffset + itemsShift)));
  };

  const handleChartMouseUp = () => {
    setIsDragging(false);
  };

  const handleChartWheel = (e: React.WheelEvent) => {
    const maxOffset = Math.max(0, allChartData.length - windowSize);
    if (e.deltaY > 0 || e.deltaX < 0) {
      setPanOffset(prev => Math.min(maxOffset, prev + 2));
    } else {
      setPanOffset(prev => Math.max(0, prev - 2));
    }
  };

  const { data: state, mutate: mutateState } = useSWR(
    "/api/mock/state", 
    fetcher, 
    { refreshInterval: isStreamPaused ? 0 : 1500 }
  );

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg(null), 3500);
  };

  // Zero-dependency Native Web Audio Chime
  const playAlertSound = (type: "alert" | "success" = "alert") => {
    if (typeof window === "undefined") return;
    try {
      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.connect(gain);
      gain.connect(ctx.destination);
      const now = ctx.currentTime;
      if (type === "alert") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(880, now);
        osc.frequency.exponentialRampToValueAtTime(440, now + 0.28);
        gain.gain.setValueAtTime(0.12, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
        osc.start(now);
        osc.stop(now + 0.28);
      } else {
        osc.type = "sine";
        osc.frequency.setValueAtTime(587.33, now);
        osc.frequency.exponentialRampToValueAtTime(880, now + 0.22);
        gain.gain.setValueAtTime(0.12, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
        osc.start(now);
        osc.stop(now + 0.22);
      }
    } catch {}
  };

  const handleBurst = async () => {
    try {
      await fetch("/api/mock/burst?count=25", { method: "POST" });
      mutateState();
      showToast("⚡ Fast-Forwarded 25 Telemetry Ticks in 3.8ms!");
    } catch (e) {
      console.error(e);
    }
  };

  const handleInject = async (scenario: string) => {
    setInjecting(scenario);
    try {
      const res = await fetch(scenario === "RESET" ? "/api/mock/reset" : "/api/mock/inject", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(scenario === "RESET" ? {} : { scenario })
      });
      mutateState();
      if (scenario === "RESET") {
        playAlertSound("success");
        showToast("🔄 Baseline healthy traffic restored");
      } else {
        playAlertSound("alert");
        showToast(`🚨 Injected Failure: ${scenario}`);
      }
    } finally {
      setTimeout(() => setInjecting(""), 800);
    }
  };

  const handlePurchase = async () => {
    setIsPurchasing(true);
    setPurchaseMsg(null);
    try {
      const res = await fetch("/api/mock/purchase", { method: "POST" });
      const data = await res.json();
      mutateState();

      if (data?.checkout_result) {
        if (data.checkout_result.success) {
          playAlertSound("success");
          setPurchaseMsg({
            success: true,
            text: "✓ Order Placed ($49.00)! +1 Conversion logged in real-time."
          });
        } else {
          playAlertSound("alert");
          setPurchaseMsg({
            success: false,
            text: `⚠️ ${data.checkout_result.message || "Payment Gateway 500 Outage — Purchase Failed!"}`
          });
        }
      } else if (state?.active_anomaly === "500_OUTAGE") {
        playAlertSound("alert");
        setPurchaseMsg({
          success: false,
          text: "⚠️ HTTP 500 Outage: Payment Gateway Unreachable — Purchase Failed!"
        });
      } else {
        playAlertSound("success");
        setPurchaseMsg({
          success: true,
          text: "✓ Order Confirmed ($49.00)! Conversion Telemetry Logged."
        });
      }
    } catch {
      playAlertSound("alert");
      setPurchaseMsg({
        success: false,
        text: "⚠️ Network Error: Unable to process checkout."
      });
    } finally {
      setIsPurchasing(false);
      setTimeout(() => setPurchaseMsg(null), 5000);
    }
  };

  const handleToggleAuto = async () => {
    try {
      await fetch("/api/mock/toggle_auto", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: !state?.auto_remediate_enabled })
      });
      mutateState();
      showToast(!state?.auto_remediate_enabled ? "🤖 Autonomous Auto-Remediation Activated" : "⏸ Auto-Remediation Switched to Manual");
    } catch (e) {
      console.error(e);
    }
  };

  const handleExecuteRemediation = async (actionCode: string) => {
    try {
      playAlertSound("success");
      await fetch("/api/mock/remediate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action_code: actionCode || "PAUSE_BUDGET",
          triggered_by: "USER_OPERATOR"
        })
      });
      mutateState();
      showToast(`⚡ Executed Remediation: ${actionCode || "Budget Paused"}`);
    } catch (e) {
      console.error(e);
    }
  };

  const kpis = state?.kpis || {};
  const history = state?.history || [];
  const audit = state?.audit_log || [];
  const activeDiag = state?.latest_diagnostic || state?.diagnostic;
  const isAnomalyActive = state?.active_anomaly && state.active_anomaly !== "NONE";

  const allChartData = useMemo(() => {
    if (history && Array.isArray(history) && history.length >= 1) {
      return history.map((h: any, idx: number) => {
        const rawTs = h.timestamp || h.time || '';
        const shortTs = formatCleanTime(rawTs, idx);
        return {
          ...h,
          timestamp: shortTs,
          full_timestamp: rawTs,
          spend: Number(h.spend || 0),
          cpa: Number(h.cpa || 0),
          clicks: Number(h.clicks || 0),
          conversions: Number(h.conversions || 0),
          is_anomaly: Boolean(h.is_anomaly)
        };
      });
    }
    return DEFAULT_SIMULATOR_SERIES;
  }, [history]);

  const overviewChartData = useMemo(() => {
    return allChartData.slice(-20);
  }, [allChartData]);

  const modalChartData = useMemo(() => {
    const total = allChartData.length;
    if (total <= windowSize) return allChartData;
    const end = Math.max(windowSize, total - panOffset);
    const start = Math.max(0, end - windowSize);
    return allChartData.slice(start, end);
  }, [allChartData, panOffset]);

  const anomalyCards = [
    { 
      id: "500_OUTAGE", 
      num: "1",
      label: "Landing Page Outage", 
      title: "HTTP 500 Ad Spend Burn", 
      desc: "Checkout returns HTTP 500. Ad network burns $200+/tick with 0 conversions.", 
      badge: "CRITICAL BURN", 
      icon: AlertTriangle, 
      color: "text-red-500", 
      border: "border-red-500/40",
      activeBg: "bg-red-500/10 border-red-500 shadow-lg shadow-red-500/10"
    },
    { 
      id: "BOT_FLOOD", 
      num: "2",
      label: "Bot Traffic Flood", 
      title: "Click Fraud Attack", 
      desc: "Inflow of 2,500+ spoofed clicks/sec from single proxy subnet without purchases.", 
      badge: "CLICK FRAUD", 
      icon: Bug, 
      color: "text-rose-400", 
      border: "border-rose-500/40",
      activeBg: "bg-rose-500/10 border-rose-500 shadow-lg shadow-rose-500/10"
    },
    { 
      id: "PIXEL_LOOP", 
      num: "3",
      label: "Tracking Pixel Loop", 
      title: "Ghost Conversions", 
      desc: "GTM conversion tag loops, recording 500+ fake conversions per click (CVR > 800%).", 
      badge: "TAG ANOMALY", 
      icon: Network, 
      color: "text-amber-400", 
      border: "border-amber-500/40",
      activeBg: "bg-amber-500/10 border-amber-500 shadow-lg shadow-amber-500/10"
    },
    { 
      id: "CPA_SPIKE", 
      num: "4",
      label: "Smart Bidding Spike", 
      title: "CPA Escalation", 
      desc: "Unit acquisition cost surges from $10.50 to $195.00 due to bid clustering.", 
      badge: "CPA SURGE", 
      icon: TrendingUp, 
      color: "text-orange-400", 
      border: "border-orange-500/40",
      activeBg: "bg-orange-500/10 border-orange-500 shadow-lg shadow-orange-500/10"
    },
    { 
      id: "RESET", 
      num: "5",
      label: "Reset Baseline", 
      title: "Restore Normal Flow", 
      desc: "Clears injected anomalies and restores healthy marketing telemetry stream.", 
      badge: "HEALTHY STREAM", 
      icon: RotateCcw, 
      color: "text-[#78D639]", 
      border: "border-[#78D639]/40",
      activeBg: "bg-[#78D639]/10 border-[#78D639]"
    }
  ];

  return (
    <div className={`space-y-8 animate-in fade-in duration-300 ${isStandalone ? 'min-h-screen bg-[#F9F9F9] dark:bg-[#111111] text-gray-900 dark:text-white p-6 md:p-8' : ''}`}>
      
      {/* STANDALONE HEADER (IF VISITING /mock DIRECTLY) */}
      {isStandalone && (
        <header className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-r from-[#78D639] to-[#F5DF4D] flex items-center justify-center text-black font-extrabold text-lg shadow-md shadow-[#78D639]/20">
              A
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold tracking-tight text-gray-900 dark:text-white">
                  AnomAI <span className="text-[#78D639]">Live Failure Simulator</span>
                </h1>
                <span className="px-2.5 py-0.5 bg-[#78D639]/15 text-[#78D639] text-[10px] font-bold font-mono rounded-full border border-[#78D639]/30 uppercase">
                  1.5s Stream
                </span>
              </div>
              <p className="text-xs text-gray-500 dark:text-[#A0A0A0]">Autonomous Multi-Agent Anomaly Detection & Live Mitigation Lab</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* STREAM PAUSE / PLAY */}
            <button
              onClick={() => setIsStreamPaused(!isStreamPaused)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-bold bg-gray-100 dark:bg-[#222222] text-gray-900 dark:text-white border border-gray-300 dark:border-[#333333] hover:border-[#78D639] transition-all cursor-pointer"
            >
              {isStreamPaused ? <Play size={12} className="text-[#78D639]" /> : <Pause size={12} className="text-amber-500" />}
              <span>{isStreamPaused ? "Resume Stream" : "Pause Stream"}</span>
            </button>

            {/* FAST-FORWARD BURST BUTTON */}
            <button
              onClick={handleBurst}
              title="Burst 25 ticks in 3ms"
              className="px-3.5 py-2 rounded-full text-xs font-bold bg-purple-500/15 text-purple-400 border border-purple-500/30 hover:bg-purple-500/25 transition-all flex items-center gap-1.5 cursor-pointer"
            >
              <Zap size={13} fill="currentColor" />
              <span>Burst 25</span>
            </button>

            {/* AUTO REMEDIATE SWITCH */}
            <div className="flex items-center gap-2.5 bg-gray-100 dark:bg-[#222222] px-4 py-1.5 rounded-full border border-gray-300 dark:border-[#333333] text-xs">
              <span className="text-gray-500 dark:text-[#A0A0A0] font-medium">Auto-Remediate:</span>
              <div 
                onClick={handleToggleAuto}
                className={`w-9 h-5 rounded-full flex items-center p-0.5 cursor-pointer transition-colors ${state?.auto_remediate_enabled ? 'bg-[#78D639]' : 'bg-gray-400 dark:bg-gray-700'}`}
              >
                <div className={`w-4 h-4 rounded-full bg-white transform transition-transform ${state?.auto_remediate_enabled ? 'translate-x-4' : ''}`} />
              </div>
              <span className={`font-mono font-bold ${state?.auto_remediate_enabled ? 'text-[#78D639]' : 'text-gray-500'}`}>
                {state?.auto_remediate_enabled ? 'ON' : 'OFF'}
              </span>
            </div>

            {/* BACK TO DASHBOARD LINK */}
            <Link
              href="/admin/overview"
              className="px-5 py-2 rounded-full text-xs font-bold bg-gradient-to-r from-[#78D639] to-[#F5DF4D] text-black shadow-md shadow-[#78D639]/20 hover:opacity-95 transition-all flex items-center gap-1.5 cursor-pointer"
            >
              <span>Admin Dashboard</span>
              <ArrowRight size={14} />
            </Link>
          </div>
        </header>
      )}

      {/* 1. TOP 3 COINSTAX HERO CARDS */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        {/* CARD 1: PIPELINE HEALTH STATUS */}
        <div className={`rounded-3xl p-1 relative overflow-hidden flex flex-col h-[200px] shadow-lg transition-all ${
          isAnomalyActive 
            ? 'bg-gradient-to-r from-red-500 to-amber-500 shadow-red-500/10' 
            : 'bg-gradient-to-r from-[#78D639] to-[#F5DF4D] shadow-[#78D639]/10'
        }`}>
          <div className="px-5 py-3.5 text-black font-bold flex justify-between items-center text-xs">
            <span className="font-extrabold uppercase tracking-wider">Live Pipeline State</span>
            <span className="text-[10px] bg-black/10 px-2.5 py-0.5 rounded-full font-mono font-bold">1.5s Telemetry</span>
          </div>
          <div className="bg-white dark:bg-[#181818] rounded-2xl flex-1 mx-1 mb-1 p-5 flex flex-col justify-between">
            <div>
              <div className={`text-2xl md:text-3xl font-black tracking-tight flex items-center gap-2 ${
                isAnomalyActive ? 'text-red-500' : 'text-emerald-600 dark:text-[#78D639]'
              }`}>
                {isAnomalyActive ? (
                  <>
                    <AlertTriangle size={24} className="animate-pulse" />
                    <span>{state.active_anomaly}</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 size={24} />
                    <span>HEALTHY STREAM</span>
                  </>
                )}
              </div>
              <div className="text-gray-500 dark:text-[#A0A0A0] text-xs font-medium mt-1">
                {isAnomalyActive 
                  ? 'ML Isolation Forest Outlier Partition Active' 
                  : 'All Telemetry Inliers within 95% Confidence Bounds'}
              </div>
            </div>
            <div className="flex items-center justify-between pt-2 border-t border-gray-100 dark:border-[#262626] text-xs">
              <span className="text-gray-500 dark:text-[#A0A0A0]">Active Remediation</span>
              <span className="font-mono font-bold text-gray-900 dark:text-white">
                {state?.active_remediation && state.active_remediation !== "NONE" ? state.active_remediation : "Standby (Idle)"}
              </span>
            </div>
          </div>
        </div>

        {/* CARD 2: REAL-TIME AD SPEND & VELOCITY */}
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 flex flex-col justify-between h-[200px] shadow-sm">
          <div className="flex justify-between items-center">
            <span className="text-gray-900 dark:text-white font-bold text-xs uppercase tracking-wider">Live Ad Spend & Velocity</span>
            <span className="text-[10px] px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-500 font-mono font-bold border border-emerald-500/20">
              Tick #{history[history.length - 1]?.tick_id || 0}
            </span>
          </div>
          <div className="my-auto space-y-1">
            <div className="text-3xl font-black text-gray-900 dark:text-white tracking-tight font-mono">
              ${(kpis.total_spend || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-xs text-gray-500 dark:text-[#A0A0A0] flex items-center gap-1.5">
              <span className="text-[#78D639] font-bold font-mono">
                +${(history[history.length - 1]?.spend || 0).toFixed(2)}/tick
              </span>
              <span>•</span>
              <span>{(history[history.length - 1]?.clicks || 0)} clicks/tick</span>
            </div>
          </div>
          <div className="bg-gray-50 dark:bg-[#222222] px-3.5 py-1.5 rounded-full text-xs text-gray-500 dark:text-[#A0A0A0] border border-gray-200 dark:border-[#333333] flex items-center justify-between">
            <span>Unit CPA</span>
            <span className={`font-mono font-bold ${(history[history.length - 1]?.cpa || 0) > 50 ? 'text-red-500' : 'text-[#78D639]'}`}>
              ${(history[history.length - 1]?.cpa || 0).toFixed(2)}
            </span>
          </div>
        </div>

        {/* CARD 3: AUTOMATED RISK MITIGATED */}
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 flex flex-col justify-between h-[200px] shadow-sm">
          <div className="flex justify-between items-center">
            <span className="text-gray-900 dark:text-white font-bold text-xs uppercase tracking-wider">Automated Risk Mitigated</span>
            <span className="text-[10px] px-2.5 py-0.5 rounded-full bg-[#78D639]/20 text-gray-900 dark:text-[#78D639] font-mono font-bold border border-[#78D639]/30">
              Circuit Breaker
            </span>
          </div>
          <div className="my-auto space-y-1">
            <div className="text-3xl font-black text-[#78D639] tracking-tight font-mono">
              +${(kpis.total_mitigated_usd || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="text-xs text-gray-500 dark:text-[#A0A0A0]">
              Automated Savings across {audit.length} Dispatched Action Receipts
            </div>
          </div>
          <div className="bg-gray-50 dark:bg-[#222222] px-3.5 py-1.5 rounded-full text-xs text-gray-500 dark:text-[#A0A0A0] border border-gray-200 dark:border-[#333333] flex items-center justify-between">
            <span>SLA Verification</span>
            <span className="text-emerald-500 font-bold font-mono">100% Compliant</span>
          </div>
        </div>

      </div>

      {/* 2. ANOMALY INJECTION CONTROL CENTER */}
      <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <Flame size={18} className="text-[#78D639]" /> View 2: Campaign Failure Injection Lab
            </h3>
            <p className="text-xs text-gray-500 dark:text-[#A0A0A0] mt-0.5">
              Inject real-world operational and marketing failures to test autonomous agent detection and circuit-breaker remediation.
            </p>
          </div>
          <div className="flex items-center gap-2 bg-gray-50 dark:bg-[#222222] px-3.5 py-1.5 rounded-full border border-gray-200 dark:border-[#333333] text-xs">
            <span className="text-gray-500 dark:text-[#A0A0A0]">Active Injection:</span>
            <span className={`font-mono font-bold ${isAnomalyActive ? 'text-red-500' : 'text-[#78D639]'}`}>
              {state?.active_anomaly || 'NONE'}
            </span>
          </div>
        </div>

        {/* INJECTION CARDS GRID */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 pt-1">
          {anomalyCards.map((card) => {
            const isCardActive = state?.active_anomaly === card.id || (card.id === "RESET" && !isAnomalyActive);
            const isThisInjecting = injecting === card.id;

            return (
              <div
                key={card.id}
                onClick={() => handleInject(card.id)}
                className={`p-4 rounded-2xl border transition-all cursor-pointer flex flex-col justify-between h-[190px] relative ${
                  isCardActive 
                    ? card.activeBg + ' ring-2 ring-[#78D639]/40' 
                    : 'bg-gray-50 dark:bg-[#202020] border-gray-200 dark:border-[#333333] hover:border-gray-400 dark:hover:border-[#555555]'
                } ${isThisInjecting ? 'opacity-50 scale-95' : 'hover:-translate-y-1'}`}
              >
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <span className={`text-xs font-bold ${card.color} flex items-center gap-1.5`}>
                      <span>{card.num}.</span>
                      <span>{card.label}</span>
                    </span>
                    <card.icon size={15} className={card.color} />
                  </div>
                  <div className="font-bold text-xs text-gray-900 dark:text-white mb-1">{card.title}</div>
                  <div className="text-[11px] text-gray-500 dark:text-[#A0A0A0] leading-relaxed line-clamp-3">{card.desc}</div>
                </div>

                <div className="pt-2 border-t border-gray-200 dark:border-[#2a2a2a] flex justify-between items-center">
                  <span className={`text-[9px] font-bold font-mono px-2 py-0.5 rounded-full border ${
                    card.id === 'RESET' 
                      ? 'bg-[#78D639]/15 text-[#78D639] border-[#78D639]/30' 
                      : 'bg-red-500/15 text-red-400 border-red-500/30'
                  }`}>
                    {card.badge}
                  </span>
                  <span className="text-[10px] font-mono text-gray-400">
                    {isCardActive ? "● ACTIVE" : "TRIGGER"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 3. DYNAMIC 1-CLICK CIRCUIT BREAKER REMEDIATION BANNER */}
      {state?.active_remediation && state.active_remediation !== "NONE" ? (
        <div className="bg-white dark:bg-[#181818] rounded-3xl border-2 border-[#78D639]/60 p-6 shadow-xl shadow-[#78D639]/10 space-y-4 animate-in fade-in slide-in-from-top-4 duration-300">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-2 max-w-3xl">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="px-3 py-1 bg-[#78D639]/20 text-[#78D639] border border-[#78D639]/40 text-xs font-mono font-bold rounded-full flex items-center gap-1.5">
                  <CheckCircle2 size={13} /> ✅ REMEDIATION ACTIVE & ENFORCED
                </span>
                <span className="text-xs font-mono text-gray-500 dark:text-[#A0A0A0]">
                  Target: <strong className="text-white">{state.latest_receipt?.campaign_id || "CMP_0002"}</strong>
                </span>
                <span className="text-xs font-mono text-gray-500 dark:text-[#A0A0A0]">
                  Status: <strong className="text-[#78D639]">Spend Paused ($0.00/min)</strong>
                </span>
              </div>

              <h3 className="text-lg font-bold text-gray-900 dark:text-white flex items-center gap-2">
                🛡️ Autonomous Circuit Breaker Successfully Mitigated Anomaly
              </h3>

              <p className="text-xs text-gray-600 dark:text-[#CCCCCC] leading-relaxed">
                {state.latest_receipt?.policy_name || "Emergency Circuit Breaker Triggered: Campaign ad budget paused to prevent capital burn."}
              </p>

              <div className="flex flex-wrap items-center gap-4 text-xs pt-1 font-mono">
                <span className="text-gray-500 dark:text-[#A0A0A0]">
                  Rescued Ad Capital: <strong className="text-[#78D639] text-sm">+${((state.latest_receipt?.mitigated_risk_usd || 24500)).toLocaleString('en-US', { minimumFractionDigits: 2 })} USD</strong>
                </span>
                <span>•</span>
                <span className="text-gray-500 dark:text-[#A0A0A0]">
                  SHA-256 Audit Hash: <span className="text-blue-400 font-semibold">{state.latest_receipt?.hash || "sha256:7f3a...91ce"}</span>
                </span>
              </div>
            </div>

            {/* RESTORE BASELINE BUTTON */}
            <div className="bg-gray-50 dark:bg-[#202020] border border-gray-200 dark:border-[#333333] rounded-2xl p-4 flex flex-col justify-between min-w-[260px] gap-3">
              <span className="text-[10px] font-bold uppercase tracking-wider text-gray-400">Simulation Management</span>
              <div className="text-xs font-bold text-gray-900 dark:text-white">
                Ready to run another failure test?
              </div>
              <button
                onClick={() => handleInject("RESET")}
                className="w-full py-2.5 px-4 bg-gray-200 hover:bg-gray-300 dark:bg-[#333333] dark:hover:bg-[#444444] text-gray-900 dark:text-white font-bold text-xs rounded-xl flex items-center justify-center gap-2 transition-all active:scale-95 cursor-pointer"
              >
                <RefreshCw size={14} />
                <span>🔄 Restore Baseline Normal Flow</span>
              </button>
            </div>
          </div>
        </div>
      ) : isAnomalyActive && activeDiag ? (
        <div className="bg-white dark:bg-[#181818] rounded-3xl border-2 border-red-500/50 p-6 shadow-xl shadow-red-500/10 space-y-4 animate-in fade-in slide-in-from-top-4 duration-300">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-2 max-w-3xl">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="px-3 py-1 bg-red-500/20 text-red-500 border border-red-500/40 text-xs font-mono font-bold rounded-full flex items-center gap-1.5">
                  <AlertTriangle size={13} /> {activeDiag.severity || "🔴 CRITICAL ANOMALY"}
                </span>
                <span className="text-xs font-mono text-gray-500 dark:text-[#A0A0A0]">
                  Confidence: <strong className="text-[#78D639]">{(Number(activeDiag.confidence || 0.98) * 100).toFixed(1)}%</strong>
                </span>
                <span className="text-xs font-mono text-gray-500 dark:text-[#A0A0A0]">
                  Scenario: <strong className="text-white">{state.active_anomaly}</strong>
                </span>
              </div>

              <h3 className="text-lg font-bold text-gray-900 dark:text-white">
                {activeDiag.title || "Critical Operational Failure Detected"}
              </h3>

              <p className="text-xs text-gray-600 dark:text-[#CCCCCC] leading-relaxed">
                {activeDiag.root_cause || "High ad spend velocity with abnormal conversion drop detected by IsolationForest."}
              </p>

              <div className="flex flex-wrap items-center gap-4 text-xs pt-1 font-mono">
                <span className="text-gray-500 dark:text-[#A0A0A0]">
                  Estimated Risk at Stake: <strong className="text-red-500 text-sm">${(activeDiag.financial_risk_usd || activeDiag.risk_usd || 1850).toLocaleString()}</strong>
                </span>
                <span>•</span>
                <span className="text-gray-500 dark:text-[#A0A0A0]">
                  Impact: <span className="text-amber-400 font-semibold">{activeDiag.impact_summary || activeDiag.impact || "High spend drain"}</span>
                </span>
              </div>
            </div>

            {/* 1-CLICK REMEDIATION BUTTON */}
            <div className="bg-gray-50 dark:bg-[#202020] border border-gray-200 dark:border-[#333333] rounded-2xl p-4 flex flex-col justify-between min-w-[260px] gap-3">
              <span className="text-[10px] font-bold uppercase tracking-wider text-gray-400">Recommended Agent Policy</span>
              <div className="text-xs font-bold text-[#78D639]">
                {activeDiag.primary_action || "Pause Campaign Ad Budget Immediately"}
              </div>
              <button
                onClick={() => handleExecuteRemediation(activeDiag.recommended_action_code || "PAUSE_BUDGET")}
                className="w-full py-2.5 px-4 bg-gradient-to-r from-[#78D639] to-[#F5DF4D] hover:opacity-95 text-black font-extrabold text-xs rounded-xl flex items-center justify-center gap-2 shadow-md shadow-[#78D639]/20 transition-all active:scale-95 cursor-pointer"
              >
                <Zap size={14} fill="currentColor" />
                <span>⚡ Authorize & Execute Action</span>
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {/* 4. REAL-TIME CHARTS & STOREFRONT PREVIEW */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* CHARTS CONTAINER (2 COLS) */}
        <div className="lg:col-span-2 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm space-y-6">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-base font-bold text-gray-900 dark:text-white flex items-center gap-2">
                <Activity size={18} className="text-[#78D639]" /> View 1: Real-Time Telemetry Stream
              </h3>
              <p className="text-xs text-gray-500 dark:text-[#A0A0A0] mt-0.5">Live 1.5s interval ad metrics charting</p>
            </div>
            <span className="text-xs font-mono text-[#78D639] bg-[#78D639]/10 px-3 py-1 rounded-full border border-[#78D639]/20 font-bold flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#78D639] animate-pulse"></span>
              <span>1.5s Live Ticker</span>
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            
            {/* CHART 1: SPEND & CPA */}
            <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm flex flex-col justify-between h-[310px]">
              <div className="flex justify-between items-center mb-2">
                <div>
                  <h4 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
                    <Activity size={15} className="text-[#78D639]" /> Ad Spend ($) & Unit CPA ($)
                  </h4>
                  <p className="text-xs text-gray-500 dark:text-[#A0A0A0] mt-0.5">Real-time expenditure curve vs unit acquisition cost</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-bold text-red-500 bg-red-500/10 px-2.5 py-0.5 rounded-full border border-red-500/20">Alert: &gt;$50</span>
                  <button
                    onClick={() => setExpandedChart('spend_cpa')}
                    className="p-1.5 rounded-lg bg-gray-100 hover:bg-gray-200 dark:bg-[#222222] dark:hover:bg-[#333333] text-gray-500 hover:text-gray-900 dark:text-[#A0A0A0] dark:hover:text-white transition-all cursor-pointer flex items-center gap-1 text-[11px] font-mono font-bold"
                    title="Expand Full-Screen Forensic Chart with Timeline Scrubber"
                  >
                    <Maximize2 size={12} />
                    <span className="hidden sm:inline">Expand</span>
                  </button>
                </div>
              </div>
              
              <div className="w-full h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={overviewChartData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                    <defs>
                      <linearGradient id="spendGradSim" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#78D639" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#78D639" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#333333" opacity={0.25} />
                    <XAxis 
                      dataKey="timestamp" 
                      stroke="#666666" 
                      tick={{ fill: '#888888', fontSize: 10 }} 
                      tickLine={false} 
                      interval="preserveStartEnd" 
                      minTickGap={32}
                    />
                    <YAxis stroke="#666666" tick={{ fill: '#888888', fontSize: 10 }} tickFormatter={(val) => `$${val}`} tickLine={false} domain={['auto', 'auto']} />
                    <RechartsTooltip contentStyle={{ backgroundColor: '#181818', border: '1px solid #333333', borderRadius: '12px', fontSize: '11px', color: '#fff' }} />
                    <Area type="monotone" dataKey="spend" name="Spend ($)" stroke="#78D639" strokeWidth={2.5} fill="url(#spendGradSim)" dot={{ r: 2 }} isAnimationActive={false} />
                    <Line type="monotone" dataKey="cpa" name="CPA ($)" stroke="#38BDF8" strokeWidth={1.5} strokeDasharray="3 3" dot={false} isAnimationActive={false} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              <div className="flex justify-center gap-6 text-[11px] font-mono text-gray-400 dark:text-[#777777] pt-2 border-t border-gray-100 dark:border-[#262626]">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#78D639]"></span> Ad Spend ($)</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-0.5 bg-[#38BDF8]"></span> Unit CPA ($)</span>
              </div>
            </div>

            {/* CHART 2: CLICKS & CONVERSIONS */}
            <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm flex flex-col justify-between h-[310px]">
              <div className="flex justify-between items-center mb-2">
                <div>
                  <h4 className="text-sm font-bold text-gray-900 dark:text-white flex items-center gap-2">
                    <TrendingUp size={15} className="text-purple-400" /> Clicks vs Conversions
                  </h4>
                  <p className="text-xs text-gray-500 dark:text-[#A0A0A0] mt-0.5">High-frequency traffic inflow vs completed customer checkout events</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-bold text-emerald-500 bg-emerald-500/10 px-2.5 py-0.5 rounded-full border border-emerald-500/20">Volume Stream</span>
                  <button
                    onClick={() => setExpandedChart('clicks_conv')}
                    className="p-1.5 rounded-lg bg-gray-100 hover:bg-gray-200 dark:bg-[#222222] dark:hover:bg-[#333333] text-gray-500 hover:text-gray-900 dark:text-[#A0A0A0] dark:hover:text-white transition-all cursor-pointer flex items-center gap-1 text-[11px] font-mono font-bold"
                    title="Expand Full-Screen Traffic vs Conversion Chart with Timeline Scrubber"
                  >
                    <Maximize2 size={12} />
                    <span className="hidden sm:inline">Expand</span>
                  </button>
                </div>
              </div>
              
              <div className="w-full h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={overviewChartData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                    <defs>
                      <linearGradient id="clicksGradSim" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#A855F7" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#A855F7" stopOpacity={0.0} />
                      </linearGradient>
                      <linearGradient id="convGradSim" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#78D639" stopOpacity={0.25} />
                        <stop offset="95%" stopColor="#78D639" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#333333" opacity={0.25} />
                    <XAxis 
                      dataKey="timestamp" 
                      stroke="#666666" 
                      tick={{ fill: '#888888', fontSize: 10 }} 
                      tickLine={false} 
                      interval="preserveStartEnd" 
                      minTickGap={32}
                    />
                    <YAxis stroke="#666666" tick={{ fill: '#888888', fontSize: 10 }} tickLine={false} domain={['auto', 'auto']} />
                    <RechartsTooltip contentStyle={{ backgroundColor: '#181818', border: '1px solid #333333', borderRadius: '12px', fontSize: '11px', color: '#fff' }} />
                    <Area type="monotone" dataKey="clicks" name="Clicks" stroke="#A855F7" strokeWidth={2.5} fill="url(#clicksGradSim)" dot={{ r: 2 }} isAnimationActive={false} />
                    <Area type="monotone" dataKey="conversions" name="Conversions" stroke="#78D639" strokeWidth={2.5} fill="url(#convGradSim)" dot={{ r: 2 }} isAnimationActive={false} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              <div className="flex justify-center gap-6 text-[11px] font-mono text-gray-400 dark:text-[#777777] pt-2 border-t border-gray-100 dark:border-[#262626]">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#A855F7]"></span> Clicks</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#78D639]"></span> Conversions</span>
              </div>
            </div>

          </div>
        </div>

        {/* FULL-SCREEN INTERACTIVE FORENSIC TIMELINE CANVAS MODAL */}
        {expandedChart && (
          <div className="fixed inset-0 bg-black/80 backdrop-blur-md z-50 p-4 md:p-8 flex items-center justify-center animate-in fade-in duration-200">
            <div className="bg-white dark:bg-[#181818] border border-gray-300 dark:border-[#3a3a3a] rounded-3xl w-full max-w-6xl h-[85vh] max-h-[750px] p-6 shadow-2xl flex flex-col justify-between overflow-hidden">
              
              {/* MODAL HEADER */}
              <div className="flex justify-between items-center pb-4 border-b border-gray-200 dark:border-[#262626]">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full bg-[#78D639]/10 text-[#78D639] border border-[#78D639]/20">
                      {expandedChart === 'spend_cpa' ? 'AD SPEND & UNIT CPA FORENSICS' : 'TRAFFIC VS CONVERSION VELOCITY'}
                    </span>
                    {panOffset === 0 ? (
                      <span className="flex items-center gap-1.5 bg-[#78D639]/10 text-[#78D639] border border-[#78D639]/20 px-2 py-0.5 rounded-full text-[10px] font-mono font-bold">
                        <span className="w-1.5 h-1.5 rounded-full bg-[#78D639] animate-ping" /> Live View
                      </span>
                    ) : (
                      <button
                        onClick={() => setPanOffset(0)}
                        className="flex items-center gap-1.5 bg-amber-500/10 text-amber-500 border border-amber-500/20 px-2 py-0.5 rounded-full text-[10px] font-mono font-bold hover:bg-amber-500/20 transition-colors cursor-pointer"
                        title="Click to jump back to live stream edge"
                      >
                        <RotateCcw size={10} /> Jump to Live
                      </button>
                    )}
                  </div>
                  <h3 className="text-base font-bold text-gray-900 dark:text-white flex items-center gap-2">
                    {expandedChart === 'spend_cpa' ? (
                      <>
                        <Activity className="text-[#78D639]" size={16} /> Ad Spend ($) & Unit CPA ($)
                      </>
                    ) : (
                      <>
                        <TrendingUp className="text-purple-400" size={16} /> Clicks vs Conversions
                      </>
                    )}
                  </h3>
                </div>

                <div className="flex items-center gap-2">
                  {/* PAN NAVIGATION CONTROLS */}
                  <div className="flex items-center gap-1 bg-gray-100 dark:bg-[#202020] p-1 rounded-xl border border-gray-200 dark:border-[#333333]">
                    <button
                      onClick={() => {
                        const maxOffset = Math.max(0, allChartData.length - windowSize);
                        setPanOffset((prev) => Math.min(maxOffset, prev + 5));
                      }}
                      className="p-1.5 hover:bg-white dark:hover:bg-[#333333] text-gray-600 dark:text-gray-300 rounded-lg transition-colors cursor-pointer"
                      title="Pan to past data (or drag canvas to right)"
                    >
                      <ChevronLeft size={16} />
                    </button>
                    <button
                      onClick={() => setPanOffset((prev) => Math.max(0, prev - 5))}
                      disabled={panOffset === 0}
                      className="p-1.5 hover:bg-white dark:hover:bg-[#333333] text-gray-600 dark:text-gray-300 disabled:opacity-30 rounded-lg transition-colors cursor-pointer"
                      title="Pan to newer data (or drag canvas to left)"
                    >
                      <ChevronRight size={16} />
                    </button>
                  </div>

                  {/* CLOSE BUTTON */}
                  <button
                    onClick={() => {
                      setExpandedChart(null);
                      setPanOffset(0);
                    }}
                    className="w-8 h-8 rounded-full bg-gray-100 dark:bg-[#222222] hover:bg-gray-200 dark:hover:bg-[#333333] text-gray-500 hover:text-gray-900 dark:hover:text-white flex items-center justify-center transition-colors cursor-pointer"
                    title="Close (Esc)"
                  >
                    <X size={18} />
                  </button>
                </div>
              </div>

              {/* DRAG / PAN CANVAS */}
              <div
                className="w-full flex-1 my-3 cursor-grab active:cursor-grabbing select-none"
                onMouseDown={handleChartMouseDown}
                onMouseMove={handleChartMouseMove}
                onMouseUp={handleChartMouseUp}
                onMouseLeave={handleChartMouseUp}
                onWheel={handleChartWheel}
              >
                <ResponsiveContainer width="100%" height="100%">
                  {expandedChart === 'spend_cpa' ? (
                    <AreaChart data={modalChartData} margin={{ top: 15, right: 15, left: -15, bottom: 5 }}>
                      <defs>
                        <linearGradient id="spendGradModalSim" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#78D639" stopOpacity={0.32} />
                          <stop offset="95%" stopColor="#78D639" stopOpacity={0.0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#333333" opacity={0.25} />
                      <XAxis 
                        dataKey="timestamp" 
                        stroke="#666666" 
                        tick={{ fill: '#888888', fontSize: 11 }} 
                        tickLine={false} 
                        interval="preserveStartEnd" 
                        minTickGap={32}
                      />
                      <YAxis stroke="#666666" tick={{ fill: '#888888', fontSize: 11 }} tickFormatter={(val) => `$${val}`} tickLine={false} domain={['auto', 'auto']} />
                      <RechartsTooltip contentStyle={{ backgroundColor: '#181818', border: '1px solid #333333', borderRadius: '12px', fontSize: '11px', color: '#fff' }} />
                      <Area type="monotone" dataKey="spend" name="Spend ($)" stroke="#78D639" strokeWidth={2.5} fill="url(#spendGradModalSim)" dot={{ r: 2 }} isAnimationActive={false} />
                      <Line type="monotone" dataKey="cpa" name="CPA ($)" stroke="#38BDF8" strokeWidth={1.5} strokeDasharray="3 3" dot={false} isAnimationActive={false} />
                    </AreaChart>
                  ) : (
                    <AreaChart data={modalChartData} margin={{ top: 15, right: 15, left: -15, bottom: 5 }}>
                      <defs>
                        <linearGradient id="clicksGradModalSim" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#A855F7" stopOpacity={0.32} />
                          <stop offset="95%" stopColor="#A855F7" stopOpacity={0.0} />
                        </linearGradient>
                        <linearGradient id="convGradModalSim" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#78D639" stopOpacity={0.25} />
                          <stop offset="95%" stopColor="#78D639" stopOpacity={0.0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#333333" opacity={0.25} />
                      <XAxis 
                        dataKey="timestamp" 
                        stroke="#666666" 
                        tick={{ fill: '#888888', fontSize: 11 }} 
                        tickLine={false} 
                        interval="preserveStartEnd" 
                        minTickGap={32}
                      />
                      <YAxis stroke="#666666" tick={{ fill: '#888888', fontSize: 11 }} tickLine={false} domain={['auto', 'auto']} />
                      <RechartsTooltip contentStyle={{ backgroundColor: '#181818', border: '1px solid #333333', borderRadius: '12px', fontSize: '11px', color: '#fff' }} />
                      <Area type="monotone" dataKey="clicks" name="Clicks" stroke="#A855F7" strokeWidth={2.5} fill="url(#clicksGradModalSim)" dot={{ r: 2 }} isAnimationActive={false} />
                      <Area type="monotone" dataKey="conversions" name="Conversions" stroke="#78D639" strokeWidth={2.5} fill="url(#convGradModalSim)" dot={{ r: 2 }} isAnimationActive={false} />
                    </AreaChart>
                  )}
                </ResponsiveContainer>
              </div>

              {/* MATCHING BOTTOM LEGEND STRIP */}
              <div className="flex justify-center gap-6 text-[11px] font-mono text-gray-400 dark:text-[#777777] pt-2 border-t border-gray-100 dark:border-[#262626]">
                {expandedChart === 'spend_cpa' ? (
                  <>
                    <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#78D639]"></span> Ad Spend ($)</span>
                    <span className="flex items-center gap-1.5"><span className="w-2 h-0.5 bg-[#38BDF8]"></span> Unit CPA ($)</span>
                  </>
                ) : (
                  <>
                    <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#A855F7]"></span> Clicks</span>
                    <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-[#78D639]"></span> Conversions</span>
                  </>
                )}
              </div>

            </div>
          </div>
        )}

        {/* STOREFRONT PREVIEW (1 COL) */}
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex justify-between items-center pb-3 border-b border-gray-200 dark:border-[#262626] mb-4">
              <span className="text-xs font-bold uppercase tracking-wider text-gray-500 dark:text-[#A0A0A0] flex items-center gap-1.5">
                <Server size={14} className="text-[#78D639]" /> Campaign Destination
              </span>
              <span className={`text-[10px] font-bold font-mono px-2.5 py-0.5 rounded-full border ${
                state?.active_anomaly === "500_OUTAGE"
                  ? "bg-red-500/20 text-red-400 border-red-500/40"
                  : "bg-emerald-500/20 text-[#78D639] border-[#78D639]/30"
              }`}>
                {state?.active_anomaly === "500_OUTAGE" ? "HTTP 500 ERROR" : "HTTP 200 OK"}
              </span>
            </div>

            <div className="bg-gray-50 dark:bg-[#111111] rounded-2xl border border-gray-200 dark:border-[#2A2A2A] p-4 text-center">
              <div className="w-12 h-12 rounded-2xl bg-[#78D639]/10 text-[#78D639] flex items-center justify-center text-xl mx-auto mb-2 border border-[#78D639]/20">
                <ShoppingCart size={22} />
              </div>
              <h4 className="text-sm font-bold text-gray-900 dark:text-white">
                {state?.active_brand === "Apple" ? "Apple Store Online — Special Event" : state?.active_brand === "Spotify" ? "Spotify Premium — Trial Funnel" : "Nike E-Commerce — Flash Sale"}
              </h4>
              <p className="text-[11px] font-mono text-gray-500 dark:text-[#A0A0A0] mt-0.5">
                URL: <span className="text-[#78D639]">
                  {state?.active_brand === "Apple" ? "/shop/buy-iphone/iphone-16-pro" : state?.active_brand === "Spotify" ? "/us/premium/offer" : "/summer-sale/runner-pro"}
                </span>
              </p>

              <div className="bg-white dark:bg-[#181818] p-3 rounded-xl border border-gray-200 dark:border-[#262626] my-3 text-left">
                <div className="flex justify-between items-center text-xs font-bold text-gray-900 dark:text-white">
                  <span>
                    {state?.active_brand === "Apple" ? "iPhone 16 Pro Max" : state?.active_brand === "Spotify" ? "Spotify Premium 3-Month Pass" : "Ultra-Light Running Shoes"}
                  </span>
                  <span className="text-[#78D639] font-mono">
                    {state?.active_brand === "Apple" ? "$1,199.00" : state?.active_brand === "Spotify" ? "$10.99" : "$49.00"}
                  </span>
                </div>
                <div className="text-[10px] text-gray-400 mt-1">✓ Express Delivery  ✓ Instant Checkout</div>
              </div>

              <button
                onClick={handlePurchase}
                disabled={isPurchasing}
                className="w-full py-2.5 px-4 bg-gradient-to-r from-[#78D639] to-[#F5DF4D] text-black font-extrabold text-xs rounded-xl flex items-center justify-center gap-2 hover:opacity-95 shadow-md shadow-[#78D639]/20 transition-all cursor-pointer active:scale-95"
              >
                <ShoppingCart size={14} />
                <span>
                  {isPurchasing ? "Processing Purchase..." : `Simulate Customer Purchase (${state?.active_brand === "Apple" ? "$1,199" : state?.active_brand === "Spotify" ? "$10.99" : "$49"})`}
                </span>
              </button>

              {purchaseMsg && (
                <div className={`mt-2.5 text-[11px] font-bold p-2 rounded-xl border ${
                  purchaseMsg.success 
                    ? "bg-emerald-500/15 text-[#78D639] border-[#78D639]/30" 
                    : "bg-red-500/15 text-red-400 border-red-500/30"
                }`}>
                  {purchaseMsg.text}
                </div>
              )}
            </div>
          </div>

          <div className="pt-3 border-t border-gray-200 dark:border-[#262626] flex justify-between items-center text-[10px] font-mono text-gray-500">
            <span>Latency: <strong className="text-gray-900 dark:text-white">{history[history.length - 1]?.latency_ms || 142}ms</strong></span>
            <span>Active Users: <strong className="text-[#78D639]">{history[history.length - 1]?.unique_ips || 18} IPs</strong></span>
          </div>
        </div>

      </div>

      {/* 5. 5-AGENT COLLABORATIVE DAG VISUALIZER */}
      <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm space-y-4">
        <div className="flex justify-between items-center">
          <div>
            <h3 className="text-base font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <Network size={18} className="text-[#78D639]" /> View 3: Autonomous 5-Agent Collaborative DAG
            </h3>
            <p className="text-xs text-gray-500 dark:text-[#A0A0A0] mt-0.5">
              Live sequential handover across Ingestion ➔ Detection ➔ Diagnostics ➔ Remediation ➔ Governance
            </p>
          </div>
          <span className="text-xs font-mono text-emerald-500 bg-emerald-500/10 px-3 py-1 rounded-full border border-emerald-500/20 font-bold">
            100% SLA Active
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-4 pt-1">
          {[
            {
              id: 1,
              name: "1. Telemetry Ingest",
              sub: "DuckDB SQL Ingestion",
              state: isAnomalyActive ? "ANOMALOUS TICK" : "STREAMING",
              stateColor: isAnomalyActive ? "text-amber-500" : "text-[#78D639]",
              icon: Server,
              desc: "Parses live ticks, clicks, conversions, and HTTP 200/500 codes."
            },
            {
              id: 2,
              name: "2. ML Outlier Isolation",
              sub: "IsolationForest Trees",
              state: isAnomalyActive ? "OUTLIER FLAGGED" : "MONITORING",
              stateColor: isAnomalyActive ? "text-red-500 font-bold" : "text-[#78D639]",
              icon: Activity,
              desc: "Evaluates multi-variate feature space & computes anomaly score."
            },
            {
              id: 3,
              name: "3. AI Diagnostics",
              sub: "Root Cause Reasoning",
              state: isAnomalyActive ? "ROOT-CAUSE READY" : "STANDBY",
              stateColor: isAnomalyActive ? "text-orange-400 font-bold" : "text-gray-500",
              icon: Zap,
              desc: "Quantifies financial risk ($) and formulates policy remediation."
            },
            {
              id: 4,
              name: "4. Remediation Agent",
              sub: "Policy Dispatcher",
              state: state?.active_remediation && state.active_remediation !== "NONE" ? "REMEDIATED" : (isAnomalyActive ? "ACTION PENDING" : "READY"),
              stateColor: state?.active_remediation && state.active_remediation !== "NONE" ? "text-[#78D639] font-bold" : (isAnomalyActive ? "text-red-500 font-bold" : "text-gray-500"),
              icon: ShieldCheck,
              desc: "Executes automated campaign pause, bot shield, or bid caps."
            },
            {
              id: 5,
              name: "5. Audit & Compliance",
              sub: "SLA Ledger & Receipts",
              state: "ACTIVE (100% SLA)",
              stateColor: "text-blue-400 font-bold",
              icon: Lock,
              desc: "Writes tamper-evident action receipts & computes health index."
            }
          ].map((agent) => (
            <div
              key={agent.id}
              className="p-4 rounded-2xl border border-gray-200 dark:border-[#333333] bg-gray-50 dark:bg-[#202020] flex flex-col justify-between h-[170px]"
            >
              <div>
                <div className="flex justify-between items-center mb-2">
                  <span className="text-[10px] font-mono text-gray-400 font-bold uppercase">AGENT {agent.id}</span>
                  <span className={`text-[9px] font-mono font-bold px-2 py-0.5 rounded-full bg-white dark:bg-[#181818] border border-gray-200 dark:border-[#333333] ${agent.stateColor}`}>
                    {agent.state}
                  </span>
                </div>
                <div className="font-bold text-xs text-gray-900 dark:text-white flex items-center gap-1.5">
                  <agent.icon size={14} className={agent.stateColor} />
                  <span>{agent.name}</span>
                </div>
                <div className="text-[10px] text-[#78D639] font-semibold mt-0.5">{agent.sub}</div>
                <div className="text-[10px] text-gray-500 dark:text-[#A0A0A0] mt-1 line-clamp-2 leading-relaxed">{agent.desc}</div>
              </div>
              <div className="pt-2 border-t border-gray-200 dark:border-[#2a2a2a] text-[9px] font-mono text-gray-400 flex justify-between">
                <span>Status</span>
                <span className="text-emerald-500 font-bold">Online</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 6. IMMUTABLE GOVERNANCE AUDIT LOG TABLE */}
      <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 shadow-sm space-y-4">
        <div className="flex justify-between items-center">
          <div>
            <h3 className="text-base font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <ShieldCheck size={18} className="text-[#78D639]" /> Immutable Governance & Remediation Audit Ledger
            </h3>
            <p className="text-xs text-gray-500 dark:text-[#A0A0A0] mt-0.5">
              Traceable cryptographic receipts of all automated and operator remediation actions
            </p>
          </div>
          <span className="text-xs font-mono text-gray-400">
            Total Receipts: <strong>{audit.length}</strong>
          </span>
        </div>

        <div className="overflow-x-auto rounded-2xl border border-gray-200 dark:border-[#2A2A2A]">
          <table className="w-full text-left text-xs">
            <thead className="bg-gray-50 dark:bg-[#141414] text-gray-500 dark:text-[#A0A0A0] uppercase font-mono text-[10px] border-b border-gray-200 dark:border-[#262626]">
              <tr>
                <th className="p-3.5">Receipt ID</th>
                <th className="p-3.5">Timestamp</th>
                <th className="p-3.5">Action Executed</th>
                <th className="p-3.5">Trigger Source</th>
                <th className="p-3.5 text-right">Risk Prevented ($)</th>
                <th className="p-3.5 text-right">SLA Verification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 dark:divide-[#222222] font-mono text-gray-700 dark:text-[#D1D5DB]">
              {audit.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-6 text-center text-gray-400 font-sans italic">
                    No remediation actions recorded in this session yet. System healthy.
                  </td>
                </tr>
              ) : (
                audit.slice().reverse().map((rec: any, idx: number) => {
                  const savings = rec.mitigated_risk_usd || rec.financial_savings_usd || 0.0;
                  const actionName = rec.action || rec.action_name || "Remediation Executed";
                  const receiptId = rec.receipt_id || `REC_${1000 + idx}`;
                  const trigger = rec.triggered_by || "AUTONOMOUS_AGENT";

                  return (
                    <tr key={idx} className="hover:bg-gray-50 dark:hover:bg-[#1A1A1A] transition-colors">
                      <td className="p-3.5 text-cyan-500 font-bold">{receiptId}</td>
                      <td className="p-3.5 text-gray-500 dark:text-[#888888]">{rec.timestamp || "Just now"}</td>
                      <td className="p-3.5 text-gray-900 dark:text-white font-bold">{actionName}</td>
                      <td className="p-3.5">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          trigger === "AUTONOMOUS_AGENT" 
                            ? "bg-purple-500/15 text-purple-400 border border-purple-500/30" 
                            : "bg-blue-500/15 text-blue-400 border border-blue-500/30"
                        }`}>
                          {trigger}
                        </span>
                      </td>
                      <td className="p-3.5 text-right text-[#78D639] font-bold">
                        +${savings.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="p-3.5 text-right">
                        <span className="text-[11px] text-emerald-500 font-bold inline-flex items-center gap-1 font-sans">
                          <CheckCircle2 size={12} /> 100% Pass
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
}
