"use client";

import { CheckCircle2, Clock, XCircle } from "lucide-react";

import { Badge, Card, cn } from "@/components/ui/primitives";
import { ORDER_STEPS, formatInr, formatTimestampTime } from "@/lib/formatters";
import type { OrderResponse, OrderTrackResponse } from "@/types/api";

export function OrderTimeline({
  order,
  track,
}: {
  order?: OrderResponse | null;
  track?: OrderTrackResponse | null;
}) {
  const status = track?.status ?? order?.status ?? "PLACED";
  const orderId = track?.order_id ?? order?.id ?? "";
  const restaurantName = track?.restaurant_name ?? order?.restaurant_name ?? "";
  const eta = track?.estimated_eta_minutes ?? order?.estimated_eta_minutes ?? 30;
  const timeline = track?.timeline ?? order?.timeline ?? [];
  const activeStepIdx = ORDER_STEPS.findIndex((s) => s.status === status);

  return (
    <Card className="bg-[var(--bg-surface)] p-5">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
        <div>
          <p className="font-mono-tabular text-xs text-[var(--accent-gold)]">{orderId}</p>
          <h3 className="mt-0.5 font-display text-2xl text-[var(--text-primary)]">
            {restaurantName}
          </h3>
          {order ? (
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              {order.delivery_address} ({order.delivery_city}) ·{" "}
              <span className="font-mono-tabular text-[var(--text-primary)]">
                {formatInr(order.total_amount)}
              </span>
            </p>
          ) : null}
        </div>

        <div className="flex items-center gap-2">
          <Badge
            tone={
              status === "CANCELLED"
                ? "danger"
                : status === "DELIVERED"
                  ? "veg"
                  : "gold"
            }
          >
            {status.replaceAll("_", " ")}
          </Badge>
          {status !== "DELIVERED" && status !== "CANCELLED" ? (
            <Badge tone="neutral">
              <Clock className="h-3 w-3 text-[var(--accent-gold)]" />
              ~{eta} mins
            </Badge>
          ) : null}
        </div>
      </div>

      {status === "CANCELLED" ? (
        <div className="mt-4 flex items-center gap-2.5 rounded-lg border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-3 text-xs text-[#F2A6A6]">
          <XCircle className="h-4 w-4 shrink-0" />
          <span>
            Order was cancelled
            {order?.cancellation_reason ? `: ${order.cancellation_reason}` : "."}
          </span>
        </div>
      ) : (
        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-5">
          {ORDER_STEPS.map((step, idx) => {
            const done = activeStepIdx >= idx;
            const current = activeStepIdx === idx;
            return (
              <div
                key={step.status}
                className={cn(
                  "rounded-lg border p-3 transition-colors",
                  current
                    ? "border-[var(--accent-gold)]/55 bg-[var(--accent-gold-soft)]"
                    : done
                      ? "border-[#5B8A5A]/45 bg-[#5B8A5A]/10"
                      : "border-[var(--border-subtle)] bg-[var(--bg-card)]/40",
                )}
              >
                <div className="flex items-center gap-1.5">
                  <CheckCircle2
                    className={cn(
                      "h-3.5 w-3.5",
                      current
                        ? "text-[var(--accent-gold)]"
                        : done
                          ? "text-[#9CC99B]"
                          : "text-[var(--text-muted)]",
                    )}
                  />
                  <span className="text-xs font-semibold text-[var(--text-primary)]">
                    {step.label}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
                  {step.subtitle}
                </p>
              </div>
            );
          })}
        </div>
      )}

      {order?.items && order.items.length > 0 ? (
        <div className="mt-5 border-t border-[var(--border-subtle)] pt-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Order Snapshot
          </p>
          <div className="mt-2 space-y-1.5 text-xs">
            {order.items.map((item) => (
              <div key={item.id} className="flex justify-between">
                <span className="text-[var(--text-primary)]">
                  {item.quantity}x {item.dish_name}
                </span>
                <span className="font-mono-tabular text-[var(--text-secondary)]">
                  {formatInr(item.line_total)}
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {timeline.length > 0 ? (
        <div className="mt-4 border-t border-[var(--border-subtle)] pt-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Status Log
          </p>
          <div className="mt-2 space-y-1.5 text-xs">
            {timeline.map((evt, idx) => (
              <div
                key={`${evt.to_status}-${idx}`}
                className="flex items-center justify-between text-[var(--text-secondary)]"
              >
                <span>
                  {evt.to_status.replaceAll("_", " ")}
                  {evt.note ? ` — ${evt.note}` : ""}
                </span>
                <span className="font-mono-tabular text-[11px] text-[var(--text-muted)]">
                  {formatTimestampTime(evt.created_at)}
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </Card>
  );
}
