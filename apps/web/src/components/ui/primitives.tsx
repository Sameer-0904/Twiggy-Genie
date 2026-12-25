"use client";

import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from "react";
import { Flame, Loader2 } from "lucide-react";

import type { VegType } from "@/types/api";

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  pill?: boolean;
  loading?: boolean;
}

export function Button({
  variant = "primary",
  size = "md",
  pill = false,
  loading = false,
  disabled,
  className,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  const variants: Record<NonNullable<ButtonProps["variant"]>, string> = {
    primary:
      "bg-[var(--accent-gold)] text-[#14100C] font-semibold hover:bg-[var(--accent-gold-hover)] border border-white/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.32),0_2px_8px_rgba(0,0,0,0.35)]",
    secondary:
      "bg-[#211A15]/95 text-[var(--text-primary)] border border-white/[0.09] shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] hover:bg-[var(--bg-card-hover)] hover:border-white/[0.16]",
    ghost:
      "bg-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-white/[0.06] border border-transparent",
    danger:
      "bg-[var(--status-danger-soft)] text-[#F2A6A6] border border-[#C94A4A]/45 shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] hover:bg-[#C94A4A]/25",
  };

  const sizes: Record<NonNullable<ButtonProps["size"]>, string> = {
    sm: pill ? "px-3.5 py-1.5 text-xs rounded-full gap-1.5" : "px-3 py-1.5 text-xs rounded-xl gap-1.5",
    md: pill ? "px-4.5 py-2 text-sm rounded-full gap-2" : "px-4 py-2 text-sm rounded-xl gap-2",
    lg: pill ? "px-6 py-2.5 text-sm rounded-full gap-2" : "px-5 py-2.5 text-sm rounded-2xl gap-2",
  };

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center transition-all duration-150 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]/70 disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100",
        variants[variant],
        sizes[size],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
      {children}
    </button>
  );
}

export function Card({
  className,
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement> & { children: ReactNode }) {
  return (
    <div
      className={cn(
        "rounded-[20px] border border-white/[0.08] bg-[var(--bg-card)] text-[var(--text-primary)] shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]",
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}

export function Badge({
  tone = "neutral",
  className,
  children,
}: {
  tone?: "neutral" | "gold" | "veg" | "danger" | "egg";
  className?: string;
  children: ReactNode;
}) {
  const tones: Record<string, string> = {
    neutral: "bg-white/5 text-[var(--text-secondary)] border-[var(--border-subtle)]",
    gold: "bg-[var(--accent-gold-soft)] text-[var(--accent-gold)] border-[var(--accent-gold)]/30",
    veg: "bg-[#5B8A5A]/15 text-[#9CC99B] border-[#5B8A5A]/35",
    egg: "bg-[#C98A3A]/15 text-[#E8B872] border-[#C98A3A]/35",
    danger: "bg-[var(--status-danger-soft)] text-[#F2A6A6] border-[#C94A4A]/40",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium backdrop-blur-sm",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function DietMarker({
  vegType,
  jainFriendly = false,
}: {
  vegType: VegType;
  jainFriendly?: boolean;
}) {
  const color =
    vegType === "veg"
      ? "border-[#5B8A5A] text-[#5B8A5A]"
      : vegType === "egg"
        ? "border-[#C98A3A] text-[#C98A3A]"
        : "border-[#B45345] text-[#B45345]";

  const fill =
    vegType === "veg"
      ? "bg-[#5B8A5A]"
      : vegType === "egg"
        ? "bg-[#C98A3A]"
        : "bg-[#B45345]";

  const label =
    vegType === "veg"
      ? jainFriendly
        ? "Vegetarian · Jain-Friendly"
        : "Vegetarian"
      : vegType === "egg"
        ? "Contains Egg"
        : "Non-Vegetarian";

  return (
    <span className="inline-flex items-center gap-1.5" title={label}>
      <span
        className={cn(
          "inline-flex h-4 w-4 items-center justify-center rounded-[3px] border",
          color,
        )}
        aria-label={label}
      >
        <span className={cn("h-2 w-2 rounded-full", fill)} />
      </span>
      {jainFriendly ? (
        <Badge tone="veg" className="px-1.5 py-0 text-[10px]">
          Jain
        </Badge>
      ) : null}
    </span>
  );
}

export function SpiceMeter({ level }: { level: number }) {
  const clamped = Math.max(0, Math.min(5, level));
  if (clamped <= 1) {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
        <Flame className="h-3 w-3 text-[#786D60]" />
        Mild
      </span>
    );
  }
  return (
    <span
      className="inline-flex items-center gap-1 text-[11px] text-[var(--text-secondary)]"
      title={`Spice level ${clamped}/5`}
    >
      <Flame
        className={cn(
          "h-3 w-3",
          clamped >= 4 ? "text-[#D9704A]" : "text-[var(--accent-gold)]",
        )}
      />
      <span>{clamped >= 4 ? "Spicy" : clamped === 3 ? "Medium" : "Gentle"}</span>
    </span>
  );
}
