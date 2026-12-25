import { useEffect } from "react";

import type { OrderTrackResponse } from "@/types/api";

const TERMINAL_STATUSES = new Set(["DELIVERED", "CANCELLED"]);

export function useOrderPolling(
  activeOrder: OrderTrackResponse | null,
  refreshOrder: (orderId: string) => Promise<void>,
  intervalMs = 3000,
): void {
  const orderId = activeOrder?.order_id;
  const status = activeOrder?.status;

  useEffect(() => {
    if (!orderId || !status || TERMINAL_STATUSES.has(status)) {
      return;
    }

    const timer = window.setInterval(() => {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") {
        return;
      }
      void refreshOrder(orderId);
    }, intervalMs);

    return () => {
      window.clearInterval(timer);
    };
  }, [orderId, status, refreshOrder, intervalMs]);
}
