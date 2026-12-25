"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { ArrowDown, ArrowRight, ShieldCheck } from "lucide-react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";

import { API_BASE_URL } from "@/config/constants";

export function HeroSection() {
  const containerRef = useRef<HTMLElement | null>(null);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    void fetch(`${API_BASE_URL}/health`).catch(() => {});
  }, []);

  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start start", "end start"],
  });

  const imageY = useTransform(scrollYProgress, [0, 1], [0, prefersReducedMotion ? 0 : 88]);
  const imageScale = useTransform(scrollYProgress, [0, 1], [1.02, prefersReducedMotion ? 1.02 : 1.09]);
  const contentOpacity = useTransform(scrollYProgress, [0, 0.75], [1, prefersReducedMotion ? 1 : 0.2]);
  const contentY = useTransform(scrollYProgress, [0, 1], [0, prefersReducedMotion ? 0 : -36]);

  return (
    <section
      ref={containerRef}
      aria-label="Hero showcase"
      className="relative flex min-h-[92svh] items-center overflow-hidden bg-[#0E0B09] pt-20 pb-16 sm:min-h-screen sm:pt-24 sm:pb-20"
    >
      {/* Full-bleed atmospheric culinary stage */}
      <motion.div
        style={{ y: imageY, scale: imageScale }}
        className="pointer-events-none absolute inset-0 will-change-transform"
      >
        <Image
          src="/images/landing/hero-feast.jpg"
          alt="Steaming artisanal saffron paneer dum biryani with garlic naan on warm dark walnut"
          fill
          priority
          sizes="100vw"
          className="object-cover object-right md:object-center"
        />
        {/* Left chiaroscuro veil ensures cream editorial text stays high contrast */}
        <div className="absolute inset-0 bg-gradient-to-r from-[#0E0B09] via-[#0E0B09]/85 to-[#0E0B09]/20 lg:via-[#0E0B09]/76 lg:to-transparent" />
        <div className="absolute inset-0 bg-gradient-to-b from-[#0E0B09]/60 via-transparent to-[#0E0B09]" />
      </motion.div>

      <motion.div
        style={{ opacity: contentOpacity, y: contentY }}
        className="relative z-10 mx-auto w-full max-w-7xl px-5 sm:px-8"
      >
        <div className="max-w-2xl">
          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.65, ease: [0.22, 1, 0.36, 1] }}
            className="inline-flex items-center gap-2 rounded-full border border-[#5A4329]/70 bg-[#18130E]/85 px-3.5 py-1.5 text-[11px] font-medium uppercase tracking-[0.18em] text-[var(--accent-gold)] backdrop-blur-xs"
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            <span>From Craving To Creation</span>
          </motion.div>

          <motion.h1
            initial={prefersReducedMotion ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.78, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
            className="mt-6 font-display text-5xl font-semibold leading-[1.03] tracking-tight text-[var(--text-primary)] sm:text-6xl lg:text-[4.6rem]"
          >
            Your cravings.
            <br />
            Genie’s{" "}
            <span className="italic font-medium text-[var(--accent-gold)]">expertise.</span>
          </motion.h1>

          <motion.p
            initial={prefersReducedMotion ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.78, delay: 0.16, ease: [0.22, 1, 0.36, 1] }}
            className="mt-6 max-w-xl text-base leading-relaxed text-[#DCD2C5] sm:text-lg"
          >
            Discover food tailored to your taste, explore restaurants and order through a single
            intelligent conversation.
          </motion.p>

          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.75, delay: 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="mt-9 flex flex-wrap items-center gap-4"
          >
            <Link
              href="/genie"
              className="group inline-flex items-center gap-2.5 rounded-full bg-[var(--accent-gold)] px-7 py-3.5 text-sm font-semibold text-[#14100C] shadow-lg shadow-black/40 transition-all hover:bg-[var(--accent-gold-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)] focus-visible:ring-offset-2 focus-visible:ring-offset-[#0E0B09]"
            >
              <span>Start with Genie</span>
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </Link>

            <a
              href="#plating-sequence"
              className="inline-flex items-center gap-2 rounded-full border border-[var(--border-strong)] bg-[#16120F]/75 px-6 py-3.5 text-sm font-medium text-[var(--text-primary)] backdrop-blur-xs transition-colors hover:border-[var(--accent-gold)]/60 hover:bg-[#1F1914] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
            >
              <span>Explore how it works</span>
              <ArrowDown className="h-4 w-4 text-[var(--accent-gold)]" />
            </a>
          </motion.div>

          {/* Grounded catalog facts matching exact supplied dataset */}
          <motion.dl
            initial={prefersReducedMotion ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.9, delay: 0.36 }}
            className="mt-12 grid max-w-lg grid-cols-3 gap-6 border-t border-[var(--border-subtle)]/80 pt-6"
          >
            <div>
              <dt className="text-[11px] uppercase tracking-[0.14em] text-[var(--text-muted)]">
                Coverage
              </dt>
              <dd className="mt-1 font-display text-xl text-[var(--text-primary)]">6 Cities</dd>
            </div>
            <div>
              <dt className="text-[11px] uppercase tracking-[0.14em] text-[var(--text-muted)]">
                Kitchens
              </dt>
              <dd className="mt-1 font-display text-xl text-[var(--text-primary)]">120 Verified</dd>
            </div>
            <div>
              <dt className="text-[11px] uppercase tracking-[0.14em] text-[var(--text-muted)]">
                Menu Items
              </dt>
              <dd className="mt-1 font-display text-xl text-[var(--text-primary)]">3,000 Dishes</dd>
            </div>
          </motion.dl>
        </div>
      </motion.div>

      {/* Bottom ambient scroll whisper */}
      <a
        href="#plating-sequence"
        aria-label="Scroll to plating experience"
        className="absolute bottom-6 left-1/2 z-10 hidden -translate-x-1/2 flex-col items-center gap-2 text-[10px] uppercase tracking-[0.22em] text-[var(--text-secondary)] transition-colors hover:text-[var(--accent-gold)] md:inline-flex"
      >
        <span>Scroll to Plate</span>
        <span className="h-7 w-px bg-gradient-to-b from-[var(--accent-gold)] to-transparent" />
      </a>
    </section>
  );
}
