import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: vi.fn(),
    push: pushMock,
  }),
  usePathname: () => "/genie",
  useParams: () => ({ code: "GRP-LIVE1" }),
}));

import GroupCartPage from "@/app/group/[code]/page";
import { GenieWorkspace } from "@/components/genie/chat-interface/genie-workspace";
import { groupCartsApi, recommendationsApi, restaurantsApi } from "@/lib/api-client";
import { authActions } from "@/stores/auth-store";
import { cartActions } from "@/stores/cart-store";
import { genieActions } from "@/stores/genie-store";
import type { CartResponse, GroupCartResponse } from "@/types/api";

describe("Phase 9 Live Order Chat Tracking", () => {
  afterEach(() => {
    authActions.resetForTest();
    genieActions.reset();
    cartActions.reset();
    pushMock.mockReset();
    vi.useRealTimers();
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

  it("auto-refreshes remote member items on /group/[code] and syncs full multi-dish cart to checkout", async () => {
    vi.useFakeTimers();

    const initialGroup: GroupCartResponse = {
      id: "gc-1",
      share_code: "GRP-LIVE1",
      title: "Friday Feast",
      status: "OPEN",
      host_label: "Sameer",
      host_city: "Bengaluru",
      host_diet: "veg",
      host_allergens: [],
      is_owner: true,
      restaurant: {
        id: "R001",
        name: "Chaat Hub 1",
        city: "Bengaluru",
        cuisine: "South Indian",
        is_open: true,
      },
      items: [
        {
          id: "gi-1",
          dish_id: "D0001",
          dish_name: "Mysore Masala Dosa",
          veg_type: "veg",
          jain_friendly: false,
          participant_name: "Sameer",
          unit_price: 200,
          quantity: 1,
          line_total: 200,
          note: null,
        },
      ],
      participant_count: 1,
      item_count: 1,
      subtotal: 200,
      expires_at: new Date(Date.now() + 3600_000).toISOString(),
      created_at: new Date().toISOString(),
    };

    const updatedGroup: GroupCartResponse = {
      ...initialGroup,
      participant_count: 2,
      item_count: 2,
      subtotal: 350,
      items: [
        ...initialGroup.items,
        {
          id: "gi-2",
          dish_id: "D0002",
          dish_name: "Idli Sambar",
          veg_type: "veg",
          jain_friendly: true,
          participant_name: "Priya",
          unit_price: 150,
          quantity: 1,
          line_total: 150,
          note: null,
        },
      ],
    };

    const mergedCart: CartResponse = {
      cart_id: "c-merged",
      version: 2,
      restaurant: initialGroup.restaurant,
      items: [
        {
          id: "ci-1",
          dish_id: "D0001",
          dish_name: "Mysore Masala Dosa",
          veg_type: "veg",
          jain_friendly: false,
          allergens: [],
          unit_price: 200,
          quantity: 1,
          line_total: 200,
          prep_minutes: 12,
        },
        {
          id: "ci-2",
          dish_id: "D0002",
          dish_name: "Idli Sambar",
          veg_type: "veg",
          jain_friendly: true,
          allergens: [],
          unit_price: 150,
          quantity: 1,
          line_total: 150,
          prep_minutes: 10,
        },
      ],
      item_count: 2,
      subtotal: 350,
      delivery_fee: 40,
      taxes: 18,
      total_amount: 408,
      estimated_eta_minutes: 25,
      restaurant_is_open: true,
      budget_exceeded: false,
    };

    vi.spyOn(groupCartsApi, "getByCode")
      .mockResolvedValueOnce(initialGroup)
      .mockResolvedValue(updatedGroup);
    vi.spyOn(restaurantsApi, "getMenu").mockResolvedValue({
      restaurant: {
        id: "R001",
        name: "Chaat Hub 1",
        city: "Bengaluru",
        cuisine: "South Indian",
        description: "Fresh South Indian",
        rating: 4.5,
        price_band: 2,
        open_hours: "09:00-23:00",
        is_open: true,
        dish_count: 10,
        veg_dish_count: 10,
        jain_dish_count: 4,
        min_dish_price: 120,
        max_dish_price: 320,
        estimated_travel_minutes: 15,
        estimated_min_eta_minutes: 25,
      },
      items: [],
      total_items: 0,
    });
    const syncSpy = vi.spyOn(groupCartsApi, "syncToCart").mockResolvedValueOnce(mergedCart);

    render(<GroupCartPage />);
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(screen.getByText("Shared Basket (1 items)")).toBeDefined();

    // After 4s interval, Priya's item appears automatically with zero page refresh
    await act(async () => {
      await vi.advanceTimersByTimeAsync(4000);
    });
    expect(screen.getByText("Shared Basket (2 items)")).toBeDefined();
    expect(screen.getByText("Priya")).toBeDefined();
    expect(screen.getByText("Idli Sambar")).toBeDefined();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Load Group Items to Checkout Cart/i }));
      await Promise.resolve();
    });
    expect(syncSpy).toHaveBeenCalledWith("GRP-LIVE1");
    expect(cartActions.getSnapshot().cart?.items).toHaveLength(2);
    expect(pushMock).toHaveBeenCalledWith("/genie");
  });
});
