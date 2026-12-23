"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck, Sparkles, UtensilsCrossed } from "lucide-react";

import { Button, Card } from "@/components/ui/primitives";
import { ApiRequestError, authApi } from "@/lib/api-client";
import { getStoredAccessToken } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (getStoredAccessToken()) {
      router.replace("/genie");
    }
  }, [router]);

  async function handleGoogleLogin(): Promise<void> {
    setLoading(true);
    setError(null);
    try {
      const redirectTo = `${window.location.origin}/auth/callback`;
      const { url } = await authApi.getGoogleUrl(redirectTo);
      window.location.assign(url);
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setError(err.message);
      } else {
        setError("Unable to initiate Google sign-in right now.");
      }
      setLoading(false);
    }
  }

  return (
    <main className="grid min-h-screen bg-[var(--bg-canvas)] lg:grid-cols-2">
      {/* Left Culinary Brand Panel */}
      <section className="relative hidden flex-col justify-between overflow-hidden border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] p-12 lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-[var(--border-strong)] bg-[var(--bg-card)] text-[var(--accent-gold)]">
            <UtensilsCrossed className="h-5 w-5" />
          </div>
          <div>
            <p className="font-display text-xl tracking-tight text-[var(--text-primary)]">
              Twiggy Genie
            </p>
            <p className="text-[11px] uppercase tracking-[0.18em] text-[var(--text-secondary)]">
              Culinary Concierge
            </p>
          </div>
        </div>

        <div className="my-auto max-w-lg space-y-6">
          <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]">
            <Image
              src="/images/cuisines/biryani.jpg"
              alt="Saffron paneer dum biryani served warm in a clay handi pot"
              width={640}
              height={480}
              className="h-64 w-full object-cover"
            />
          </div>
          <h1 className="font-display text-4xl leading-tight text-[var(--text-primary)]">
            Order effortlessly, tailored to every craving and constraint.
          </h1>
          <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
            Genie discovers kitchens across 6 cities, enforces strict vegetarian, Jain, and
            allergen guardrails before checkout, and confirms every rupee transparently.
          </p>
        </div>

        <div className="flex items-center gap-6 text-xs text-[var(--text-secondary)]">
          <span className="inline-flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[var(--diet-veg)]" />
            Allergen & Diet Verified
          </span>
          <span className="inline-flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-[var(--accent-gold)]" />
            120 Curated Kitchens
          </span>
        </div>
      </section>

      {/* Right Sign-In Card */}
      <section className="flex flex-col items-center justify-center px-6 py-12">
        <Card className="w-full max-w-md border-[var(--border-subtle)] bg-[var(--bg-surface)] p-8">
          <div className="flex items-center gap-3 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-strong)] bg-[var(--bg-card)] text-[var(--accent-gold)]">
              <UtensilsCrossed className="h-4 w-4" />
            </div>
            <span className="font-display text-lg text-[var(--text-primary)]">
              Twiggy Genie
            </span>
          </div>

          <h2 className="mt-4 font-display text-3xl text-[var(--text-primary)] lg:mt-0">
            Sign in to dine
          </h2>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Use your Google account to access your personalized restaurant picks, saved
            addresses, and active orders.
          </p>

          {error ? (
            <div
              role="alert"
              className="mt-5 rounded-lg border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] px-4 py-3 text-xs text-[#F2A6A6]"
            >
              {error}
            </div>
          ) : null}

          <div className="mt-7 space-y-4">
            <Button
              size="lg"
              loading={loading}
              onClick={handleGoogleLogin}
              className="w-full justify-center py-3 text-sm"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                <path
                  fill="currentColor"
                  d="M21.35 11.1h-9.17v2.98h5.27c-.45 2.4-2.55 3.92-5.27 3.92A6 6 0 1 1 16 7.45l2.14-2.14A9 9 0 1 0 12 21c4.97 0 9.15-3.6 9.35-8.9z"
                />
              </svg>
              Continue with Google
            </Button>
          </div>

          <div className="mt-6 border-t border-[var(--border-subtle)] pt-5 text-xs leading-relaxed text-[var(--text-secondary)]">
            Signed-in accounts are strictly isolated per user via Supabase OAuth and verified
            on every cart and order action.
          </div>
        </Card>
      </section>
    </main>
  );
}
