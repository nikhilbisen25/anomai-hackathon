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
      a: "In this build, detection through to a signed remediation receipt completes in under two seconds against the demo dataset: the isolation-forest score, the Gemini root-cause narrative, and the action receipt are all produced in that window. The receipt is the integration contract an ad-platform client would satisfy — outbound calls to Google Ads or Meta are not wired yet, so the pause is recorded and audited rather than dispatched."
    },
    {
      q: "Is human approval required before mitigations are executed?",
      a: "You have full control. In Hybrid Guarded Mode (recommended), routine spend leaks below your burn floor (e.g. <$500/hr) are auto-mitigated immediately. Critical high-stake incidents above the threshold are staged in the Alerts HITL Triage Queue for instant 1-click human verification."
    },
    {
      q: "Which ad platforms and infrastructure are supported?",
      a: "Today the engine ingests four distinct silos — paid media, social, CRM and web analytics — and conforms them into one queryable model. Google Cloud Pub/Sub, BigQuery, Cloud Run, Vertex AI Gemini and the Google Agent Development Kit are wired and running. Ad-platform write-back (Google Ads, Meta), Cloudflare and PagerDuty are designed for behind the action-receipt contract but are not connected in this build."
    },
    {
      q: "How is the audit trail secured, and what are its limits?",
      a: "Every remediation decision generates a receipt containing a 64-character SHA-256 hash, timestamp, executing actor, parameters and the mitigated dollar value, and audit rows can be exported as CSV or JSON. To be precise about the limits: the hash is computed over the receipt but the ledger is not yet chained or externally notarised, so it is tamper-evident per record rather than an append-only proof. No SOC2 audit has been performed."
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
