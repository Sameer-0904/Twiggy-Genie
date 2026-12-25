import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: vi.fn(),
    push: vi.fn(),
  }),
  usePathname: () => "/genie",
}));

import { GenieWorkspace } from "@/components/genie/chat-interface/genie-workspace";
import { recommendationsApi } from "@/lib/api-client";
import { authActions } from "@/stores/auth-store";
import { genieActions } from "@/stores/genie-store";

describe("Phase 9 Live Order Chat Tracking", () => {
  afterEach(() => {
    authActions.resetForTest();
    genieActions.reset();
    vi.restoreAllMocks();
  });

  it("renders exactly three starter suggestion chips and Ask Genie placeholder", async () => {
    vi.spyOn(authActions, "getSnapshot").mockReturnValue({
      status: "authenticated",
      error: null,
      profile: {
        id: "u1",
        email: "a@b.com",
        full_name: "Sameer",
        avatar_url: null,
        auth_provider: "google",
        is_eval_user: false,
        diet: "veg",
        allergens: [],
        city: "Bengaluru",
        default_budget: 500,
        addresses: [],
      },
    });
    vi.spyOn(recommendationsApi, "getContextual").mockResolvedValueOnce({
      meal_window: "Evening",
      greeting: "Evening Cravings",
      context_label: "Evening · Bengaluru",
      weather: null,
      time_prompts: ["Prompt One", "Prompt Two", "Prompt Three"],
      usual_favorites: [],
      contextual_dishes: [],
    });

    const { rerender } = render(<GenieWorkspace />);
    expect(screen.getByTestId("genie-scroll-area").className).toContain("overflow-hidden");
    expect(screen.getByTestId("genie-scroll-area").className).not.toContain("overflow-y-auto");
    expect(screen.getByPlaceholderText("Ask Genie")).toBeDefined();
    expect(screen.queryByPlaceholderText(/Ask in English/i)).toBeNull();
    const chipOne = await screen.findByRole("button", { name: "Prompt One" });
    expect(chipOne).toBeDefined();
    expect(screen.getByRole("button", { name: "Prompt Two" })).toBeDefined();
    expect(screen.getByRole("button", { name: /Hinglish: Kuch teekha/i })).toBeDefined();
    expect(screen.queryByRole("button", { name: "Prompt Three" })).toBeNull();

    await act(async () => {
      genieActions.pushLiveOrderStatusUpdate({
        order_id: "ORD-SCROLL-1",
        restaurant_id: "R001",
        restaurant_name: "Chaat Hub 1",
        status: "ACCEPTED",
        estimated_eta_minutes: 25,
        can_cancel: true,
        placed_at: new Date().toISOString(),
        accepted_at: null,
        preparing_at: null,
        out_for_delivery_at: null,
        delivered_at: null,
        cancelled_at: null,
        timeline: [],
      });
    });
    rerender(<GenieWorkspace />);
    expect(screen.getByTestId("genie-scroll-area").className).toContain("overflow-y-auto");
  });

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
