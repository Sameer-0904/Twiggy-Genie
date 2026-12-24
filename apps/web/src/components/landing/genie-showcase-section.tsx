"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  ChefHat,
  Clock,
  Plus,
  RotateCcw,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Star,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";

import { DietMarker } from "@/components/ui/primitives";
import { formatInr } from "@/lib/formatters";

interface DemoDish {
  id: string;
  name: string;
  restaurant: string;
  cuisine: string;
  price: number;
  rating: number;
  etaMinutes: number;
  spice: number;
  vegType: "veg" | "egg" | "nonveg";
  jainFriendly: boolean;
  image: string;
}

interface DemoScenario {
  id: string;
  label: string;
  prompt: string;
  traceSteps: string[];
  genieReply: string;
  dishes: DemoDish[];
}

const DEMO_SCENARIOS: DemoScenario[] = [
  {
    id: "spicy-veg",
    label: "Spicy Veg < ₹400",
    prompt: "Find me something spicy, vegetarian and under ₹400.",
    traceSteps: [
      "search_restaurants · city=Bengaluru, veg_only=true, max_dish_price=400",
      "get_menu · filtered min_spice=3, zero allergens matched",
    ],
    genieReply:
      "I checked open vegetarian kitchens nearby and filtered for dishes with crisp heat under ₹400. Tap any plate to preview your simulated order.",
    dishes: [
      {
        id: "demo-1",
        name: "Kadai Paneer",
        restaurant: "Chaat House 49",
        cuisine: "North Indian",
        price: 272,
        rating: 4.9,
        etaMinutes: 26,
        spice: 4,
        vegType: "veg",
        jainFriendly: false,
        image: "/images/dishes/kadai-paneer.jpg",
      },
      {
        id: "demo-2",
        name: "Chilli Paneer",
        restaurant: "Wok & Spice",
        cuisine: "Chinese",
        price: 280,
        rating: 4.7,
        etaMinutes: 24,
        spice: 4,
        vegType: "veg",
        jainFriendly: false,
        image: "/images/dishes/chilli-paneer.jpg",
      },
      {
        id: "demo-3",
        name: "Veg Dum Biryani",
        restaurant: "Deccan Handi",
        cuisine: "Biryani",
        price: 340,
        rating: 4.8,
        etaMinutes: 29,
        spice: 3,
        vegType: "veg",
        jainFriendly: false,
        image: "/images/dishes/veg-dum-biryani.jpg",
      },
    ],
  },
  {
    id: "jain-dinner",
    label: "Strict Jain Safe",
    prompt: "Recommend a Jain-friendly dinner under ₹450.",
    traceSteps: [
      "search_restaurants · jain_only=true, open_only=true",
      "get_menu · jain_friendly=true enforced deterministically",
    ],
    genieReply:
      "Every dish below is strictly verified Jain-friendly — no onion, garlic, or root vegetables — all ready within your ₹450 preference.",
    dishes: [
      {
        id: "demo-4",
        name: "Paneer Butter Masala",
        restaurant: "Tadca Cafe 73",
        cuisine: "North Indian",
        price: 409,
        rating: 4.7,
        etaMinutes: 27,
        spice: 3,
        vegType: "veg",
        jainFriendly: true,
        image: "/images/dishes/paneer-butter-masala.jpg",
      },
      {
        id: "demo-5",
        name: "Dal Makhani",
        restaurant: "Tadca Cafe 73",
        cuisine: "North Indian",
        price: 245,
        rating: 4.6,
        etaMinutes: 25,
        spice: 2,
        vegType: "veg",
        jainFriendly: true,
        image: "/images/dishes/dal-makhani.jpg",
      },
      {
        id: "demo-6",
        name: "Rasmalai",
        restaurant: "Sweet Corner 85",
        cuisine: "Desserts",
        price: 195,
        rating: 4.8,
        etaMinutes: 20,
        spice: 0,
        vegType: "veg",
        jainFriendly: true,
        image: "/images/dishes/rasmalai.jpg",
      },
    ],
  },
  {
    id: "no-peanuts-eta",
    label: "Peanut-Free < 30m",
    prompt: "No peanuts, arriving within 30 minutes.",
    traceSteps: [
      "search_restaurants · max_eta_minutes=30",
      "get_menu · allergen_guard excluded peanut-containing dishes",
    ],
    genieReply:
      "Peanut-containing items were excluded at the guardrail layer. These South Indian and healthy bowls deliver well inside 30 minutes.",
    dishes: [
      {
        id: "demo-7",
        name: "Mysore Masala Dosa",
        restaurant: "Dakshin Tiffin",
        cuisine: "South Indian",
        price: 210,
        rating: 4.8,
        etaMinutes: 21,
        spice: 3,
        vegType: "veg",
        jainFriendly: false,
        image: "/images/dishes/mysore-masala-dosa.jpg",
      },
      {
        id: "demo-8",
        name: "Paneer Tikka Salad",
        restaurant: "Verdant Kitchen",
        cuisine: "Healthy",
        price: 295,
        rating: 4.7,
        etaMinutes: 19,
        spice: 2,
        vegType: "veg",
        jainFriendly: false,
        image: "/images/dishes/paneer-tikka-salad.jpg",
      },
      {
        id: "demo-9",
        name: "Medu Vada",
        restaurant: "Dakshin Tiffin",
        cuisine: "South Indian",
        price: 165,
        rating: 4.6,
        etaMinutes: 18,
        spice: 2,
        vegType: "veg",
        jainFriendly: true,
        image: "/images/dishes/medu-vada.jpg",
      },
    ],
  },
];

export function GenieShowcaseSection() {
  const [scenarioId, setScenarioId] = useState<string>(DEMO_SCENARIOS[0].id);
  const [selectedDishId, setSelectedDishId] = useState<string>(DEMO_SCENARIOS[0].dishes[0].id);
  const [qty, setQty] = useState<number>(1);
  const [stage, setStage] = useState<"cart" | "preview" | "confirmed">("cart");

  const scenario = DEMO_SCENARIOS.find((s) => s.id === scenarioId) ?? DEMO_SCENARIOS[0];
  const selectedDish =
    scenario.dishes.find((d) => d.id === selectedDishId) ?? scenario.dishes[0];

  const subtotal = selectedDish.price * qty;
  const deliveryFee = 40;
  const taxes = Math.round(subtotal * 0.05);
  const total = subtotal + deliveryFee + taxes;

  function handleSelectScenario(next: DemoScenario): void {
    setScenarioId(next.id);
    setSelectedDishId(next.dishes[0].id);
    setQty(1);
    setStage("cart");
  }

  function handlePickDish(dish: DemoDish): void {
    if (selectedDish.id === dish.id) {
      setQty((prev) => Math.min(4, prev + 1));
    } else {
      setSelectedDishId(dish.id);
      setQty(1);
    }
    setStage("cart");
  }

  return (
    <section
      id="genie-showcase"
      aria-label="Interactive Genie demonstration"
      className="border-t border-[var(--border-subtle)] bg-[#110D0A] py-24 sm:py-32"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        {/* Editorial Header */}
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
              Interactive Workspace Preview
            </p>
            <h2 className="mt-3 font-display text-4xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-5xl">
              Converse naturally.{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">
                Verify every step.
              </span>
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-[var(--text-secondary)] sm:text-base">
              Every recommendation flows through typed MCP tools with dietary checks, allergen
              isolation, and explicit order preview confirmation.
            </p>
          </div>

          <div className="inline-flex items-center gap-2 self-start rounded-full border border-[#5A4329]/70 bg-[#1B1510] px-4 py-2 text-xs text-[var(--accent-gold)] lg:self-auto">
            <Sparkles className="h-3.5 w-3.5 shrink-0" />
            <span>Interactive Product Demo · Simulated Data Only</span>
          </div>
        </div>

        {/* Scenario Switcher Tabs */}
        <div
          role="tablist"
          aria-label="Sample Genie conversations"
          className="mt-9 flex flex-wrap gap-2.5"
        >
          {DEMO_SCENARIOS.map((item) => {
            const active = item.id === scenario.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => handleSelectScenario(item)}
                className={`rounded-full border px-4 py-2 text-xs font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)] ${
                  active
                    ? "border-[var(--accent-gold)] bg-[var(--accent-gold)] text-[#14100C]"
                    : "border-[var(--border-subtle)] bg-[#191410] text-[var(--text-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>

        {/* Simulated Workspace Window */}
        <div className="mt-6 overflow-hidden rounded-3xl border border-[var(--border-strong)]/80 bg-[#14100D] shadow-2xl shadow-black/60">
          {/* Top Window Chrome */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[#17120E] px-5 py-3.5">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-[#4A3B2C]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#4A3B2C]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#4A3B2C]" />
              <span className="ml-2 text-xs font-medium text-[var(--text-secondary)]">
                Twiggy Genie · Concierge Preview
              </span>
            </div>
            <span className="rounded-full border border-[var(--border-subtle)] bg-[#1E1812] px-3 py-1 text-[11px] text-[var(--text-muted)]">
              Preview only — zero real charges or DB mutations
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12">
            {/* Left / Center Chat & Dish Cards */}
            <div className="space-y-5 border-b border-[var(--border-subtle)] p-5 sm:p-7 lg:col-span-8 lg:border-b-0 lg:border-r">
              <AnimatePresence mode="wait">
                <motion.div
                  key={scenario.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.16 }}
                  className="space-y-5"
                >
                  {/* User Prompt Bubble */}
                  <div className="flex justify-end">
                    <div className="max-w-lg rounded-2xl rounded-tr-sm border border-[#3B3025] bg-[#251E18] px-4 py-3 text-sm text-[var(--text-primary)]">
                      {scenario.prompt}
                    </div>
                  </div>

                  {/* Whisper-Quiet MCP Tool Trace */}
                  <div className="flex items-start gap-3">
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#4D3B26] bg-[#1C1611] text-[var(--accent-gold)]">
                      <ChefHat className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1 space-y-3">
                      <div className="rounded-2xl border border-[var(--border-subtle)] bg-[#191410] px-4 py-2.5">
                        <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
                          <CheckCircle2 className="h-3.5 w-3.5 text-[#8AB889]" />
                          <span>Checked 2 verified MCP kitchen tools</span>
                        </div>
                        <div className="mt-2 space-y-1 border-t border-[var(--border-subtle)]/70 pt-2">
                          {scenario.traceSteps.map((step) => (
                            <p
                              key={step}
                              className="font-mono-tabular truncate text-[11px] text-[var(--text-muted)]"
                            >
                              {step}
                            </p>
                          ))}
                        </div>
                      </div>

                      <div className="rounded-2xl rounded-tl-sm border border-[#2E251D] bg-[#201A15] px-4 py-3 text-sm leading-relaxed text-[var(--text-primary)]">
                        {scenario.genieReply}
                      </div>

                      {/* Selectable Demo Dish Cards */}
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                        {scenario.dishes.map((dish) => {
                          const isSelected = dish.id === selectedDish.id;
                          return (
                            <div
                              key={dish.id}
                              className={`overflow-hidden rounded-2xl border transition-all ${
                                isSelected
                                  ? "border-[var(--accent-gold)]/80 bg-[#231C15]"
                                  : "border-[var(--border-subtle)] bg-[#1A1511] hover:border-[var(--border-strong)]"
                              }`}
                            >
                              <div className="relative h-28 w-full overflow-hidden">
                                <Image
                                  src={dish.image}
                                  alt={dish.name}
                                  fill
                                  sizes="260px"
                                  className="object-cover"
                                />
                                <div className="absolute inset-0 bg-gradient-to-t from-[#1A1511] via-transparent to-black/25" />
                                <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
                                  <DietMarker vegType={dish.vegType} />
                                  {dish.jainFriendly ? (
                                    <span className="rounded bg-[#1E331F]/90 px-1.5 py-0.5 text-[10px] font-medium text-[#A9D6A8]">
                                      Jain
                                    </span>
                                  ) : null}
                                </div>
                              </div>

                              <div className="p-3">
                                <p className="truncate text-sm font-semibold text-[var(--text-primary)]">
                                  {dish.name}
                                </p>
                                <p className="mt-0.5 truncate text-[11px] text-[var(--text-secondary)]">
                                  {dish.restaurant} · ~{dish.etaMinutes}m
                                </p>

                                <div className="mt-3 flex items-center justify-between">
                                  <span className="font-mono-tabular flex items-center gap-1 text-xs text-[var(--text-primary)]">
                                    {formatInr(dish.price)}
                                    <span className="text-[var(--text-muted)]">·</span>
                                    <Star className="h-3 w-3 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
                                    {dish.rating.toFixed(1)}
                                  </span>
                                  <button
                                    type="button"
                                    onClick={() => handlePickDish(dish)}
                                    aria-label={`Select ${dish.name} in demo`}
                                    className={`inline-flex h-7 w-7 items-center justify-center rounded-full transition-colors ${
                                      isSelected
                                        ? "bg-[var(--accent-gold)] text-[#14100C]"
                                        : "border border-[var(--border-strong)] bg-[#231B14] text-[var(--accent-gold)] hover:bg-[var(--accent-gold)] hover:text-[#14100C]"
                                    }`}
                                  >
                                    {isSelected ? (
                                      <Check className="h-3.5 w-3.5" />
                                    ) : (
                                      <Plus className="h-3.5 w-3.5" />
                                    )}
                                  </button>
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  </div>
                </motion.div>
              </AnimatePresence>
            </div>

            {/* Right Interactive Cart & Simulated Confirmation Sidebar */}
            <div className="flex flex-col justify-between bg-[#120E0B] p-5 sm:p-6 lg:col-span-4">
              <div>
                <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
                  <div className="flex items-center gap-2">
                    <ShoppingBag className="h-4 w-4 text-[var(--accent-gold)]" />
                    <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                      Simulated Cart ({qty})
                    </h3>
                  </div>
                  <span className="font-mono-tabular flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
                    <Clock className="h-3 w-3 text-[var(--accent-gold)]" />
                    ~{selectedDish.etaMinutes}m
                  </span>
                </div>

                <div className="mt-4 flex items-center justify-between gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[#191410] p-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="relative h-12 w-12 shrink-0 overflow-hidden rounded-xl">
                      <Image
                        src={selectedDish.image}
                        alt={selectedDish.name}
                        fill
                        sizes="48px"
                        className="object-cover"
                      />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-[var(--text-primary)]">
                        {selectedDish.name}
                      </p>
                      <p className="truncate text-[11px] text-[var(--text-secondary)]">
                        {selectedDish.restaurant}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      aria-label="Decrease demo quantity"
                      onClick={() => {
                        setQty((q) => Math.max(1, q - 1));
                        setStage("cart");
                      }}
                      className="h-6 w-6 rounded-full border border-[var(--border-subtle)] text-xs text-[var(--text-secondary)] hover:text-white"
                    >
                      -
                    </button>
                    <span className="font-mono-tabular w-4 text-center text-xs text-[var(--text-primary)]">
                      {qty}
                    </span>
                    <button
                      type="button"
                      aria-label="Increase demo quantity"
                      onClick={() => {
                        setQty((q) => Math.min(4, q + 1));
                        setStage("cart");
                      }}
                      className="h-6 w-6 rounded-full border border-[var(--border-subtle)] text-xs text-[var(--text-secondary)] hover:text-white"
                    >
                      +
                    </button>
                  </div>
                </div>

                <div className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-4 text-xs">
                  <div className="flex justify-between text-[var(--text-secondary)]">
                    <span>Subtotal</span>
                    <span className="font-mono-tabular">{formatInr(subtotal)}</span>
                  </div>
                  <div className="flex justify-between text-[var(--text-secondary)]">
                    <span>Delivery Fee</span>
                    <span className="font-mono-tabular">{formatInr(deliveryFee)}</span>
                  </div>
                  <div className="flex justify-between text-[var(--text-secondary)]">
                    <span>Taxes (5%)</span>
                    <span className="font-mono-tabular">{formatInr(taxes)}</span>
                  </div>
                  <div className="flex justify-between border-t border-[var(--border-subtle)] pt-2.5 text-sm font-semibold text-[var(--text-primary)]">
                    <span>Simulated Total</span>
                    <span className="font-mono-tabular text-[var(--accent-gold)]">
                      {formatInr(total)}
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-6 space-y-3">
                {stage === "cart" ? (
                  <button
                    type="button"
                    onClick={() => setStage("preview")}
                    className="flex w-full items-center justify-center gap-2 rounded-full bg-[var(--accent-gold)] py-2.5 text-xs font-semibold text-[#14100C] transition-colors hover:bg-[var(--accent-gold-hover)]"
                  >
                    <span>Preview Order</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                ) : null}

                {stage === "preview" ? (
                  <div className="space-y-3 rounded-2xl border border-[var(--accent-gold)]/50 bg-[#1B1611] p-3.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--accent-gold)]">
                        Explicit Confirmation Step
                      </span>
                      <span className="font-mono-tabular rounded bg-[#2A2016] px-2 py-0.5 text-[10px] text-[var(--accent-gold)]">
                        CNF-DEMO84
                      </span>
                    </div>
                    <p className="text-[11px] leading-relaxed text-[var(--text-secondary)]">
                      No real order is ever placed until the backend validates a fresh confirmation
                      token and your explicit approval.
                    </p>
                    <button
                      type="button"
                      onClick={() => setStage("confirmed")}
                      className="flex w-full items-center justify-center gap-1.5 rounded-full bg-[var(--accent-gold)] py-2 text-xs font-semibold text-[#14100C] hover:bg-[var(--accent-gold-hover)]"
                    >
                      <ShieldCheck className="h-3.5 w-3.5" />
                      <span>Approve Simulation</span>
                    </button>
                  </div>
                ) : null}

                {stage === "confirmed" ? (
                  <div className="space-y-3 rounded-2xl border border-[#5B8A5A]/60 bg-[#5B8A5A]/15 p-3.5">
                    <div className="flex items-center gap-2 text-xs font-semibold text-[#A8D6A7]">
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                      <span>Demo Preview Verified (Simulated Only)</span>
                    </div>
                    <p className="text-[11px] text-[var(--text-secondary)]">
                      Ready to try this against live kitchens and your real profile?
                    </p>
                    <div className="flex gap-2">
                      <Link
                        href="/genie"
                        className="flex-1 rounded-full bg-[var(--accent-gold)] py-2 text-center text-xs font-semibold text-[#14100C] hover:bg-[var(--accent-gold-hover)]"
                      >
                        Open Live Genie
                      </Link>
                      <button
                        type="button"
                        onClick={() => setStage("cart")}
                        aria-label="Reset simulation"
                        className="inline-flex items-center justify-center rounded-full border border-[var(--border-strong)] px-3 py-2 text-xs text-[var(--text-secondary)] hover:text-white"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
