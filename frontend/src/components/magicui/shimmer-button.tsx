"use client";

import React, { CSSProperties } from "react";

export interface ShimmerButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  shimmerColor?: string;
  shimmerSize?: string;
  borderRadius?: string;
  shimmerDuration?: string;
  background?: string;
  className?: string;
  children?: React.ReactNode;
}

export const ShimmerButton = React.forwardRef<
  HTMLButtonElement,
  ShimmerButtonProps
>(
  (
    {
      shimmerColor = "#78D639",
      shimmerSize = "0.08em",
      shimmerDuration = "2.5s",
      borderRadius = "100px",
      background = "radial-gradient(ellipse 80% 50% at 50% 120%, rgba(145, 246, 83, 0.25), rgba(18, 18, 18, 0.95))",
      className = "",
      children,
      ...props
    },
    ref
  ) => {
    return (
      <button
        style={
          {
            "--spread": "90deg",
            "--shimmer-color": shimmerColor,
            "--radius": borderRadius,
            "--speed": shimmerDuration,
            "--cut": shimmerSize,
            "--bg": background,
          } as CSSProperties
        }
        className={`group relative z-0 flex cursor-pointer items-center justify-center overflow-hidden whitespace-nowrap border border-white/10 px-7 py-3.5 text-white [background:var(--bg)] [border-radius:var(--radius)] dark:text-black transition-all duration-300 hover:scale-105 active:scale-95 shadow-xl shadow-[#78D639]/15 ${className}`}
        ref={ref}
        {...props}
      >
        {/* SPARK */}
        <div className="absolute inset-0 overflow-visible [container-type:size]">
          <div className="absolute inset-0 h-[100cqh] animate-spin [animation-duration:var(--speed)] [aspect-ratio:1] [border-radius:0] [mask:none]">
            <div className="absolute inset-[-100%] w-auto rotate-0 [background:conic-gradient(from_calc(270deg-(var(--spread)*0.5)),transparent_0,var(--shimmer-color)_var(--spread),transparent_var(--spread))] [translate:0_0]" />
          </div>
        </div>

        {/* BACKDROP */}
        <div className="absolute [background:var(--bg)] [border-radius:var(--radius)] [inset:var(--cut)]" />

        {/* CONTENT */}
        <div className="z-10 flex items-center gap-2 font-black text-sm tracking-tight text-white dark:text-black">
          {children}
        </div>
      </button>
    );
  }
);

ShimmerButton.displayName = "ShimmerButton";
