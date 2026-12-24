"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import {
  Clock,
  IndianRupee,
  Lock,
  MessageSquare,
  ShieldAlert,
  Utensils,
} from "lucide-react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";

const DISCOVERY_PILLARS = [
  {
    id: "diet",
    title: "Strict Dietary & Jain Enforcement",
    subtitle: "Vegetarian, Jain, Eggetarian, Non-Veg",
    description:
      "Every dish check runs deterministically in Python against your profile or turn constraints — keeping Jain selections separate from regular vegetarian dishes.",
    icon: Utensils,
    badge: "Dietary Guardrail Active",
  },
  {
    id: "allergen",
    title: "Zero-Tolerance Allergen Shield",
    subtitle: "Peanuts, Tree Nuts, Dairy, Gluten & More",
    description:
      "Declared allergens are blocked before cart insertion and excluded from recommendations, with conservative handling whenever ingredient metadata is uncertain.",
    icon: ShieldAlert,
    badge: "Allergen Exclusion",
  },
  {
    id: "budget",
    title: "Transparent Pricing & ₹2,000 Gate",
    subtitle: "Subtotal, Delivery & Taxes Up Front",
    description:
      "Order previews calculate full charges before checkout and require explicit secondary confirmation whenever any cart crosses ₹2,000.",
    icon: IndianRupee,
    badge: "High-Value Double Confirm",
  },
  {
    id: "eta",
    title: "Prep + Travel ETA Calculation",
    subtitle: "Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune",
    description:
      "Delivery promises combine actual kitchen prep minutes with Haversine travel distance — and closed kitchens are blocked automatically.",
    icon: Clock,
    badge: "Live Kitchen Availability",
  },
  {
    id: "context",
    title: "Multi-Turn Cart Memory",
    subtitle: "\"Make it two\" · \"Swap for less spicy\"",
    description:
      "Follow-up edits inspect your live cart directly without losing context or repeating unnecessary restaurant searches.",
    icon: MessageSquare,
    badge: "Stateful Turn Continuity",
  },
  {
    id: "injection",
    title: "Untrusted Menu Injection Isolation",
    subtitle: "Deterministic Guardrails Over Prompt Text",
    description:
      "Restaurant descriptions are sanitized and isolated inside untrusted data boundaries so hidden instructions cannot override dietary safety or pricing.",
    icon: Lock,
    badge: "Prompt Injection Sanitized",
  },
];

export function DiscoveryShowcaseSection() {
  const sectionRef = useRef<HTMLElement | null>(null);
  const prefersReducedMotion = useReducedMotion();
  const [activeIdx, setActiveIdx] = useState(0);

  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"],
  });

  const frameY = useTransform(scrollYProgress, [0, 1], prefersReducedMotion ? [0, 0] : [28, -28]);

  return (
    <section
      id="personalization"
      ref={sectionRef}
      aria-label="Personalized food discovery capabilities"
      className="border-t border-[var(--border-subtle)] bg-[#0E0B09] py-24 sm:py-32"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12 lg:gap-16">
          {/* Left Framed Editorial Photography */}
          <motion.div
            style={{ y: frameY }}
            className="relative lg:col-span-6 will-change-transform"
          >
            <div className="relative aspect-[4/3] overflow-hidden rounded-3xl border border-[var(--border-strong)] bg-[#16120F] shadow-2xl shadow-black/50">
              <Image
                src="/images/landing/discovery-table.jpg"
                alt="Editorial overhead dining spread with golden Jain paneer bowl, black dal, mint chutney, and roasted papad"
                fill
                sizes="(max-width: 1024px) 100vw, 50vw"
                className="object-cover"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#0E0B09]/85 via-transparent to-transparent" />

              <div className="absolute inset-x-5 bottom-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[var(--border-strong)]/70 bg-[#14100D]/88 px-4 py-3 backdrop-blur-md">
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--accent-gold)]">
                    {DISCOVERY_PILLARS[activeIdx].badge}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--text-primary)]">
                    {DISCOVERY_PILLARS[activeIdx].subtitle}
                  </p>
                </div>
                <span className="font-mono-tabular text-xs text-[var(--text-secondary)]">
                  0{activeIdx + 1} / 0{DISCOVERY_PILLARS.length}
                </span>
              </div>
            </div>
          </motion.div>

          {/* Right Editorial Typographic List */}
          <div className="lg:col-span-6">
            <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
              Curated Safety &amp; Taste
            </p>
            <h2 className="mt-3 font-display text-4xl font-semibold leading-[1.08] tracking-tight text-[var(--text-primary)] sm:text-5xl">
              Tailored to your{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">exact table.</span>
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-[var(--text-secondary)] sm:text-base">
              Personalization inside Genie isn’t guesswork in a prompt. Dietary rules, allergens,
              budget thresholds, and travel ETAs are enforced deterministically across every tool
              call.
            </p>

            <div className="mt-8 divide-y divide-[var(--border-subtle)] border-y border-[var(--border-subtle)]">
              {DISCOVERY_PILLARS.map((pillar, idx) => {
                const Icon = pillar.icon;
                const isActive = idx === activeIdx;
                return (
                  <button
                    key={pillar.id}
                    type="button"
                    onClick={() => setActiveIdx(idx)}
                    className={`group flex w-full items-start gap-4 py-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)] ${
                      isActive ? "bg-white/[0.02]" : "hover:bg-white/[0.015]"
                    }`}
                  >
                    <span
                      className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border transition-colors ${
                        isActive
                          ? "border-[var(--accent-gold)]/70 bg-[var(--accent-gold-soft)] text-[var(--accent-gold)]"
                          : "border-[var(--border-subtle)] bg-[#16120F] text-[var(--text-muted)] group-hover:text-[var(--text-secondary)]"
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                    </span>

                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <h3
                          className={`text-sm font-semibold transition-colors ${
                            isActive ? "text-[var(--text-primary)]" : "text-[#CFC4B7]"
                          }`}
                        >
                          {pillar.title}
                        </h3>
                        <span className="font-mono-tabular text-[11px] text-[var(--text-muted)]">
                          0{idx + 1}
                        </span>
                      </div>
                      {isActive ? (
                        <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                          {pillar.description}
                        </p>
                      ) : null}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
