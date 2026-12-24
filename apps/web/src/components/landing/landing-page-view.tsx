"use client";

import { MotionConfig } from "motion/react";

import { ClosingSectionAndFooter } from "@/components/landing/closing-footer";
import { DiscoveryShowcaseSection } from "@/components/landing/discovery-showcase-section";
import { GenieShowcaseSection } from "@/components/landing/genie-showcase-section";
import { HeroSection } from "@/components/landing/hero-section";
import { HowItWorksSection } from "@/components/landing/how-it-works-section";
import { LandingNavbar } from "@/components/landing/landing-navbar";
import { LiveShowcaseSection } from "@/components/landing/live-showcase-section";
import { PlatingSequenceSection } from "@/components/landing/plating-sequence-section";

export function LandingPageView() {
  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen overflow-x-clip bg-[#0E0B09] text-[var(--text-primary)]">
        <LandingNavbar />
        <main>
          <HeroSection />
          <PlatingSequenceSection />
          <GenieShowcaseSection />
          <DiscoveryShowcaseSection />
          <HowItWorksSection />
          <LiveShowcaseSection />
          <ClosingSectionAndFooter />
        </main>
      </div>
    </MotionConfig>
  );
}
