"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, UtensilsCrossed } from "lucide-react";

import { Button, Card } from "@/components/ui/primitives";
import { parseOAuthCallbackUrl } from "@/lib/auth";
import { authActions } from "@/stores/auth-store";

const inflightByToken = new Map<string, Promise<void>>();

function runOAuthSyncOnce(accessToken: string): Promise<void> {
  const existing = inflightByToken.get(accessToken);
  if (existing) {
    return existing;
  }

  const promise = (async () => {
    await authActions.completeOAuthLogin(accessToken);
    if (typeof window !== "undefined" && (window.location.hash || window.location.search)) {
      window.history.replaceState(null, "", window.location.pathname);
    }
  })().finally(() => {
    inflightByToken.delete(accessToken);
  });

  inflightByToken.set(accessToken, promise);
  return promise;
}

export default function AuthCallbackPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function finalize(): Promise<void> {
      if (authActions.getSnapshot().status === "authenticated") {
        router.replace("/genie");
        return;
      }

      const { accessToken, error: callbackError } = parseOAuthCallbackUrl(
        window.location.hash,
        window.location.search,
      );

      if (callbackError) {
        if (window.location.hash || window.location.search) {
          window.history.replaceState(null, "", window.location.pathname);
        }
        if (!cancelled) {
          setError(callbackError);
        }
        return;
      }

      if (!accessToken) {
        if (!cancelled) {
          setError("No authentication token was returned by Google sign-in.");
        }
        return;
      }

      try {
        await runOAuthSyncOnce(accessToken);
        if (!cancelled) {
          router.replace("/genie");
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Could not complete Google authentication.",
          );
        }
      }
    }

    void finalize();
    return () => {
      cancelled = true;
    };
  }, [router]);

  if (error) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-6">
        <Card className="w-full max-w-md bg-[var(--bg-surface)] p-8 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-[var(--status-danger-soft)] text-[#F2A6A6]">
            <AlertCircle className="h-5 w-5" />
          </div>
          <h1 className="mt-4 font-display text-2xl text-[var(--text-primary)]">
            Sign-in interrupted
          </h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">{error}</p>
          <Button className="mt-6 w-full" onClick={() => router.replace("/login")}>
            Back to Sign In
          </Button>
        </Card>
      </main>
    );
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-[var(--bg-canvas)] px-6 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--accent-gold)]">
        <UtensilsCrossed className="h-5 w-5 animate-pulse" />
      </div>
      <h1 className="mt-4 font-display text-2xl text-[var(--text-primary)]">
        Signing you into Twiggy Genie
      </h1>
      <p className="mt-1 text-sm text-[var(--text-secondary)]">
        Syncing your dining preferences...
      </p>
    </main>
  );
}
