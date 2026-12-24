"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight, ChefHat, Menu, X } from "lucide-react";

import { getStoredAccessToken } from "@/lib/auth";

const SECTION_LINKS = [
  { href: "#plating-sequence", label: "Plating" },
  { href: "#genie-showcase", label: "Live Demo" },
  { href: "#personalization", label: "Personalization" },
  { href: "#how-it-works", label: "How It Works" },
  { href: "#partner-kitchens", label: "Kitchens" },
];

export function LandingNavbar() {
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [hasSession, setHasSession] = useState(false);

  useEffect(() => {
    const syncAuthAndScroll = () => {
      setHasSession(Boolean(getStoredAccessToken()));
      setScrolled(window.scrollY > 36);
    };
    const initTimer = window.setTimeout(syncAuthAndScroll, 0);
    window.addEventListener("scroll", syncAuthAndScroll, { passive: true });
    return () => {
      window.clearTimeout(initTimer);
      window.removeEventListener("scroll", syncAuthAndScroll);
    };
  }, []);

  return (
    <header
      className={`fixed inset-x-0 top-0 z-50 transition-all duration-300 ${
        scrolled
          ? "border-b border-[var(--border-subtle)] bg-[#0E0B09]/88 backdrop-blur-md"
          : "border-b border-transparent bg-gradient-to-b from-[#0E0B09]/85 via-[#0E0B09]/40 to-transparent"
      }`}
    >
      <div className="mx-auto flex h-18 max-w-7xl items-center justify-between px-5 sm:px-8">
        <Link
          href="/"
          className="flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border-strong)] bg-[#191410] text-[var(--accent-gold)]">
            <ChefHat className="h-5 w-5" />
          </span>
          <span className="leading-none">
            <span className="font-display text-lg font-semibold tracking-tight text-[var(--text-primary)]">
              Twiggy{" "}
            </span>
            <span className="font-display text-lg italic text-[var(--accent-gold)]">Genie</span>
          </span>
        </Link>

        <nav
          aria-label="Landing sections"
          className="hidden items-center gap-7 md:flex"
        >
          {SECTION_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-xs font-medium tracking-wide text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
            >
              {item.label}
            </a>
          ))}
        </nav>

        <div className="hidden items-center gap-3 md:flex">
          <Link
            href={hasSession ? "/restaurants" : "/login"}
            className="rounded-full px-3.5 py-2 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
          >
            {hasSession ? "Browse Kitchens" : "Sign In"}
          </Link>
          <Link
            href="/genie"
            className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-gold)] px-4 py-2 text-xs font-semibold text-[#14100C] shadow-sm transition-colors hover:bg-[var(--accent-gold-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)] focus-visible:ring-offset-2 focus-visible:ring-offset-[#0E0B09]"
          >
            <span>Open Genie</span>
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen((open) => !open)}
          aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
          aria-expanded={mobileOpen}
          className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[#16120F]/90 text-[var(--text-primary)] md:hidden"
        >
          {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>

      {mobileOpen ? (
        <div className="border-t border-[var(--border-subtle)] bg-[#120E0B]/95 px-5 py-4 backdrop-blur-md md:hidden">
          <nav aria-label="Mobile sections" className="flex flex-col space-y-2.5">
            {SECTION_LINKS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-lg px-2 py-1.5 text-sm text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
              >
                {item.label}
              </a>
            ))}
            <div className="flex items-center gap-2.5 pt-2">
              <Link
                href={hasSession ? "/restaurants" : "/login"}
                onClick={() => setMobileOpen(false)}
                className="flex-1 rounded-full border border-[var(--border-strong)] py-2.5 text-center text-xs font-medium text-[var(--text-primary)]"
              >
                {hasSession ? "Kitchens" : "Sign In"}
              </Link>
              <Link
                href="/genie"
                onClick={() => setMobileOpen(false)}
                className="flex-1 rounded-full bg-[var(--accent-gold)] py-2.5 text-center text-xs font-semibold text-[#14100C]"
              >
                Start with Genie
              </Link>
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
