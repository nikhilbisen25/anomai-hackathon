"use client";

import { useState } from "react";
import { ChevronDown, Sparkles, ShieldCheck, HelpCircle } from "lucide-react";

export function LandingFaq() {
  const [openIdx, setOpenIdx] = useState<number | null>(0);

  const faqs = [
    {
      q: "How does AnomalyAI prevent runaway cloud LLM billing spikes?",
      a: "Our zero-waste conditional branching architecture processes 100% of incoming telemetry (50,000+ rows) locally in-memory via DuckDB and Scikit-Learn Isolation Forest trees. 95% of healthy baseline events pass instantly with zero cloud compute cost. Only the 5% statistical outliers branch into Gemini 1.5 root cause diagnostic evaluations."
    },
    {
      q: "How fast does the platform detect and pause a checkout 500 error?",
      a: "From the moment the HTTP 500 checkout anomaly tick appears in telemetry, AnomalyAI calculates the outlier score, diagnoses the root cause, and dispatches an emergency pause API call to Google Ads API v16 or Meta Graph API in an average of 1.4 seconds (compared to a 4.2-hour industry baseline)."
    },
    {
      q: "Is human approval required before mitigations are executed?",
      a: "You have full control. In Hybrid Guarded Mode (recommended), routine spend leaks below your burn floor (e.g. <$500/hr) are auto-mitigated immediately. Critical high-stake incidents above the threshold are staged in the Alerts HITL Triage Queue for instant 1-click human verification."
    },
    {
      q: "Which ad platforms and infrastructure are supported?",
      a: "Out of the box, AnomalyAI connects with Google Ads API v16 (Search, Display, Performance Max), Meta Graph Marketing API (Instagram, Facebook), Cloudflare WAF Bot Shield, Shopify/Custom Checkout Webhooks, TikTok Ads, PagerDuty, and Slack SecOps channels."
    },
    {
      q: "How is SOC2 / FinOps cryptographic non-repudiation guaranteed?",
      a: "Every remediation decision generates an immutable cryptographic receipt containing a 64-character SHA-256 hash nonce, timestamp, executing actor ID, parameters, and rescued dollar value. Audit logs can be exported anytime as SOC2-compliant CSV or JSON dossiers."
    },
    {
      q: "Can we test anomaly simulations safely without modifying live ad accounts?",
      a: "Yes. AnomalyAI includes a dedicated Autonomous Sandbox Mode and Demo Simulation Engine. You can inject synthetic traffic flood scenarios, payment gateway outages, and click fraud attacks across Nike, Apple, and Samsung datasets safely with zero risk to live production campaigns."
    }
  ];

  return (
    <section id="faq" className="py-24 px-4 sm:px-8 bg-[#0D0D0D] relative overflow-hidden text-white">
      
      <div className="max-w-4xl mx-auto space-y-16 relative z-10">
        
        {/* HEADER */}
        <div className="text-center space-y-4">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#78D639]/15 text-[#78D639] border border-[#78D639]/30 text-xs font-mono font-bold">
            <HelpCircle size={14} /> Frequently Asked Questions
          </div>
          <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight">
            Frequently Asked Questions
          </h2>
          <p className="text-sm sm:text-base text-gray-400 max-w-xl mx-auto">
            Everything you need to know about our multi-agent architecture, security, and autonomous budget protection.
          </p>
        </div>

        {/* FAQ ACCORDION */}
        <div className="space-y-4">
          {faqs.map((faq, idx) => {
            const isOpen = openIdx === idx;
            return (
              <div
                key={idx}
                className={`rounded-2xl border transition-all overflow-hidden ${
                  isOpen ? "bg-[#161616] border-[#78D639]/40 shadow-lg shadow-[#78D639]/5" : "bg-[#121212] border-[#262626] hover:border-[#3a3a3a]"
                }`}
              >
                <button
                  onClick={() => setOpenIdx(isOpen ? null : idx)}
                  className="w-full p-6 text-left flex justify-between items-center gap-4 cursor-pointer"
                >
                  <span className="font-bold text-sm sm:text-base text-white">{faq.q}</span>
                  <ChevronDown
                    size={18}
                    className={`text-[#78D639] transition-transform duration-300 flex-shrink-0 ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>

                {isOpen && (
                  <div className="px-6 pb-6 text-xs sm:text-sm text-gray-400 leading-relaxed border-t border-[#222222] pt-4 font-sans animate-in fade-in">
                    {faq.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>

      </div>
    </section>
  );
}
