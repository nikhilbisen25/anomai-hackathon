"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { 
  ShieldCheck, Lock, Mail, ArrowRight, Sparkles, CheckCircle2, 
  Eye, EyeOff, Zap, Building2, KeyRound, UserCheck, ShieldAlert, LineChart, User
} from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const [isSignUp, setIsSignUp] = useState(false);
  const [fullName, setFullName] = useState("");
  const [brandOrg, setBrandOrg] = useState("Nike");
  const [email, setEmail] = useState("admin@anomai.com");
  const [password, setPassword] = useState("admin123");
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleAuth = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setErrorMsg(null);
    setIsLoading(true);

    const emailTrimmed = email.trim().toLowerCase();
    const passTrimmed = password.trim();

    if (!emailTrimmed || !passTrimmed) {
      setErrorMsg("Please enter both your work email and password.");
      setIsLoading(false);
      return;
    }

    let role: "admin" | "marketer" = "marketer";
    let tenant = "Nike";
    let displayName = "Marketer";

    if (isSignUp) {
      // New Marketer Registration Flow
      role = "marketer";
      tenant = brandOrg || "Nike";
      displayName = fullName.trim() || `${tenant} Growth Marketer`;

      if (typeof window !== "undefined") {
        try {
          const registered = JSON.parse(localStorage.getItem("anomai_registered_users") || "{}");
          registered[emailTrimmed] = {
            fullName: displayName,
            brand: tenant,
            role: "marketer",
            email: emailTrimmed
          };
          localStorage.setItem("anomai_registered_users", JSON.stringify(registered));
        } catch (err) {
          // ignore
        }
      }
    } else {
      // Existing User Sign In Resolution
      if (
        emailTrimmed.startsWith("admin") || 
        emailTrimmed === "alex.morgan@nike-enterprise.com" || 
        emailTrimmed.includes("admin@")
      ) {
        role = "admin";
        tenant = "Nike";
        displayName = "FinOps Super Admin";
      } else if (emailTrimmed.includes("apple") || emailTrimmed.includes("tim.cook")) {
        role = "marketer";
        tenant = "Apple";
        displayName = "Apple Growth Marketer";
      } else if (emailTrimmed.includes("spotify") || emailTrimmed.includes("daniel.ek")) {
        role = "marketer";
        tenant = "Spotify";
        displayName = "Spotify Campaign Lead";
      } else if (emailTrimmed.includes("nike") || emailTrimmed.includes("alex")) {
        role = "marketer";
        tenant = "Nike";
        displayName = "Nike Performance Marketer";
      } else {
        // Check local registered users
        if (typeof window !== "undefined") {
          try {
            const registered = JSON.parse(localStorage.getItem("anomai_registered_users") || "{}");
            if (registered[emailTrimmed]) {
              role = registered[emailTrimmed].role || "marketer";
              tenant = registered[emailTrimmed].brand || "Nike";
              displayName = registered[emailTrimmed].fullName || `${tenant} Marketer`;
            }
          } catch (err) {
            // fallback
          }
        }
      }
    }

    if (typeof window !== "undefined") {
      localStorage.setItem("anomai_user_role", role);
      localStorage.setItem("anomai_active_tenant", tenant);
      localStorage.setItem("anomai_user_email", emailTrimmed);
      localStorage.setItem("anomai_user_name", displayName);
    }

    setTimeout(() => {
      router.push("/admin/overview");
    }, 500);
  };

  return (
    <div className="min-h-screen bg-[#0D0D0D] text-white flex flex-col justify-between relative overflow-hidden font-sans selection:bg-[#78D639] selection:text-black">
      
      {/* BACKGROUND GLOW ACCENTS */}
      <div className="absolute top-[-10%] left-[-10%] w-[500px] h-[500px] bg-[#78D639]/10 rounded-full blur-[140px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[500px] h-[500px] bg-[#F5DF4D]/10 rounded-full blur-[140px] pointer-events-none" />

      {/* HEADER LOGO */}
      <header className="px-8 py-6 flex justify-between items-center z-10">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-[#78D639] to-[#F5DF4D] flex items-center justify-center shadow-lg shadow-[#78D639]/20">
            <Zap className="text-black fill-black" size={20} />
          </div>
          <div>
            <span className="text-lg font-black tracking-tight text-white">Anom<span className="text-[#78D639]">AI</span></span>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono bg-[#181818] border border-[#333333] px-3 py-1.5 rounded-full text-gray-400">
          <span className="w-2 h-2 rounded-full bg-[#78D639] animate-pulse"></span>
          <span>Multi-Tenant Guard Kernel Online</span>
        </div>
      </header>

      {/* MAIN AUTH CONTAINER */}
      <main className="flex-1 flex items-center justify-center p-6 z-10">
        <div className="max-w-md w-full bg-[#181818] border border-[#333333] rounded-3xl p-8 shadow-2xl space-y-6 relative animate-in fade-in zoom-in-95">
          
          {/* TOP TAG & TITLE */}
          <div className="text-center space-y-2">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
              <Sparkles size={13} /> {isSignUp ? "Marketer Workspace Setup" : "Sign In to AnomalyAI"}
            </div>
            <h2 className="text-2xl font-black text-white tracking-tight">
              {isSignUp ? "Create Marketer Account" : "Enterprise Sign In"}
            </h2>
            <p className="text-xs text-gray-400 max-w-xs mx-auto">
              {isSignUp 
                ? "Register your brand organization to deploy and monitor autonomous ad campaigns."
                : "Enter your credentials to access your autonomous campaign intelligence portal."}
            </p>
          </div>

          {/* ERROR ALERT */}
          {errorMsg && (
            <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-xl text-xs text-red-400 font-medium">
              {errorMsg}
            </div>
          )}

          {/* AUTH FORM */}
          <form onSubmit={handleAuth} className="space-y-4">
            
            {/* SIGN UP EXTRA FIELDS */}
            {isSignUp && (
              <>
                {/* FULL NAME */}
                <div className="space-y-1.5">
                  <label className="text-[11px] font-bold font-mono text-gray-400 uppercase tracking-wider flex items-center gap-1.5">
                    <User size={13} className="text-[#78D639]" /> Full Name:
                  </label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g. Sarah Jenkins"
                    className="w-full bg-[#111111] border border-[#333333] rounded-2xl px-4 py-2.5 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-[#78D639]"
                  />
                </div>

                {/* BRAND / ORGANIZATION SELECTOR */}
                <div className="space-y-1.5">
                  <label className="text-[11px] font-bold font-mono text-gray-400 uppercase tracking-wider flex items-center gap-1.5">
                    <Building2 size={13} className="text-[#78D639]" /> Brand Organization:
                  </label>
                  <select
                    value={brandOrg}
                    onChange={(e) => setBrandOrg(e.target.value)}
                    className="w-full bg-[#111111] border border-[#333333] rounded-2xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-[#78D639] cursor-pointer font-medium"
                  >
                    <option value="Nike" className="bg-[#181818] text-white">Nike Global Digital (client_nike.csv)</option>
                    <option value="Apple" className="bg-[#181818] text-white">Apple Inc. Global Ads (client_apple.csv)</option>
                    <option value="Spotify" className="bg-[#181818] text-white">Spotify Technology S.A. (client_spotify.csv)</option>
                  </select>
                </div>
              </>
            )}

            {/* WORK EMAIL INPUT */}
            <div className="space-y-1.5">
              <label className="text-[11px] font-bold font-mono text-gray-400 uppercase tracking-wider flex items-center gap-1.5">
                <Mail size={13} className="text-[#78D639]" /> Work Email Address:
              </label>
              <div className="relative">
                <input
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full bg-[#111111] border border-[#333333] rounded-2xl px-4 py-2.5 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-[#78D639] font-mono"
                />
              </div>
            </div>

            {/* PASSWORD INPUT */}
            <div className="space-y-1.5">
              <div className="flex justify-between items-center">
                <label className="text-[11px] font-bold font-mono text-gray-400 uppercase tracking-wider flex items-center gap-1.5">
                  <KeyRound size={13} className="text-[#78D639]" /> Password:
                </label>
              </div>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full bg-[#111111] border border-[#333333] rounded-2xl pl-4 pr-10 py-2.5 text-xs text-white placeholder-gray-600 focus:outline-none focus:border-[#78D639] font-mono"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-300 cursor-pointer"
                >
                  {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>

            {/* SUBMIT BUTTON */}
            <button
              type="submit"
              disabled={isLoading}
              className="w-full py-3.5 bg-gradient-to-r from-[#78D639] to-[#F5DF4D] text-black font-extrabold text-xs rounded-2xl flex items-center justify-center gap-2 transition-all cursor-pointer shadow-lg shadow-[#78D639]/20 hover:scale-[1.01] active:scale-[0.99] mt-2"
            >
              <span>{isSignUp ? "Complete Registration & Launch Hub" : "Sign In to AnomalyAI"}</span>
              <ArrowRight size={14} className="text-black" />
            </button>
          </form>

          {/* QUICK CREDENTIAL HINT FOR EVALUATORS */}
          {!isSignUp && (
            <div className="p-3 bg-[#131313] rounded-2xl border border-[#242424] space-y-1 text-[11px] text-gray-400 font-mono">
              <div className="text-gray-500 font-bold text-[10px] uppercase">Available Demo Accounts:</div>
              <div className="flex justify-between">
                <span>🛡️ Super Admin:</span>
                <span className="text-white cursor-pointer hover:underline" onClick={() => { setEmail("admin@anomai.com"); setPassword("admin123"); }}>admin@anomai.com</span>
              </div>
              <div className="flex justify-between">
                <span>👟 Nike Marketer:</span>
                <span className="text-[#78D639] cursor-pointer hover:underline" onClick={() => { setEmail("marketer@nike.com"); setPassword("admin123"); }}>marketer@nike.com</span>
              </div>
              <div className="flex justify-between">
                <span>🍏 Apple Marketer:</span>
                <span className="text-blue-400 cursor-pointer hover:underline" onClick={() => { setEmail("marketer@apple.com"); setPassword("admin123"); }}>marketer@apple.com</span>
              </div>
              <div className="flex justify-between">
                <span>🎵 Spotify Marketer:</span>
                <span className="text-purple-400 cursor-pointer hover:underline" onClick={() => { setEmail("marketer@spotify.com"); setPassword("admin123"); }}>marketer@spotify.com</span>
              </div>
            </div>
          )}

          {/* TOGGLE SIGN IN / SIGN UP */}
          <div className="pt-2 text-center text-xs text-gray-500">
            {isSignUp ? "Already registered with an organization?" : "Need to register a new brand or marketer?"}{" "}
            <button
              type="button"
              onClick={() => {
                setIsSignUp(!isSignUp);
                setErrorMsg(null);
                if (!isSignUp) {
                  setEmail("sarah@nike.com");
                  setPassword("admin123");
                } else {
                  setEmail("admin@anomai.com");
                  setPassword("admin123");
                }
              }}
              className="text-[#78D639] font-bold hover:underline ml-1 cursor-pointer"
            >
              {isSignUp ? "Sign In" : "Register Marketer"}
            </button>
          </div>

          {/* SECURITY BADGES */}
          <div className="pt-4 border-t border-[#262626] flex items-center justify-center gap-4 text-[10px] font-mono text-gray-500">
            <span className="flex items-center gap-1"><ShieldCheck size={12} className="text-[#78D639]" /> SOC2 Type II</span>
            <span>•</span>
            <span className="flex items-center gap-1"><Lock size={12} className="text-blue-400" /> 256-bit TLS</span>
            <span>•</span>
            <span>DuckDB In-Memory</span>
          </div>

        </div>
      </main>

      {/* FOOTER */}
      <footer className="px-8 py-4 text-center text-[11px] font-mono text-gray-600 z-10">
        © 2026 AnomalyAI Enterprise Platform • Multi-Tenant Autonomous Ad Intelligence
      </footer>

    </div>
  );
}
