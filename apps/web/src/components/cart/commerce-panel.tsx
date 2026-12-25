"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Minus,
  Plus,
  ShieldAlert,
  ShoppingBag,
  Trash2,
  Users,
  X,
  XCircle,
} from "lucide-react";

import { Badge, Button, Card, DietMarker, cn } from "@/components/ui/primitives";
import { HIGH_VALUE_THRESHOLD_INR } from "@/config/constants";
import { groupCartsApi } from "@/lib/api-client";
import { resolveFoodImage } from "@/lib/food-images";
import { ORDER_STEPS, formatDietLabel, formatInr, formatTimestampTime } from "@/lib/formatters";
import { useAuthStore } from "@/stores/auth-store";
import { cartActions, useCartStore } from "@/stores/cart-store";
import { genieActions } from "@/stores/genie-store";
import type { GroupCartResponse } from "@/types/api";

interface CommercePanelProps {
  onCloseDrawer?: () => void;
  showClose?: boolean;
}

export function CommercePanel({ onCloseDrawer, showClose = false }: CommercePanelProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { profile } = useAuthStore();
  const {
    cart,
    mutating,
    pendingMutationCount,
    orderMutating,
    preview,
    highValueConfirmRequiredStep,
    activeOrder,
    error,
    orderError,
    conflictDishPending,
  } = useCartStore();
  const isSyncingCart = pendingMutationCount > 0;

  const [countdownSeconds, setCountdownSeconds] = useState<number | null>(null);
  const [groupSession, setGroupSession] = useState<GroupCartResponse | null>(null);
  const [groupLoading, setGroupLoading] = useState(false);
  const [groupCopied, setGroupCopied] = useState(false);
  const previewExpiry = preview?.expires_at ?? null;

  async function handleStartGroupOrder(): Promise<void> {
    setGroupLoading(true);
    try {
      const created = await groupCartsApi.create({
        title: cart?.restaurant ? `${cart.restaurant.name} Group` : "Group Feast",
        restaurant_id: cart?.restaurant?.id || null,
      });
      setGroupSession(created);
    } catch {
      // Errors surfaced calmly if user cart unavailable
    } finally {
      setGroupLoading(false);
    }
  }

  async function handleCopyGroupLink(): Promise<void> {
    if (!groupSession || typeof window === "undefined") return;
    const shareUrl = `${window.location.origin}/group/${groupSession.share_code}`;
    await navigator.clipboard.writeText(shareUrl);
    setGroupCopied(true);
    window.setTimeout(() => setGroupCopied(false), 1600);
  }

  useEffect(() => {
    if (!previewExpiry) return;
    const updateTimer = () => {
      const diff = Math.max(
        0,
        Math.floor((new Date(previewExpiry).getTime() - Date.now()) / 1000),
      );
      setCountdownSeconds(diff);
    };
    const initialTick = window.setTimeout(updateTimer, 0);
    const timer = window.setInterval(updateTimer, 1000);
    return () => {
      window.clearTimeout(initialTick);
      window.clearInterval(timer);
    };
  }, [previewExpiry]);

  const secondsLeft = previewExpiry ? countdownSeconds : null;
  const activeStepIdx = activeOrder
    ? ORDER_STEPS.findIndex((s) => s.status === activeOrder.status)
    : -1;

  const riderMeta = (() => {
    switch (activeOrder?.status) {
      case "PLACED":
        return { progress: 12, label: "Order placed · Waiting for kitchen" };
      case "ACCEPTED":
        return { progress: 32, label: "Kitchen accepted · Prep starting" };
      case "PREPARING":
        return { progress: 58, label: "Chef is preparing your dishes" };
      case "OUT_FOR_DELIVERY":
        return { progress: 84, label: "Rider is speeding to your doorstep!" };
      case "DELIVERED":
        return { progress: 100, label: "Arrived! Enjoy your meal" };
      default:
        return { progress: 0, label: "" };
    }
  })();

  function handleHotAndFreshClick(): void {
    genieActions.startNewConversation();
    if (pathname !== "/genie") {
      router.push("/genie");
    }
    onCloseDrawer?.();
    const dietText = profile ? formatDietLabel(profile.diet).toLowerCase() : "vegetarian";
    void genieActions.sendMessage(
      `Find top hot and fresh ${dietText} dishes under 30 minutes near me!`,
    );
  }

  return (
    <aside
      aria-label="Live cart and order status"
      className="flex h-full w-full flex-col overflow-hidden border-l border-[var(--border-subtle)] bg-[#120F0C] xl:rounded-3xl xl:border"
    >
      {showClose ? (
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
          <span className="font-display text-base text-[var(--text-primary)]">
            Cart & Tracker
          </span>
          <button
            type="button"
            onClick={onCloseDrawer}
            aria-label="Close cart drawer"
            className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : null}

      <div className="flex-1 space-y-3.5 overflow-y-auto p-3.5">
        {/* Card 1: Your Cart */}
        <Card className="rounded-2xl border-[var(--border-subtle)] bg-[#191410] p-4">
          <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Your Cart ({cart?.item_count ?? 0})
              </h2>
              {isSyncingCart ? (
                <span className="text-[11px] font-medium text-[var(--accent-gold)]">
                  Syncing...
                </span>
              ) : null}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={groupLoading}
                onClick={() => void handleStartGroupOrder()}
                title="Start shareable group order link"
                className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-[#211A15] px-2.5 py-1 text-[11px] font-medium text-[var(--accent-gold)] shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] transition-all hover:border-[var(--accent-gold)]/50 active:scale-[0.97]"
              >
                <Users className="h-3 w-3" />
                Group Link
              </button>
              {cart && cart.items.length > 0 ? (
                <button
                  type="button"
                  onClick={() => void cartActions.clearCart()}
                  className="text-xs text-[var(--text-secondary)] hover:text-[#F2A6A6]"
                >
                  Clear All
                </button>
              ) : null}
            </div>
          </div>

          {groupSession ? (
            <div className="mt-3 space-y-2 rounded-2xl border border-[var(--accent-gold)]/35 bg-[#15110D] p-3">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-medium text-[var(--accent-gold)]">
                  Group Link Ready ({groupSession.share_code})
                </span>
                <button
                  type="button"
                  onClick={() => void handleCopyGroupLink()}
                  className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-[#211A15] px-2.5 py-0.5 text-[11px] text-[var(--text-primary)]"
                >
                  {groupCopied ? <Check className="h-3 w-3 text-[#9CC99B]" /> : <Copy className="h-3 w-3" />}
                  {groupCopied ? "Copied" : "Copy"}
                </button>
              </div>
              <Link
                href={`/group/${groupSession.share_code}`}
                onClick={onCloseDrawer}
                className="block truncate text-[11px] text-[var(--text-secondary)] underline hover:text-white"
              >
                Open /group/{groupSession.share_code} →
              </Link>
            </div>
          ) : null}

          {error ? (
            <div
              role="alert"
              className="mt-3 rounded-lg border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-2.5 text-xs text-[#F2A6A6]"
            >
              {error}
            </div>
          ) : null}

          {conflictDishPending ? (
            <div className="mt-3 rounded-xl border border-[var(--accent-gold)]/45 bg-[#231B13] p-3">
              <p className="text-xs font-medium text-[var(--text-primary)]">
                Replace cart with {conflictDishPending.dishName}?
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
                Each order comes from one kitchen so dishes arrive together.
              </p>
              <div className="mt-2.5 flex gap-2">
                <Button
                  size="sm"
                  loading={mutating}
                  onClick={() =>
                    void cartActions.addItem(conflictDishPending.dishId, 1, {
                      replaceRestaurantCart: true,
                      dishName: conflictDishPending.dishName,
                    })
                  }
                >
                  Start Fresh
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => cartActions.dismissRestaurantConflict()}
                >
                  Keep Current
                </Button>
              </div>
            </div>
          ) : null}

          {!cart || cart.items.length === 0 ? (
            <div className="py-6 text-center">
              <ShoppingBag className="mx-auto h-6 w-6 text-[var(--text-muted)]" />
              <p className="mt-2 text-xs text-[var(--text-secondary)]">
                No dishes in your cart yet. Tap{" "}
                <span className="font-semibold text-[var(--accent-gold)]">+</span> on any
                dish to add!
              </p>
            </div>
          ) : (
            <div className="mt-3 space-y-3">
              {cart.restaurant ? (
                <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
                  <Link
                    href={`/restaurants/${cart.restaurant.id}`}
                    onClick={onCloseDrawer}
                    className="truncate font-medium text-[var(--text-primary)] hover:text-[var(--accent-gold)]"
                  >
                    {cart.restaurant.name}
                  </Link>
                  {cart.estimated_eta_minutes ? (
                    <span className="inline-flex shrink-0 items-center gap-1">
                      <Clock className="h-3 w-3 text-[var(--accent-gold)]" />
                      {cart.estimated_eta_minutes}m
                    </span>
                  ) : null}
                </div>
              ) : null}

              {cart.restaurant_is_open === false ? (
                <div className="flex items-start gap-2 rounded-lg border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-2.5 text-[11px] text-[#F2A6A6]">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>Kitchen is closed and cannot accept new orders right now.</span>
                </div>
              ) : null}

              {/* Items with Matched Square Food Thumbnails */}
              <div className="space-y-2.5">
                {cart.items.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-start gap-2.5 rounded-xl border border-[var(--border-subtle)]/70 bg-[#14100D] p-2.5"
                  >
                    <div className="relative h-12 w-12 shrink-0 overflow-hidden rounded-lg bg-[#221B15]">
                      <Image
                        src={resolveFoodImage(item.dish_name, cart.restaurant?.cuisine)}
                        alt={item.dish_name}
                        fill
                        sizes="48px"
                        className="object-cover"
                      />
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-1.5">
                          <DietMarker
                            vegType={item.veg_type}
                            jainFriendly={item.jain_friendly}
                          />
                          <p className="truncate text-xs font-medium text-[var(--text-primary)]">
                            {item.dish_name}
                          </p>
                        </div>
                        <span className="font-mono-tabular shrink-0 text-xs font-semibold text-[var(--text-primary)]">
                          {formatInr(item.line_total)}
                        </span>
                      </div>

                      <div className="mt-2 flex items-center justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-2">
                          <div className="inline-flex shrink-0 items-center rounded-full border border-[var(--border-subtle)] bg-[#1B1612]">
                            <button
                              type="button"
                              onClick={() =>
                                void cartActions.updateItemQuantity(
                                  item.id,
                                  item.quantity - 1,
                                  item.dish_id,
                                )
                              }
                              aria-label={`Decrease ${item.dish_name} quantity`}
                              className="px-2 py-0.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)] active:scale-95"
                            >
                              <Minus className="h-3 w-3" />
                            </button>
                            <span className="font-mono-tabular min-w-[20px] text-center text-xs text-[var(--text-primary)]">
                              {item.quantity}
                            </span>
                            <button
                              type="button"
                              disabled={item.quantity >= 20}
                              onClick={() =>
                                void cartActions.updateItemQuantity(
                                  item.id,
                                  item.quantity + 1,
                                  item.dish_id,
                                )
                              }
                              aria-label={`Increase ${item.dish_name} quantity`}
                              className="px-2 py-0.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)] active:scale-95 disabled:opacity-40"
                            >
                              <Plus className="h-3 w-3" />
                            </button>
                          </div>

                          {item.contributors && item.contributors.length > 0 ? (
                            <span
                              title={`Selected by ${item.contributors.join(", ")}`}
                              className="inline-flex min-w-0 items-center gap-1 rounded-full border border-[var(--accent-gold)]/25 bg-[var(--accent-gold-soft)] px-2 py-0.5 text-[10px] font-medium text-[var(--accent-gold)]"
                            >
                              <Users className="h-2.5 w-2.5 shrink-0" />
                              <span className="truncate">{item.contributors.join(", ")}</span>
                            </span>
                          ) : null}
                        </div>

                        <button
                          type="button"
                          onClick={() =>
                            void cartActions.removeItem(item.id, item.dish_id)
                          }
                          aria-label={`Remove ${item.dish_name}`}
                          className="shrink-0 rounded p-1 text-[var(--text-muted)] hover:text-[#F2A6A6] active:scale-95"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Totals */}
              <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-3 text-xs">
                <div className="flex justify-between text-[var(--text-secondary)]">
                  <span>Subtotal</span>
                  <span className="font-mono-tabular text-[var(--text-primary)]">
                    {formatInr(cart.subtotal)}
                  </span>
                </div>
                <div className="flex justify-between text-[var(--text-secondary)]">
                  <span>Delivery Fee</span>
                  <span className="font-mono-tabular text-[var(--text-primary)]">
                    {formatInr(cart.delivery_fee)}
                  </span>
                </div>
                <div className="flex justify-between text-[var(--text-secondary)]">
                  <span>Taxes &amp; Charges</span>
                  <span className="font-mono-tabular text-[var(--text-primary)]">
                    {formatInr(cart.taxes)}
                  </span>
                </div>
                <div className="flex justify-between border-t border-[var(--border-subtle)] pt-2.5 text-sm font-semibold">
                  <span className="text-[var(--text-primary)]">Total</span>
                  <span className="font-mono-tabular text-[var(--accent-gold)]">
                    {formatInr(cart.total_amount)}
                  </span>
                </div>
              </div>

              {cart.budget_exceeded ? (
                <p className="text-[11px] text-[#E8B872]">
                  Exceeds your saved default budget ceiling.
                </p>
              ) : null}

              {/* Preview & Confirmation Flow */}
              {!preview ? (
                <Button
                  className="w-full rounded-full py-2.5 text-sm"
                  size="lg"
                  loading={mutating && !isSyncingCart}
                  disabled={cart.restaurant_is_open === false || isSyncingCart || mutating}
                  onClick={() => void cartActions.requestPreview()}
                >
                  <span>{isSyncingCart ? "Syncing Cart..." : "Proceed to Checkout"}</span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              ) : (
                <div className="space-y-2.5 rounded-xl border border-[var(--accent-gold)]/50 bg-[#14100D] p-3">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-semibold text-[var(--accent-gold)]">
                      Preview Ready
                    </span>
                    <span className="font-mono-tabular text-[var(--text-secondary)]">
                      {secondsLeft !== null ? `${secondsLeft}s left` : null}
                    </span>
                  </div>
                  <p className="text-[11px] text-[var(--text-secondary)]">
                    To: {preview.delivery_address} ({preview.delivery_city})
                  </p>
                  <p className="font-mono-tabular text-[10px] text-[var(--text-muted)]">
                    Ref: {preview.confirmation_id}
                  </p>

                  {preview.requires_high_value_confirmation ||
                  preview.total_amount > HIGH_VALUE_THRESHOLD_INR ? (
                    <div className="flex items-start gap-2 rounded-lg border border-[#C98A3A]/50 bg-[#C98A3A]/15 p-2 text-[11px] text-[#F2D199]">
                      <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      <span>
                        {highValueConfirmRequiredStep
                          ? `Final check: confirm again to place ${formatInr(preview.total_amount)} order.`
                          : `Order > ₹2,000 (${formatInr(preview.total_amount)}). Extra confirmation required.`}
                      </span>
                    </div>
                  ) : null}

                  <div className="flex gap-2">
                    <Button
                      className="flex-1 rounded-full"
                      size="sm"
                      loading={mutating}
                      disabled={secondsLeft === 0}
                      onClick={() => void cartActions.confirmPreview()}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {highValueConfirmRequiredStep
                        ? `Confirm ${formatInr(preview.total_amount)}`
                        : "Confirm Order"}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => cartActions.dismissPreview()}
                    >
                      Cancel
                    </Button>
                  </div>
                </div>
              )}
            </div>
          )}
        </Card>

        {/* Card 2: Vertical Connected Order Tracker + Animated Delivery Rider */}
        <Card className="rounded-2xl border-[var(--border-subtle)] bg-[#191410] p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">Order Tracker</h3>
            {activeOrder ? (
              <span className="font-mono-tabular text-xs text-[var(--text-secondary)]">
                #{activeOrder.order_id}
              </span>
            ) : (
              <Badge tone="neutral">Standby</Badge>
            )}
          </div>

          {orderError ? (
            <div
              role="alert"
              className="mt-3 rounded-lg border border-[#C94A4A]/45 bg-[var(--status-danger-soft)] p-2.5 text-xs text-[#F2A6A6]"
            >
              {orderError}
            </div>
          ) : null}

          {!activeOrder ? (
            <p className="mt-3 text-xs text-[var(--text-secondary)]">
              Place an order to watch kitchen prep and delivery ETA progress live here.
            </p>
          ) : activeOrder.status === "CANCELLED" ? (
            <div className="mt-3 space-y-3">
              <div className="flex items-start gap-2.5 rounded-xl border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-3 text-xs text-[#F2A6A6]">
                <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-semibold">Order Cancelled</p>
                  <p className="mt-0.5 text-[11px] text-[#F2A6A6]/90">
                    {activeOrder.restaurant_name} · cancelled before kitchen prep.
                  </p>
                </div>
              </div>
              <div className="flex items-center justify-between text-xs">
                <button
                  type="button"
                  onClick={() => cartActions.dismissActiveOrder()}
                  className="text-[var(--text-secondary)] hover:text-white"
                >
                  Dismiss
                </button>
                <Link
                  href="/orders"
                  onClick={onCloseDrawer}
                  className="font-medium text-[var(--accent-gold)] hover:underline"
                >
                  Full View
                </Link>
              </div>
            </div>
          ) : (
            <div className="mt-3.5 space-y-4">
              {/* Live Delivery Scooter Highway Strip */}
              <div className="rounded-xl border border-white/[0.07] bg-[#14100D] px-3 py-2.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium text-[var(--accent-gold)]">
                    {riderMeta.label}
                  </span>
                  {activeOrder.status !== "DELIVERED" ? (
                    <span className="font-mono-tabular shrink-0 text-[var(--text-secondary)]">
                      ~{activeOrder.estimated_eta_minutes}m
                    </span>
                  ) : null}
                </div>
                <div className="relative mt-1.5 flex items-center justify-between pt-5">
                  <span
                    title={activeOrder.restaurant_name}
                    className="relative z-10 flex h-5 w-5 items-center justify-center rounded-full border border-white/10 bg-[#231B14] text-[11px]"
                  >
                    🍳
                  </span>
                  <div className="relative mx-2 h-1.5 flex-1 overflow-visible rounded-full bg-[#2B221A]">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#C88F3A] to-[#F3C572] transition-all duration-700 ease-out"
                      style={{ width: `${riderMeta.progress}%` }}
                    />
                    <span
                      aria-hidden="true"
                      className={cn(
                        "absolute -top-5 -translate-x-1/2 select-none text-base leading-none transition-[left] duration-700 ease-out",
                        activeOrder.status !== "DELIVERED" && "animate-bounce",
                      )}
                      style={{ left: `${riderMeta.progress}%` }}
                    >
                      <span className="inline-block -scale-x-100">🛵</span>
                    </span>
                  </div>
                  <span
                    title="Delivery destination"
                    className="relative z-10 flex h-5 w-5 items-center justify-center rounded-full border border-white/10 bg-[#231B14] text-[11px]"
                  >
                    🏠
                  </span>
                </div>
              </div>

              <div className="relative space-y-3.5 pl-6">
                <div
                  aria-hidden="true"
                  className="absolute bottom-2 left-[10px] top-2 w-[2px] bg-[#2F261E]"
                />
                {ORDER_STEPS.filter((s) => s.status !== "ACCEPTED").map((step) => {
                  const stepIdx = ORDER_STEPS.findIndex((o) => o.status === step.status);
                  const reached = activeStepIdx >= stepIdx;
                  const placedTs =
                    step.status === "PLACED" ? formatTimestampTime(activeOrder.placed_at) : "";
                  return (
                    <div key={step.status} className="relative flex items-start gap-2.5">
                      <span
                        className={cn(
                          "absolute -left-6 flex h-5 w-5 items-center justify-center rounded-full border",
                          reached
                            ? "border-[var(--accent-gold)] bg-[var(--accent-gold)] text-[#14100C]"
                            : "border-[#3C3025] bg-[#241D17] text-transparent",
                        )}
                      >
                        <Check className="h-3 w-3 stroke-[2.5]" />
                      </span>
                      <div>
                        <p
                          className={cn(
                            "text-xs leading-tight",
                            reached
                              ? "font-semibold text-[var(--accent-gold)]"
                              : "text-[var(--text-secondary)]",
                          )}
                        >
                          {step.status === "PLACED"
                            ? activeOrder.status === "ACCEPTED"
                              ? "Order Accepted by Kitchen"
                              : "Order Placed"
                            : step.status === "PREPARING"
                              ? "Preparing Your Food"
                              : step.status === "OUT_FOR_DELIVERY"
                                ? "Out for Delivery"
                                : "Delivered"}
                        </p>
                        {placedTs ? (
                          <p className="mt-0.5 font-mono-tabular text-[11px] text-[var(--text-muted)]">
                            {placedTs}
                          </p>
                        ) : null}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-3 text-xs">
                <span className="truncate text-[var(--text-secondary)]">
                  {activeOrder.restaurant_name} (~{activeOrder.estimated_eta_minutes}m)
                </span>
                <div className="flex items-center gap-2">
                  {activeOrder.can_cancel ? (
                    <button
                      type="button"
                      disabled={orderMutating}
                      onClick={() =>
                        void cartActions.cancelActiveOrder(
                          activeOrder.order_id,
                          "Cancelled by user",
                        )
                      }
                      className="rounded-full border border-[#C94A4A]/45 bg-[#C94A4A]/15 px-2.5 py-0.5 text-[11px] font-medium text-[#F2A6A6] transition-colors hover:bg-[#C94A4A]/25 disabled:opacity-50"
                    >
                      {orderMutating ? "Cancelling..." : "Cancel Order"}
                    </button>
                  ) : activeOrder.status === "DELIVERED" ? (
                    <button
                      type="button"
                      onClick={() => cartActions.dismissActiveOrder()}
                      className="text-[11px] text-[var(--text-secondary)] hover:text-white"
                    >
                      Dismiss
                    </button>
                  ) : null}
                  <Link
                    href="/orders"
                    onClick={onCloseDrawer}
                    className="font-medium text-[var(--accent-gold)] hover:underline"
                  >
                    Full View
                  </Link>
                </div>
              </div>
            </div>
          )}
        </Card>

        {/* Card 3: Bottom Editorial Promo ("Hot & Fresh — Just for You!") */}
        <div
          onClick={handleHotAndFreshClick}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              handleHotAndFreshClick();
            }
          }}
          className="group relative cursor-pointer overflow-hidden rounded-2xl border border-[var(--border-subtle)] bg-[#191410] transition-colors hover:border-[var(--accent-gold)]/55 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
        >
          <div className="relative h-28 w-full">
            <Image
              src="/images/cuisines/chinese.jpg"
              alt="Hot wok-tossed noodles and starters"
              fill
              sizes="340px"
              className="object-cover object-right transition-transform duration-500 group-hover:scale-105"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-[#17120E] via-[#17120E]/80 to-transparent" />
          </div>
          <div className="absolute inset-0 flex flex-col justify-center px-4">
            <p className="text-sm font-medium text-[#EAE1D5]">Hot &amp; Fresh</p>
            <p className="mt-0.5 text-sm font-semibold text-white">Just for You! 🔥</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
