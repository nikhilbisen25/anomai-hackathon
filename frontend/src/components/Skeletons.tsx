"use client";

import React from "react";

export function Shimmer({ className = "", style = {} }: { className?: string; style?: React.CSSProperties }) {
  return (
    <div
      style={style}
      className={`relative overflow-hidden bg-gray-200/80 dark:bg-[#202020] rounded-xl animate-pulse before:absolute before:inset-0 before:-translate-x-full before:animate-[shimmer_1.5s_infinite] before:bg-gradient-to-r before:from-transparent before:via-white/20 dark:before:via-[#78D639]/15 before:to-transparent ${className}`}
    />
  );
}

// 1. OVERVIEW DASHBOARD SKELETON
export function OverviewSkeleton() {
  return (
    <div className="px-8 pt-6 pb-12 space-y-8 animate-in fade-in duration-300">
      {/* TOP 5 HERO CARDS */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-5">
        {/* CARD 1 (GRADIENT HERO SKELETON) */}
        <div className="bg-gradient-to-r from-[#78D639]/30 to-[#F5DF4D]/30 rounded-3xl p-1 flex flex-col h-[205px] animate-pulse">
          <div className="px-5 py-3 flex justify-between items-center">
            <div className="w-16 h-3 bg-black/20 rounded-full" />
            <div className="w-14 h-4 bg-black/20 rounded-full" />
          </div>
          <div className="bg-white dark:bg-[#181818] rounded-2xl flex-1 mx-1 mb-1 p-5 flex flex-col justify-between">
            <div className="space-y-2">
              <div className="w-28 h-8 bg-gray-200 dark:bg-[#2a2a2a] rounded-xl" />
              <div className="w-36 h-3 bg-gray-100 dark:bg-[#222222] rounded-full" />
            </div>
            <div className="w-24 h-4 bg-gray-100 dark:bg-[#222222] rounded-full" />
          </div>
        </div>

        {/* CARDS 2 TO 5 */}
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-5 flex flex-col justify-between h-[205px] shadow-sm"
          >
            <div className="flex justify-between items-center">
              <Shimmer className="w-20 h-3" />
              <Shimmer className="w-12 h-4 rounded-full" />
            </div>
            <div className="space-y-2 my-auto">
              <Shimmer className="w-24 h-8" />
              <Shimmer className="w-32 h-3" />
            </div>
            <Shimmer className="w-full h-6 rounded-full" />
          </div>
        ))}
      </div>

      {/* 3 MIDDLE CARDS: DUAL RECHARTS & LIVE SIMULATOR */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* CHART 1 */}
        <div className="lg:col-span-4 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4">
          <div className="flex justify-between items-center">
            <Shimmer className="w-32 h-4" />
            <Shimmer className="w-16 h-4 rounded-full" />
          </div>
          <div className="h-[200px] flex flex-col justify-between py-2">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="w-full h-px bg-gray-100 dark:bg-[#222222]" />
            ))}
            <Shimmer className="w-full h-32 rounded-2xl" />
          </div>
        </div>

        {/* CHART 2 */}
        <div className="lg:col-span-4 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4">
          <div className="flex justify-between items-center">
            <Shimmer className="w-32 h-4" />
            <Shimmer className="w-16 h-4 rounded-full" />
          </div>
          <div className="h-[200px] flex flex-col justify-between py-2">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="w-full h-px bg-gray-100 dark:bg-[#222222]" />
            ))}
            <Shimmer className="w-full h-32 rounded-2xl" />
          </div>
        </div>

        {/* SIMULATOR CARD */}
        <div className="lg:col-span-4 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 flex flex-col justify-between">
          <div className="flex justify-between items-center">
            <Shimmer className="w-28 h-4" />
            <Shimmer className="w-16 h-4 rounded-full" />
          </div>
          <div className="text-center space-y-3 my-4">
            <Shimmer className="w-12 h-12 rounded-2xl mx-auto" />
            <Shimmer className="w-36 h-4 mx-auto" />
            <Shimmer className="w-48 h-3 mx-auto" />
          </div>
          <Shimmer className="w-full h-10 rounded-2xl" />
        </div>
      </div>

      {/* LOWER CHARTS: BIFURCATION & CHANNEL SPEND */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4">
          <Shimmer className="w-40 h-4" />
          <div className="h-52 flex items-center justify-center">
            <div className="w-36 h-36 rounded-full border-8 border-gray-200 dark:border-[#262626] animate-pulse" />
          </div>
        </div>

        <div className="lg:col-span-7 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4">
          <div className="flex justify-between items-center">
            <Shimmer className="w-48 h-4" />
            <Shimmer className="w-24 h-4 rounded-full" />
          </div>
          <div className="h-52 flex items-end justify-between px-4 gap-3">
            {[40, 70, 55, 85, 60].map((h, idx) => (
              <Shimmer key={idx} className="w-12 rounded-xl" style={{ height: `${h}%` }} />
            ))}
          </div>
        </div>
      </div>

      {/* TABLE SKELETON */}
      <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] overflow-hidden p-6 space-y-4 shadow-sm">
        <div className="flex justify-between items-center">
          <div className="flex gap-2">
            <Shimmer className="w-20 h-8 rounded-full" />
            <Shimmer className="w-24 h-8 rounded-full" />
            <Shimmer className="w-28 h-8 rounded-full" />
          </div>
          <Shimmer className="w-64 h-9 rounded-full" />
        </div>

        <div className="space-y-3 pt-2">
          <Shimmer className="w-full h-10 rounded-xl" />
          {[1, 2, 3, 4, 5, 6].map((row) => (
            <div key={row} className="grid grid-cols-12 gap-3 py-2 items-center">
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-1 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-1 h-4" />
              <Shimmer className="col-span-2 h-4" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// 2. ORCHESTRATION TAB SKELETON
export function OrchestrationSkeleton() {
  return (
    <div className="px-8 pt-6 pb-12 space-y-8 animate-in fade-in duration-300">
      {/* TOP 3 HERO CARDS */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-gradient-to-r from-[#78D639]/30 to-[#F5DF4D]/30 rounded-3xl p-1 h-[200px] animate-pulse" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
      </div>

      {/* DAG PIPELINE SKELETON */}
      <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-6">
        <div className="flex justify-between items-center">
          <Shimmer className="w-48 h-5" />
          <Shimmer className="w-36 h-9 rounded-2xl" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((node) => (
            <div
              key={node}
              className="p-5 bg-gray-50 dark:bg-[#202020] rounded-2xl border border-gray-200 dark:border-[#2c2c2c] space-y-3"
            >
              <Shimmer className="w-10 h-10 rounded-xl" />
              <Shimmer className="w-24 h-4" />
              <Shimmer className="w-full h-3" />
            </div>
          ))}
        </div>
      </div>

      {/* SPLIT VIEW: INSPECTOR & TERMINAL */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4">
          <Shimmer className="w-36 h-5" />
          <Shimmer className="w-full h-36 rounded-2xl" />
          <Shimmer className="w-full h-24 rounded-2xl" />
        </div>
        <div className="lg:col-span-7 bg-[#111111] rounded-3xl border border-[#333333] p-6 space-y-4">
          <div className="flex justify-between items-center">
            <Shimmer className="w-32 h-4" />
            <Shimmer className="w-20 h-4 rounded-full" />
          </div>
          <div className="space-y-2 bg-black/60 p-4 rounded-2xl h-[300px]">
            {[1, 2, 3, 4, 5, 6, 7].map((l) => (
              <Shimmer key={l} className="h-3 rounded" style={{ width: `${40 + (l * 8)}%` }} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

// 3. ALERTS & HITL TRIAGE SKELETON
export function AlertsSkeleton() {
  return (
    <div className="px-8 pt-6 pb-12 space-y-8 animate-in fade-in duration-300">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-gradient-to-r from-[#78D639]/30 to-[#F5DF4D]/30 rounded-3xl p-1 h-[200px] animate-pulse" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
      </div>

      <div className="bg-white dark:bg-[#181818] p-4 rounded-3xl border border-gray-300 dark:border-[#3a3a3a] flex justify-between items-center">
        <div className="flex gap-2">
          <Shimmer className="w-32 h-9 rounded-full" />
          <Shimmer className="w-28 h-9 rounded-full" />
          <Shimmer className="w-24 h-9 rounded-full" />
        </div>
        <Shimmer className="w-48 h-9 rounded-2xl" />
      </div>

      <div className="space-y-4">
        {[1, 2, 3].map((item) => (
          <div
            key={item}
            className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4 shadow-sm"
          >
            <div className="flex justify-between items-center">
              <div className="flex gap-3 items-center">
                <Shimmer className="w-10 h-10 rounded-2xl" />
                <div className="space-y-1">
                  <Shimmer className="w-40 h-4" />
                  <Shimmer className="w-24 h-3" />
                </div>
              </div>
              <Shimmer className="w-28 h-6 rounded-full" />
            </div>
            <Shimmer className="w-full h-16 rounded-2xl" />
            <div className="flex justify-end gap-3">
              <Shimmer className="w-28 h-9 rounded-xl" />
              <Shimmer className="w-44 h-9 rounded-xl" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// 4. CAMPAIGNS FLEET SKELETON
export function CampaignsSkeleton() {
  return (
    <div className="px-8 pt-6 pb-12 space-y-8 animate-in fade-in duration-300">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-gradient-to-r from-[#78D639]/30 to-[#F5DF4D]/30 rounded-3xl p-1 h-[200px] animate-pulse" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
      </div>

      <div className="bg-white dark:bg-[#181818] p-4 rounded-3xl border border-gray-300 dark:border-[#3a3a3a] flex justify-between items-center">
        <div className="flex gap-2">
          <Shimmer className="w-24 h-8 rounded-full" />
          <Shimmer className="w-24 h-8 rounded-full" />
          <Shimmer className="w-24 h-8 rounded-full" />
        </div>
        <Shimmer className="w-60 h-8 rounded-full" />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {[1, 2, 3, 4, 5, 6].map((card) => (
          <div
            key={card}
            className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-4 shadow-sm"
          >
            <div className="flex justify-between items-center">
              <Shimmer className="w-32 h-4" />
              <Shimmer className="w-16 h-4 rounded-full" />
            </div>
            <div className="space-y-2">
              <Shimmer className="w-28 h-7" />
              <Shimmer className="w-36 h-3" />
            </div>
            <Shimmer className="w-full h-12 rounded-2xl" />
          </div>
        ))}
      </div>
    </div>
  );
}

// 5. AUDIT LOGS SKELETON
export function AuditSkeleton() {
  return (
    <div className="px-8 pt-6 pb-12 space-y-8 animate-in fade-in duration-300">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-gradient-to-r from-[#78D639]/30 to-[#F5DF4D]/30 rounded-3xl p-1 h-[200px] animate-pulse" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 h-[200px]" />
      </div>

      <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] overflow-hidden p-6 space-y-4 shadow-sm">
        <div className="flex justify-between items-center">
          <div className="flex gap-2">
            <Shimmer className="w-24 h-8 rounded-full" />
            <Shimmer className="w-24 h-8 rounded-full" />
          </div>
          <Shimmer className="w-64 h-9 rounded-full" />
        </div>

        <div className="space-y-3 pt-2">
          <Shimmer className="w-full h-10 rounded-xl" />
          {[1, 2, 3, 4, 5, 6, 7].map((row) => (
            <div key={row} className="grid grid-cols-12 gap-3 py-2.5 items-center">
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-2 h-4" />
              <Shimmer className="col-span-1 h-4" />
              <Shimmer className="col-span-1 h-4" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// 6. SETTINGS SKELETON
export function SettingsSkeleton() {
  return (
    <div className="px-8 pt-6 pb-12 space-y-6 animate-in fade-in duration-300">
      <div className="bg-white dark:bg-[#181818] p-2 rounded-3xl border border-gray-300 dark:border-[#3a3a3a] flex gap-2">
        <Shimmer className="w-36 h-9 rounded-2xl" />
        <Shimmer className="w-40 h-9 rounded-2xl" />
        <Shimmer className="w-36 h-9 rounded-2xl" />
        <Shimmer className="w-36 h-9 rounded-2xl" />
        <Shimmer className="w-40 h-9 rounded-2xl" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-6">
          <Shimmer className="w-24 h-24 rounded-3xl mx-auto" />
          <Shimmer className="w-36 h-5 mx-auto" />
          <Shimmer className="w-full h-24 rounded-2xl" />
        </div>
        <div className="lg:col-span-2 bg-white dark:bg-[#181818] rounded-3xl border border-gray-300 dark:border-[#3a3a3a] p-6 space-y-6">
          <Shimmer className="w-48 h-5" />
          <div className="grid grid-cols-2 gap-4">
            <Shimmer className="h-10 rounded-xl" />
            <Shimmer className="h-10 rounded-xl" />
            <Shimmer className="h-10 rounded-xl" />
            <Shimmer className="h-10 rounded-xl" />
          </div>
          <Shimmer className="w-36 h-10 rounded-xl ml-auto" />
        </div>
      </div>
    </div>
  );
}
