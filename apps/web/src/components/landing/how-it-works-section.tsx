"use client";

import { useRef } from "react";
import { CheckCircle2, ChefHat, MessageCircle, ShieldCheck } from "lucide-react";
import { motion, useReducedMotion, useScroll, useTransform } from "motion/react";

const NARRATIVE_STEPS = [
  {
    step: "01",
    title: "Tell Genie what you crave.",
    body: "Describe your mood, spice preference, Jain or vegetarian needs, budget ceiling, or delivery deadline in one everyday message.",
    icon: MessageCircle,
    artifactLabel: "Natural Intent + Guardrails Extracted",
    artifactPreview: "“Spicy vegetarian under ₹300, arriving in 30 mins, no peanuts”",
  },
  {
    step: "02",
    title: "Explore personalized recommendations.",
    body: "Genie queries authenticated MCP tools across open kitchens, strips declared allergens, validates travel ETAs, and remembers your cart across follow-ups.",
    icon: ChefHat,
    artifactLabel: "Authenticated /mcp Kitchen Discovery",
    artifactPreview: "Chaat House 49 · Kadai Paneer ₹184 · ETA 24 mins · Zero Peanuts",
  },
  {
    step: "03",
    title: "Review and confirm your order.",
    body: "Inspect an itemized order preview with subtotal, delivery fee, and taxes locked to an expiring CNF-* confirmation ID. Nothing places until you say yes.",
    icon: ShieldCheck,
    artifactLabel: "Transactional Preview & Single-Use Approval",
    artifactPreview: "CNF-94A2B1 · Total ₹233 · Ready for your explicit approval",
  },
];

export function HowItWorksSection() {
  const trackRef = useRef<HTMLElement | null>(null);
  const prefersReducedMotion = useReducedMotion();

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start 75%", "end 60%"],
  });

  const spineScale = useTransform(scrollYProgress, [0, 1], [0.05, 1]);

  return (
    <section
      id="how-it-works"
      ref={trackRef}
      aria-label="How Genie works journey"
      className="border-t border-[var(--border-subtle)] bg-[#130F0C] py-24 sm:py-32"
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="max-w-2xl">
          <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
            How Genie Works
          </p>
          <h2 className="mt-3 font-display text-4xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-5xl">
            Three deliberate movements{" "}
            <span className="italic font-medium text-[var(--accent-gold)]">
              before every bite.
            </span>
          </h2>
        </div>

        <div className="relative mt-14 pl-8 sm:pl-12">
          {/* Background guide spine */}
          <div
            aria-hidden="true"
            className="absolute bottom-4 left-3 top-4 w-px bg-[var(--border-subtle)] sm:left-4"
          />
          {/* Scroll-illuminated gold spine */}
          <motion.div
            aria-hidden="true"
            style={{ scaleY: prefersReducedMotion ? 1 : spineScale }}
            className="absolute bottom-4 left-3 top-4 w-px origin-top bg-gradient-to-b from-[var(--accent-gold)] via-[#F0BC67] to-transparent sm:left-4"
          />

          <div className="space-y-12">
            {NARRATIVE_STEPS.map((item, idx) => {
              const Icon = item.icon;
              return (
                <motion.article
                  key={item.step}
                  initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.3 }}
                  transition={{ duration: 0.55, delay: idx * 0.08 }}
                  className="relative grid grid-cols-1 gap-6 rounded-3xl border border-[var(--border-subtle)] bg-[#18130F] p-6 sm:p-8 lg:grid-cols-12 lg:items-center"
                >
                  {/* Node marker */}
                  <span
                    aria-hidden="true"
                    className="absolute -left-[2.15rem] top-8 flex h-7 w-7 items-center justify-center rounded-full border border-[var(--accent-gold)] bg-[#14100D] text-[10px] font-semibold text-[var(--accent-gold)] sm:-left-[2.95rem]"
                  >
                    {item.step}
                  </span>

                  <div className="lg:col-span-7">
                    <div className="inline-flex items-center gap-2 text-xs font-medium text-[var(--accent-gold)]">
                      <Icon className="h-4 w-4" />
                      <span>Step {item.step}</span>
                    </div>
                    <h3 className="mt-2.5 font-display text-2xl font-medium text-[var(--text-primary)] sm:text-3xl">
                      {item.title}
                    </h3>
                    <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
                      {item.body}
                    </p>
                  </div>

                  <div className="rounded-2xl border border-[var(--border-strong)]/60 bg-[#120E0B] p-4 lg:col-span-5">
                    <div className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#8AB889]" />
                      <span>{item.artifactLabel}</span>
                    </div>
                    <p className="font-mono-tabular mt-2.5 text-xs leading-relaxed text-[#EDE3D5]">
                      {item.artifactPreview}
                    </p>
                  </div>
                </motion.article>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
