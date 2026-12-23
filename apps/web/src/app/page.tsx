"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { UtensilsCrossed } from "lucide-react";

import { getStoredAccessToken } from "@/lib/auth";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    const token = getStoredAccessToken();
    router.replace(token ? "/genie" : "/login");
  }, [router]);

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-[var(--bg-canvas)] px-6 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--accent-gold)]">
        <UtensilsCrossed className="h-5 w-5" />
      </div>
      <h1 className="mt-4 font-display text-2xl text-[var(--text-primary)]">Twiggy Genie</h1>
      <p className="mt-1 text-sm text-[var(--text-secondary)]">Opening your table...</p>
    </main>
  );
}
