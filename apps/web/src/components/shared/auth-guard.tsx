"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { UtensilsCrossed } from "lucide-react";

import { authActions, useAuthStore } from "@/stores/auth-store";

export function AuthGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { status } = useAuthStore();

  useEffect(() => {
    let active = true;
    void authActions.bootstrap().then((ok) => {
      if (active && !ok) {
        router.replace("/login");
      }
    });
    return () => {
      active = false;
    };
  }, [router]);

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace("/login");
    }
  }, [status, router]);

  if (status !== "authenticated") {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--bg-canvas)] px-6 text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--accent-gold)]">
          <UtensilsCrossed className="h-5 w-5 animate-pulse" />
        </div>
        <p className="mt-4 font-display text-xl text-[var(--text-primary)]">
          Preparing your dining concierge
        </p>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          Verifying your dietary profile & kitchen preferences...
        </p>
      </div>
    );
  }

  return <>{children}</>;
}
