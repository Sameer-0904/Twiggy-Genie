"use client";

import { useEffect } from "react";
import Link from "next/link";
import { CheckCircle2, X } from "lucide-react";

import { cartActions, useCartStore } from "@/stores/cart-store";

function playDeliveryChime(delivered: boolean): void {
  if (typeof window === "undefined") return;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return;
  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtx) return;

  try {
    const ctx = new AudioCtx();
    if (ctx.state === "suspended") {
      void ctx.resume().catch(() => {});
    }
    const notes = delivered ? [523.25, 659.25, 783.99] : [587.33, 739.99];
    const now = ctx.currentTime;
    notes.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + idx * 0.11);
      gain.gain.setValueAtTime(0.001, now + idx * 0.11);
      gain.gain.exponentialRampToValueAtTime(0.07, now + idx * 0.11 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.11 + 0.24);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + idx * 0.11);
      osc.stop(now + idx * 0.11 + 0.26);
    });
    window.setTimeout(() => {
      void ctx.close().catch(() => {});
    }, 900);
  } catch {
    // Graceful no-op when audio context is blocked
  }
}

export function OrderArrivalToast() {
  const { arrivalNotice } = useCartStore();

  useEffect(() => {
    if (!arrivalNotice) return;
    const isDelivered = arrivalNotice.status === "DELIVERED";
    playDeliveryChime(isDelivered);

    if (typeof window !== "undefined" && typeof Notification !== "undefined") {
      if (Notification.permission === "granted") {
        try {
          new Notification(
            isDelivered
              ? `Order Delivered · ${arrivalNotice.restaurantName}`
              : `Rider On The Way · ${arrivalNotice.restaurantName}`,
            {
              body: isDelivered
                ? `Order #${arrivalNotice.orderId} has arrived at your doorstep. Enjoy your meal!`
                : `Your rider picked up #${arrivalNotice.orderId} (~${arrivalNotice.etaMinutes}m away).`,
            },
          );
        } catch {
          // Ignore environments without Notification constructor support
        }
      }
    }

    const prevTitle = typeof document !== "undefined" ? document.title : "";
    if (typeof document !== "undefined" && isDelivered) {
      document.title = `Order Delivered! · ${arrivalNotice.restaurantName}`;
    }

    const timer = window.setTimeout(() => {
      cartActions.dismissArrivalNotice();
    }, 7000);

    return () => {
      window.clearTimeout(timer);
      if (typeof document !== "undefined" && prevTitle && isDelivered) {
        document.title = prevTitle;
      }
    };
  }, [arrivalNotice]);

  if (!arrivalNotice) return null;

  const isDelivered = arrivalNotice.status === "DELIVERED";

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed right-4 top-4 z-50 w-[min(360px,calc(100vw-2rem))] rounded-2xl border border-[#E6AE52]/45 bg-[#1B1510]/95 p-3.5 text-[var(--text-primary)] shadow-[0_18px_46px_rgba(0,0,0,0.58),inset_0_1px_0_rgba(255,255,255,0.08)] backdrop-blur-xl"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/10 bg-[#271F17] text-lg">
          {isDelivered ? (
            <CheckCircle2 className="h-5 w-5 text-[#9CC99B]" />
          ) : (
            <span aria-hidden="true" className="inline-block -scale-x-100">
              🛵
            </span>
          )}
        </div>

        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold text-[var(--accent-gold)]">
            {isDelivered ? "Order Delivered!" : "Rider Is On The Way!"}
          </p>
          <p className="mt-0.5 text-xs leading-snug text-[var(--text-primary)]">
            {isDelivered
              ? `${arrivalNotice.restaurantName} (#${arrivalNotice.orderId}) arrived at your doorstep. Enjoy your meal!`
              : `${arrivalNotice.restaurantName} (#${arrivalNotice.orderId}) picked up · ~${arrivalNotice.etaMinutes}m away.`}
          </p>
          <div className="mt-2 flex items-center gap-3">
            <Link
              href="/orders"
              onClick={() => cartActions.dismissArrivalNotice()}
              className="text-[11px] font-medium text-[var(--accent-gold)] hover:underline"
            >
              View Order →
            </Link>
            <button
              type="button"
              onClick={() => cartActions.dismissArrivalNotice()}
              className="text-[11px] text-[var(--text-muted)] hover:text-[var(--text-secondary)]"
            >
              Dismiss
            </button>
          </div>
        </div>

        <button
          type="button"
          onClick={() => cartActions.dismissArrivalNotice()}
          aria-label="Dismiss notification"
          className="rounded-lg p-1 text-[var(--text-muted)] hover:bg-white/5 hover:text-white"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
