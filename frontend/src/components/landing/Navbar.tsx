"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { Zap, ArrowRight, Menu, X, Sparkles } from "lucide-react";

export function LandingNavbar() {
  const [scrolled, setScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 20);
    };
    window.addEventListener("scroll", handleScroll);
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  return (
    <header className="fixed top-0 left-0 right-0 z-50 px-4 sm:px-6 py-3.5 transition-all duration-300">
      <div
        className={`max-w-5xl mx-auto rounded-full px-5 py-2.5 transition-all duration-300 flex items-center justify-between ${
          scrolled
            ? "bg-[#111111]/90 backdrop-blur-xl border border-[#333333] shadow-2xl shadow-black/60"
            : "bg-[#161616]/75 backdrop-blur-md border border-[#2e2e2e]"
        }`}
      >
        {/* LOGO */}
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-[#78D639] to-[#F5DF4D] flex items-center justify-center shadow-md shadow-[#78D639]/20 group-hover:scale-105 transition-transform">
            <Zap className="text-black fill-black" size={16} />
          </div>
          <div>
            <span className="text-base font-black tracking-tight text-white flex items-center">
              Anom<span className="text-[#78D639]">AI</span>
            </span>
          </div>
        </Link>

        {/* DESKTOP NAV LINKS - LARGER FONT & CLEAR SPACING */}
        <nav className="hidden md:flex items-center gap-8 text-sm font-bold text-gray-300">
          <a href="#architecture" className="hover:text-[#78D639] transition-colors">
            Architecture
          </a>
          <a href="#features" className="hover:text-[#78D639] transition-colors">
            Capabilities
          </a>
          <a href="#how-it-works" className="hover:text-[#78D639] transition-colors">
            How It Works
          </a>
          <a href="#calculator" className="hover:text-[#78D639] transition-colors">
            ROI Calculator
          </a>
          <a href="#comparison" className="hover:text-[#78D639] transition-colors">
            Compare
          </a>
          <a href="#faq" className="hover:text-[#78D639] transition-colors">
            FAQ
          </a>
        </nav>

        {/* ACTION BUTTONS */}
        <div className="hidden sm:flex items-center gap-3">
          <Link
            href="/admin/simulator"
            className="text-xs font-bold text-[#78D639] hover:text-white px-3.5 py-2 rounded-full border border-[#78D639]/30 hover:border-[#78D639] bg-[#78D639]/10 transition-colors flex items-center gap-1.5"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-[#78D639] animate-pulse"></span>
            <span>Live Simulator</span>
          </Link>
          <Link
            href="/admin/overview"
            className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-gradient-to-r from-[#78D639] to-[#F5DF4D] text-black font-black text-xs hover:opacity-90 transition-all shadow-md shadow-[#78D639]/20 hover:scale-105 active:scale-95 cursor-pointer"
          >
            <span>Launch Dashboard</span>
            <ArrowRight size={14} className="text-black font-bold" />
          </Link>
        </div>

        {/* MOBILE MENU TOGGLE */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden p-2 text-gray-300 hover:text-white"
        >
          {mobileMenuOpen ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>

      {/* MOBILE MENU DROPDOWN */}
      {mobileMenuOpen && (
        <div className="md:hidden mt-3 max-w-6xl mx-auto bg-[#181818] border border-[#333333] rounded-3xl p-6 shadow-2xl space-y-4 animate-in fade-in slide-in-from-top-4">
          <nav className="flex flex-col gap-3.5 text-base font-bold text-gray-200">
            <a
              href="#architecture"
              onClick={() => setMobileMenuOpen(false)}
              className="hover:text-[#78D639] py-1"
            >
              Architecture
            </a>
            <a
              href="#features"
              onClick={() => setMobileMenuOpen(false)}
              className="hover:text-[#78D639] py-1"
            >
              Capabilities
            </a>
            <a
              href="#how-it-works"
              onClick={() => setMobileMenuOpen(false)}
              className="hover:text-[#78D639] py-1"
            >
              How It Works
            </a>
            <a
              href="#calculator"
              onClick={() => setMobileMenuOpen(false)}
              className="hover:text-[#78D639] py-1"
            >
              ROI Calculator
            </a>
            <a
              href="#comparison"
              onClick={() => setMobileMenuOpen(false)}
              className="hover:text-[#78D639] py-1"
            >
              Compare
            </a>
            <a
              href="#faq"
              onClick={() => setMobileMenuOpen(false)}
              className="hover:text-[#78D639] py-1"
            >
              FAQ
            </a>
          </nav>
          <div className="pt-4 border-t border-[#262626] flex flex-col gap-3">
            <Link
              href="/login"
              className="w-full text-center py-3 text-sm font-bold text-gray-200 bg-[#222222] rounded-xl"
            >
              Sign In
            </Link>
            <Link
              href="/login"
              className="w-full text-center py-3 text-sm font-black text-black bg-gradient-to-r from-[#78D639] to-[#F5DF4D] rounded-xl shadow-md"
            >
              Launch Dashboard →
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
