"use client";

import { useEffect, useState } from "react";
import { Package, RefreshCw } from "lucide-react";

import { OrderTimeline } from "@/components/orders/order-timeline";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { useOrderPolling } from "@/hooks/use-order-polling";
import { ordersApi } from "@/lib/api-client";
import { formatInr, formatTimestampTime } from "@/lib/formatters";
import { cartActions, useCartStore } from "@/stores/cart-store";
import type { OrderResponse } from "@/types/api";

export default function OrdersPage() {
  const { activeOrder } = useCartStore();
  const [orders, setOrders] = useState<OrderResponse[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<OrderResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancellingId, setCancellingId] = useState<string | null>(null);

  async function loadHistory(): Promise<void> {
    setLoading(true);
    setError(null);
    try {
      const res = await ordersApi.list(1, 20);
      setOrders(res.items);
      if (res.items.length > 0) {
        setSelectedOrder((prev) =>
          prev ? res.items.find((o) => o.id === prev.id) ?? res.items[0] : res.items[0],
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load orders.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    async function init(): Promise<void> {
      try {
        const res = await ordersApi.list(1, 20);
        if (cancelled) return;
        setOrders(res.items);
        if (res.items.length > 0) {
          setSelectedOrder(res.items[0]);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load orders.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, []);

  useOrderPolling(activeOrder, async (orderId) => {
    await cartActions.refreshActiveOrder(orderId);
    const fresh = await ordersApi.getDetail(orderId);
    setOrders((prev) => prev.map((o) => (o.id === fresh.id ? fresh : o)));
    setSelectedOrder((prev) => (prev?.id === fresh.id ? fresh : prev));
  });

  async function handleCancel(orderId: string): Promise<void> {
    setCancellingId(orderId);
    try {
      const updated = await ordersApi.cancel(orderId, "Cancelled by customer");
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)));
      setSelectedOrder(updated);
      await cartActions.refreshActiveOrder(orderId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not cancel order.");
    } finally {
      setCancellingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl text-[var(--text-primary)]">
            Orders & Live Tracking
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Real-time lifecycle updates directly from Twiggy&apos;s kitchen simulator.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => void loadHistory()}>
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {error ? (
        <Card className="border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-4 text-xs text-[#F2A6A6]">
          {error}
        </Card>
      ) : null}

      {selectedOrder ? (
        <div className="space-y-3">
          <OrderTimeline
            order={selectedOrder}
            track={
              activeOrder?.order_id === selectedOrder.id ? activeOrder : undefined
            }
          />
          {selectedOrder.can_cancel ? (
            <div className="flex justify-end">
              <Button
                variant="danger"
                size="sm"
                loading={cancellingId === selectedOrder.id}
                onClick={() => void handleCancel(selectedOrder.id)}
              >
                Cancel This Order
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}

      <div className="space-y-3">
        <h2 className="font-display text-xl text-[var(--text-primary)]">Order History</h2>

        {loading && orders.length === 0 ? (
          <div className="h-32 animate-pulse rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]" />
        ) : orders.length === 0 ? (
          <Card className="p-8 text-center">
            <Package className="mx-auto h-7 w-7 text-[var(--text-muted)]" />
            <p className="mt-3 text-sm font-medium text-[var(--text-primary)]">
              No orders placed yet
            </p>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Once you confirm an order with Genie, live tracking will appear here.
            </p>
          </Card>
        ) : (
          <div className="space-y-2.5">
            {orders.map((order) => (
              <Card
                key={order.id}
                onClick={() => setSelectedOrder(order)}
                className="cursor-pointer bg-[var(--bg-surface)] p-4 transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-card)]"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono-tabular text-xs text-[var(--accent-gold)]">
                        {order.id}
                      </span>
                      <Badge
                        tone={
                          order.status === "CANCELLED"
                            ? "danger"
                            : order.status === "DELIVERED"
                              ? "veg"
                              : "gold"
                        }
                      >
                        {order.status.replaceAll("_", " ")}
                      </Badge>
                    </div>
                    <p className="mt-1 text-sm font-semibold text-[var(--text-primary)]">
                      {order.restaurant_name}
                    </p>
                    <p className="text-xs text-[var(--text-secondary)]">
                      {order.items.map((i) => `${i.quantity}x ${i.dish_name}`).join(", ")}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-mono-tabular text-sm font-semibold text-[var(--text-primary)]">
                      {formatInr(order.total_amount)}
                    </p>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      {formatTimestampTime(order.placed_at)}
                    </p>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
