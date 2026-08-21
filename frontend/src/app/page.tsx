"use client";

import { LandingNavbar } from "@/components/landing/Navbar";
import { LandingHero } from "@/components/landing/HeroSection";
import { AnimatedBeamSection } from "@/components/landing/AnimatedBeamSection";
import { LandingBentoGrid } from "@/components/landing/BentoGrid";
import { LandingHowItWorks } from "@/components/landing/HowItWorks";
import { LandingRoiCalculator } from "@/components/landing/RoiCalculator";
import { LandingComparisonTable } from "@/components/landing/ComparisonTable";
import { LandingFaq } from "@/components/landing/FaqSection";
import { LandingCta } from "@/components/landing/CtaSection";
import { LandingFooter } from "@/components/landing/Footer";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white selection:bg-[#78D639] selection:text-black font-sans antialiased overflow-x-hidden">
      <LandingNavbar />
      <main>
        <LandingHero />
        <AnimatedBeamSection />
        <LandingBentoGrid />
        <LandingHowItWorks />
        <LandingRoiCalculator />
        <LandingComparisonTable />
        <LandingFaq />
        <LandingCta />
      </main>
      <LandingFooter />
    </div>
  );
}
