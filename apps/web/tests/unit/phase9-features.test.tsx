import { describe, expect, it } from "vitest";

import { genieActions } from "@/stores/genie-store";

describe("Phase 9 Live Order Chat Tracking", () => {
  it("pushes deduplicated live order status milestones into Genie chat (G3)", () => {
    genieActions.reset();
    genieActions.pushLiveOrderStatusUpdate({
      order_id: "ORD-P9-TEST1",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      status: "PREPARING",
      estimated_eta_minutes: 28,
      can_cancel: false,
      placed_at: new Date().toISOString(),
      accepted_at: new Date().toISOString(),
      preparing_at: new Date().toISOString(),
      out_for_delivery_at: null,
      delivered_at: null,
      cancelled_at: null,
      timeline: [],
    });
    // Duplicate push for the same order + status must be ignored.
    genieActions.pushLiveOrderStatusUpdate({
      order_id: "ORD-P9-TEST1",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      status: "PREPARING",
      estimated_eta_minutes: 28,
      can_cancel: false,
      placed_at: new Date().toISOString(),
      accepted_at: new Date().toISOString(),
      preparing_at: new Date().toISOString(),
      out_for_delivery_at: null,
      delivered_at: null,
      cancelled_at: null,
      timeline: [],
    });

    const snap = genieActions.getSnapshot();
    const liveMsgs = snap.messages.filter((m) => m.id === "live-ORD-P9-TEST1-PREPARING");
    expect(liveMsgs).toHaveLength(1);
    expect(liveMsgs[0].content).toContain("preparing your order #ORD-P9-TEST1");
  });
});
