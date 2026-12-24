"use client";

import Image from "next/image";
import Link from "next/link";
import { useRef } from "react";
import { ArrowRight, ChefHat } from "lucide-react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";

export function ClosingSectionAndFooter() {
  const bannerRef = useRef<HTMLElement | null>(null);
  const prefersReducedMotion = useReducedMotion();

  const { scrollYProgress } = useScroll({
    target: bannerRef,
    offset: ["start end", "end start"],
  });

  const bgY = useTransform(scrollYProgress, [0, 1], prefersReducedMotion ? [0, 0] : [-28, 28]);

  return (
    <>
      <section
        ref={bannerRef}
        aria-label="Get started with Twiggy Genie"
        className="relative overflow-hidden border-t border-[var(--border-subtle)] bg-[#0E0B09] py-28 sm:py-36"
      >
        <motion.div
          style={{ y: bgY }}
          className="pointer-events-none absolute inset-0 will-change-transform"
        >
          <Image
            src="/images/landing/closing-feast.jpg"
            alt="Evening saffron rasmalai, rose-pistachio gulab jamun, and spiced masala chai on dark wood"
            fill
            sizes="100vw"
            className="object-cover object-right opacity-85"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#0E0B09] via-[#0E0B09]/85 to-[#0E0B09]/35" />
          <div className="absolute inset-0 bg-gradient-to-t from-[#0E0B09] via-transparent to-[#0E0B09]/70" />
        </motion.div>

        <div className="relative z-10 mx-auto max-w-7xl px-5 sm:px-8">
          <div className="max-w-xl">
            <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
              Your Table Is Waiting
            </p>
            <h2 className="mt-4 font-display text-4xl font-semibold leading-[1.06] tracking-tight text-[var(--text-primary)] sm:text-5xl lg:text-6xl">
              Ready for your{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">
                next great meal?
              </span>
            </h2>
            <p className="mt-5 text-sm leading-relaxed text-[#D8CEC0] sm:text-base">
              Ask in plain English for spicy paneer, quiet Jain comforts, or allergy-safe picks —
              and confirm every order on your terms.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                href="/genie"
                className="group inline-flex items-center gap-2.5 rounded-full bg-[var(--accent-gold)] px-7 py-3.5 text-sm font-semibold text-[#14100C] shadow-lg shadow-black/40 transition-colors hover:bg-[var(--accent-gold-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
              >
                <span>Open Twiggy Genie</span>
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>
              <Link
                href="/restaurants"
                className="inline-flex items-center rounded-full border border-[var(--border-strong)] bg-[#16120F]/80 px-6 py-3.5 text-sm font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent-gold)]/55 hover:bg-[#1F1914]"
              >
                Explore Partner Kitchens
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-[var(--border-subtle)] bg-[#0A0806] py-12">
        <div className="mx-auto flex max-w-7xl flex-col gap-8 px-5 sm:px-8 md:flex-row md:items-center md:justify-between">
          <div>
            <Link href="/" className="inline-flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[#16120F] text-[var(--accent-gold)]">
                <ChefHat className="h-4 w-4" />
              </span>
              <span className="font-display text-base font-semibold text-[var(--text-primary)]">
                Twiggy <span className="italic text-[var(--accent-gold)]">Genie</span>
              </span>
            </Link>
            <p className="mt-2.5 text-xs text-[var(--text-muted)]">
              Serving Bengaluru · Mumbai · Delhi · Hyderabad · Chennai · Pune
            </p>
          </div>

          <nav
            aria-label="Footer navigation"
            className="flex flex-wrap items-center gap-x-7 gap-y-2.5 text-xs text-[var(--text-secondary)]"
          >
            <Link href="/genie" className="hover:text-[var(--accent-gold)]">
              Genie Chat
            </Link>
            <Link href="/restaurants" className="hover:text-[var(--accent-gold)]">
              Restaurants
            </Link>
            <Link href="/orders" className="hover:text-[var(--accent-gold)]">
              My Orders
            </Link>
            <Link href="/profile" className="hover:text-[var(--accent-gold)]">
              Profile &amp; Preferences
            </Link>
            <Link href="/login" className="hover:text-[var(--accent-gold)]">
              Sign In
            </Link>
          </nav>
        </div>
      </footer>
    </>
  );
}
