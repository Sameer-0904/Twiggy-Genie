"use client";

import Image from "next/image";
import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowRight, CheckCircle2, Flame, Leaf, ShieldCheck, Sparkles } from "lucide-react";
import {
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "motion/react";

interface PlatingStage {
  step: string;
  title: string;
  subtitle: string;
  description: string;
  guardrailBadge: string;
  guardrailIcon: "leaf" | "flame" | "shield" | "sparkles" | "check";
  image: string;
  targetProgress: number;
}

const PLATING_STAGES: PlatingStage[] = [
  {
    step: "01",
    title: "The Artisanal Vessel",
    subtitle: "Clean Kitchen Verification",
    description:
      "Every meal begins before cooking starts — Genie checks kitchen hours, city proximity, and dietary constraints before surfacing options.",
    guardrailBadge: "Open Kitchen Check · Bengaluru",
    guardrailIcon: "shield",
    image: "/animations/paneer-biryani/stage-1-bowl.jpg",
    targetProgress: 0.05,
  },
  {
    step: "02",
    title: "Aged Saffron Basmati",
    subtitle: "Dietary Compatibility Verified",
    description:
      "Fragrant long-grain basmati infused with warm saffron threads — filtered strictly for Vegetarian, Jain-Friendly, or Eggetarian profiles.",
    guardrailBadge: "Pure Veg · Zero Meat Cross-Check",
    guardrailIcon: "leaf",
    image: "/animations/paneer-biryani/stage-2-rice.jpg",
    targetProgress: 0.28,
  },
  {
    step: "03",
    title: "Chargrilled Tandoor Paneer",
    subtitle: "Spice Level & Budget Guardrails",
    description:
      "Smoky saffron-spiced paneer folded cleanly onto the rice bed, calibrated to your requested heat level and rupee budget ceiling.",
    guardrailBadge: "Spice Level 3 · Under ₹300 Match",
    guardrailIcon: "flame",
    image: "/animations/paneer-biryani/stage-3-paneer.jpg",
    targetProgress: 0.52,
  },
  {
    step: "04",
    title: "Crisp Birista, Cashews & Mint",
    subtitle: "Zero-Tolerance Allergen Check",
    description:
      "Every garnish ingredient is checked deterministically against your declared allergens — missing allergen metadata is handled conservatively.",
    guardrailBadge: "Peanut-Free Shield Verified",
    guardrailIcon: "sparkles",
    image: "/animations/paneer-biryani/stage-4-garnish.jpg",
    targetProgress: 0.74,
  },
  {
    step: "05",
    title: "Plated & Preview Ready",
    subtitle: "Expiring CNF-* Confirmation Flow",
    description:
      "Finalized with prep + travel ETA and a complete itemized bill. Genie holds every transaction behind explicit approval before ordering.",
    guardrailBadge: "ETA 26 mins · Ready for Approval",
    guardrailIcon: "check",
    image: "/animations/paneer-biryani/stage-5-finished.jpg",
    targetProgress: 0.96,
  },
];

function StageIcon({ kind }: { kind: PlatingStage["guardrailIcon"] }) {
  switch (kind) {
    case "leaf":
      return <Leaf className="h-3.5 w-3.5 text-[#9CC99B]" />;
    case "flame":
      return <Flame className="h-3.5 w-3.5 text-[#E6AE52]" />;
    case "shield":
      return <ShieldCheck className="h-3.5 w-3.5 text-[#E6AE52]" />;
    case "sparkles":
      return <Sparkles className="h-3.5 w-3.5 text-[#E6AE52]" />;
    case "check":
      return <CheckCircle2 className="h-3.5 w-3.5 text-[#9CC99B]" />;
  }
}

export function PlatingSequenceSection() {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const prefersReducedMotion = useReducedMotion();
  const [activeIndex, setActiveIndex] = useState(0);
  const [manualFallbackIndex, setManualFallbackIndex] = useState(4);

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start start", "end end"],
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 170,
    damping: 30,
    mass: 0.25,
  });

  useMotionValueEvent(smoothProgress, "change", (latest) => {
    let nextIdx = 0;
    if (latest >= 0.8) nextIdx = 4;
    else if (latest >= 0.57) nextIdx = 3;
    else if (latest >= 0.34) nextIdx = 2;
    else if (latest >= 0.14) nextIdx = 1;
    setActiveIndex(nextIdx);
  });

  // Additive locked-camera cross-dissolves + micro scale settling across all 5 plating frames
  const opacity2 = useTransform(smoothProgress, [0.1, 0.25], [0, 1]);
  const scale2 = useTransform(smoothProgress, [0.1, 0.28], [1.035, 1]);

  const opacity3 = useTransform(smoothProgress, [0.32, 0.48], [0, 1]);
  const scale3 = useTransform(smoothProgress, [0.32, 0.5], [1.03, 1]);

  const opacity4 = useTransform(smoothProgress, [0.55, 0.72], [0, 1]);
  const scale4 = useTransform(smoothProgress, [0.55, 0.74], [1.025, 1]);

  const opacity5 = useTransform(smoothProgress, [0.78, 0.92], [0, 1]);
  const scale5 = useTransform(smoothProgress, [0.78, 0.94], [1.02, 1]);

  const platterScale = useTransform(smoothProgress, [0, 0.88, 1], [0.97, 1, 0.95]);
  const glowOpacity = useTransform(smoothProgress, [0, 0.4, 0.85, 1], [0.22, 0.48, 0.68, 0.4]);

  const stageLayers = [
    { opacity: 1, scale: 1 },
    { opacity: opacity2, scale: scale2 },
    { opacity: opacity3, scale: scale3 },
    { opacity: opacity4, scale: scale4 },
    { opacity: opacity5, scale: scale5 },
  ];

  function jumpToScrollStage(stage: PlatingStage): void {
    const el = trackRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const docTop = window.scrollY + rect.top;
    const scrollableDistance = Math.max(1, el.offsetHeight - window.innerHeight);
    window.scrollTo({
      top: docTop + scrollableDistance * stage.targetProgress,
      behavior: "smooth",
    });
  }

  const activeStage = PLATING_STAGES[activeIndex];
  const fallbackStage = PLATING_STAGES[manualFallbackIndex];

  return (
    <section
      id="plating-sequence"
      aria-label="Scroll-linked dish assembly sequence"
      className="relative border-t border-[var(--border-subtle)] bg-[#0E0B09]"
    >
      {/* Desktop Sticky Scroll Scrubber (scroll down to plate, scroll up to reverse) */}
      <div
        ref={trackRef}
        className={prefersReducedMotion ? "hidden" : "hidden md:block md:h-[340vh]"}
      >
        <div className="sticky top-0 flex h-screen w-full items-center overflow-hidden pt-16">
          <div className="mx-auto grid w-full max-w-7xl grid-cols-12 items-center gap-10 px-8">
            {/* Left Column: Stage Narrative & Interactive Step Rail */}
            <div className="col-span-5 space-y-6">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
                  Scroll Choreography · Reverse Anytime
                </p>
                <h2 className="mt-3 font-display text-4xl font-semibold leading-[1.08] tracking-tight text-[var(--text-primary)] lg:text-5xl">
                  From empty stoneware{" "}
                  <span className="italic font-medium text-[var(--accent-gold)]">
                    to saffron perfection.
                  </span>
                </h2>
              </div>

              {/* Active Stage Copy */}
              <div className="rounded-3xl border border-[var(--border-subtle)] bg-[#15110E]/90 p-6 shadow-xl shadow-black/40">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tabular text-xs font-semibold text-[var(--accent-gold)]">
                    STAGE {activeStage.step} / 05
                  </span>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[#1E1813] px-3 py-1 text-[11px] text-[var(--text-primary)]">
                    <StageIcon kind={activeStage.guardrailIcon} />
                    {activeStage.guardrailBadge}
                  </span>
                </div>

                <h3 className="mt-3 font-display text-2xl font-medium text-[var(--text-primary)]">
                  {activeStage.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {activeStage.description}
                </p>
              </div>

              {/* Interactive Step Jump Controls */}
              <div
                role="tablist"
                aria-label="Jump to plating stage"
                className="flex flex-wrap gap-2"
              >
                {PLATING_STAGES.map((stage, idx) => {
                  const isCurrent = idx === activeIndex;
                  return (
                    <button
                      key={stage.step}
                      type="button"
                      role="tab"
                      aria-selected={isCurrent}
                      onClick={() => jumpToScrollStage(stage)}
                      className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)] ${
                        isCurrent
                          ? "border-[var(--accent-gold)] bg-[var(--accent-gold)] text-[#14100C]"
                          : "border-[var(--border-subtle)] bg-[#16120F] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      {stage.step} · {stage.title.split(" ").slice(-1)[0]}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Right Column: Locked-Camera 5-Frame Biryani Platter */}
            <div className="col-span-7 flex flex-col items-center justify-center">
              <div className="relative flex w-full max-w-[540px] items-center justify-center">
                {/* Ambient warm amber hearth spotlight */}
                <motion.div
                  aria-hidden="true"
                  style={{ opacity: glowOpacity }}
                  className="pointer-events-none absolute -inset-6 rounded-full bg-[radial-gradient(circle,rgba(230,174,82,0.28)_0%,rgba(230,174,82,0)_68%)] blur-2xl"
                />

                {/* Orbital Progress Ring */}
                <svg
                  aria-hidden="true"
                  viewBox="0 0 100 100"
                  className="pointer-events-none absolute -inset-3 h-[calc(100%+1.5rem)] w-[calc(100%+1.5rem)] -rotate-90"
                >
                  <circle
                    cx="50"
                    cy="50"
                    r="48.5"
                    fill="none"
                    stroke="rgba(230,174,82,0.12)"
                    strokeWidth="0.4"
                  />
                  <motion.circle
                    cx="50"
                    cy="50"
                    r="48.5"
                    fill="none"
                    stroke="#E6AE52"
                    strokeWidth="0.7"
                    strokeLinecap="round"
                    style={{ pathLength: smoothProgress }}
                  />
                </svg>

                {/* Locked-Camera Frame Stack */}
                <motion.div
                  style={{ scale: platterScale }}
                  className="relative aspect-square w-full overflow-hidden rounded-full border border-[var(--border-strong)]/70 bg-[#0E0B09] shadow-2xl shadow-black/70 will-change-transform"
                >
                  {PLATING_STAGES.map((stage, idx) => {
                    const motionProps = stageLayers[idx];
                    return (
                      <motion.div
                        key={stage.step}
                        style={
                          idx === 0
                            ? undefined
                            : {
                                opacity: motionProps.opacity,
                                scale: motionProps.scale,
                              }
                        }
                        className="absolute inset-0 will-change-transform"
                      >
                        <Image
                          src={stage.image}
                          alt={`Plating stage ${stage.step}: ${stage.title}`}
                          fill
                          priority={idx <= 1}
                          loading="eager"
                          sizes="540px"
                          className="object-cover"
                        />
                      </motion.div>
                    );
                  })}

                  <div className="pointer-events-none absolute inset-0 rounded-full ring-1 ring-inset ring-white/10" />
                </motion.div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Mobile & Reduced-Motion Interactive Fallback */}
      <div className={prefersReducedMotion ? "py-20" : "py-20 md:hidden"}>
        <div className="mx-auto max-w-4xl px-5 sm:px-8">
          <div className="text-center">
            <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
              Plating Craft &amp; Safety
            </p>
            <h2 className="mt-3 font-display text-3xl font-semibold text-[var(--text-primary)] sm:text-4xl">
              Built with verified care{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">
                from bowl to finish.
              </span>
            </h2>
          </div>

          <div className="mt-8 flex flex-col items-center gap-6">
            <div className="relative aspect-square w-full max-w-sm overflow-hidden rounded-full border border-[var(--border-strong)] bg-[#14100D] shadow-2xl">
              <Image
                src={fallbackStage.image}
                alt={`Stage ${fallbackStage.step}: ${fallbackStage.title}`}
                fill
                sizes="384px"
                className="object-cover"
              />
            </div>

            <div className="flex flex-wrap justify-center gap-2">
              {PLATING_STAGES.map((stage, idx) => (
                <button
                  key={stage.step}
                  type="button"
                  onClick={() => setManualFallbackIndex(idx)}
                  className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors ${
                    idx === manualFallbackIndex
                      ? "border-[var(--accent-gold)] bg-[var(--accent-gold)] text-[#14100C]"
                      : "border-[var(--border-subtle)] bg-[#16120F] text-[var(--text-secondary)]"
                  }`}
                >
                  {stage.step} · {stage.title.split(" ").slice(-1)[0]}
                </button>
              ))}
            </div>

            <div className="w-full max-w-xl rounded-3xl border border-[var(--border-subtle)] bg-[#15110E] p-5 text-center">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[#1E1813] px-3 py-1 text-[11px] text-[var(--text-primary)]">
                <StageIcon kind={fallbackStage.guardrailIcon} />
                {fallbackStage.guardrailBadge}
              </span>
              <h3 className="mt-3 font-display text-2xl font-medium text-[var(--text-primary)]">
                {fallbackStage.title}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)] sm:text-sm">
                {fallbackStage.description}
              </p>
              <div className="mt-4">
                <Link
                  href="/genie"
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent-gold)] hover:underline"
                >
                  <span>Order with Genie</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
