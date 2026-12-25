import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: vi.fn(),
    push: vi.fn(),
  }),
  usePathname: () => "/genie",
}));

import { CommercePanel } from "@/components/cart/commerce-panel";
import { DishCard } from "@/components/dishes/dish-card";
import { MessageBubble } from "@/components/genie/message-bubbles/message-bubble";
import { ToolActivityTrace } from "@/components/genie/tool-call-trace/tool-activity-trace";
import { OrderArrivalToast } from "@/components/orders/order-arrival-toast";
import { OrderTimeline } from "@/components/orders/order-timeline";
import { ordersApi } from "@/lib/api-client";
import { cartActions } from "@/stores/cart-store";
import type { GenieUIMessage } from "@/stores/genie-store";
import type { DishItem } from "@/types/api";

afterEach(() => {
  cartActions.reset();
  vi.restoreAllMocks();
});

const SAMPLE_DISH: DishItem = {
  id: "D0001",
  restaurant_id: "R001",
  restaurant_name: "Chaat Hub 1",
  cuisine: "South Indian",
  name: "Mysore Masala Dosa",
  veg_type: "veg",
  jain_friendly: false,
  spice_level: 4,
  allergens: [],
  price: 280,
  prep_minutes: 12,
  rating: 4.5,
  estimated_eta_minutes: 24,
  is_compatible_with_profile: true,
};

describe("DishCard & Genie MessageBubble Components", () => {
  it("renders dietary indicators, pricing, and triggers addItem on click", async () => {
    const addSpy = vi.spyOn(cartActions, "addItem").mockResolvedValue(true);

    render(<DishCard dish={SAMPLE_DISH} />);
    expect(screen.getByText("Mysore Masala Dosa")).toBeDefined();
    expect(screen.getByText(/Chaat Hub 1/)).toBeDefined();
    expect(screen.getByText("No top allergens")).toBeDefined();

    const addBtn = screen.getByRole("button", { name: /Add/i });
    await act(async () => {
      fireEvent.click(addBtn);
    });
    expect(addSpy).toHaveBeenCalledWith("D0001", 1, {
      dishName: "Mysore Masala Dosa",
      dish: SAMPLE_DISH,
    });
  });

  it("disables Add when dish violates user profile", () => {
    render(<DishCard dish={{ ...SAMPLE_DISH, is_compatible_with_profile: false }} />);
    const addBtn = screen.getByRole("button", { name: /Add/i }) as HTMLButtonElement;
    expect(addBtn.disabled).toBe(true);
  });

  it("renders visible tool trace, inline DishCard recommendations, and preview confirmation card", () => {
    const message: GenieUIMessage = {
      id: "m1",
      role: "assistant",
      content: "Found options at **Chaat House 49**:\n* **Kadai Paneer** - ₹184\nReady when you confirm!",
      createdAt: new Date().toISOString(),
      toolCalls: [
        {
          tool_call_id: "tc1",
          tool_name: "get_menu",
          arguments: { restaurant_id: "R001" },
          status: "completed",
          summary: "Loaded 12 compatible dishes from Chaat Hub 1.",
          duration_ms: 21,
        },
      ],
      recommendations: {
        restaurants: [],
        dishes: [SAMPLE_DISH],
      },
      confirmationPreview: {
        confirmation_id: "CNF-ABC123",
        expires_at: new Date(Date.now() + 120_000).toISOString(),
        cart_id: "c1",
        cart_version: 1,
        restaurant_id: "R001",
        restaurant_name: "Chaat Hub 1",
        delivery_address: "MG Road",
        delivery_city: "Bengaluru",
        subtotal: 2100,
        delivery_fee: 40,
        taxes: 105,
        total_amount: 2245,
        estimated_eta_minutes: 25,
        budget_exceeded: true,
        requires_high_value_confirmation: true,
        items: [
          {
            dish_id: "D0001",
            dish_name: "Mysore Masala Dosa",
            veg_type: "veg",
            jain_friendly: false,
            allergens: [],
            unit_price: 280,
            quantity: 1,
            line_total: 280,
          },
        ],
        notes: null,
      },
      requiresHighValueConfirmation: true,
    };

    const quickSend = vi.fn();
    render(
      <MessageBubble
        message={message}
        isLatest
        streaming={false}
        onViewDish={vi.fn()}
        onQuickSend={quickSend}
        onAskRestaurant={vi.fn()}
      />,
    );

    expect(screen.getByText(/Checked 1 step · 21ms/i)).toBeDefined();
    expect(screen.getByText("Chaat House 49")).toBeDefined();
    expect(screen.getByText("Kadai Paneer")).toBeDefined();
    expect(screen.queryByText(/\*\*/)).toBeNull();
    expect(screen.getAllByText(/Mysore Masala Dosa/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/CNF-ABC123/)).toBeDefined();
    expect(screen.getByText(/exceeds ₹2,000/i)).toBeDefined();
    expect(
      screen.getByRole("button", { name: /Add Mysore Masala Dosa to cart/i }),
    ).toBeDefined();

    // Expand subtle GPT-style step timeline
    fireEvent.click(screen.getByRole("button", { name: /Checked 1 step/i }));
    expect(screen.getByText("Checked menu & allergens")).toBeDefined();

    // Footer shows timestamp only (never model name or ms telemetry)
    expect(screen.queryByText(/gemini-3\.1-flash-lite/i)).toBeNull();
    expect(screen.queryByText(/tool call/i)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Approve & Place Order/i }));
    expect(quickSend).toHaveBeenCalledWith("yes");
  });

  it("renders live cart breakdown and active order timeline in CommercePanel", () => {
    cartActions.applyStreamCart({
      cart_id: "c1",
      version: 1,
      restaurant: {
        id: "R001",
        name: "Chaat Hub 1",
        city: "Bengaluru",
        cuisine: "South Indian",
        is_open: true,
      },
      items: [
        {
          id: "ci-1",
          dish_id: "D0001",
          dish_name: "Mysore Masala Dosa",
          veg_type: "veg",
          jain_friendly: false,
          allergens: [],
          unit_price: 280,
          quantity: 1,
          line_total: 280,
          prep_minutes: 12,
          contributors: ["Priya"],
        },
      ],
      item_count: 1,
      subtotal: 280,
      delivery_fee: 40,
      taxes: 14,
      total_amount: 334,
      estimated_eta_minutes: 25,
      restaurant_is_open: true,
      budget_exceeded: false,
    });

    render(<CommercePanel />);
    expect(screen.getByText("Your Cart (1)")).toBeDefined();
    expect(screen.getByText("Chaat Hub 1")).toBeDefined();
    expect(screen.getByText("Mysore Masala Dosa")).toBeDefined();
    expect(screen.getByText("Priya")).toBeDefined();
    expect(screen.getByRole("button", { name: /Proceed to Checkout/i })).toBeDefined();
    expect(screen.getByText("Order Tracker")).toBeDefined();
  });

  it("renders order lifecycle timeline steps accurately", () => {
    render(
      <OrderTimeline
        track={{
          order_id: "ORD-LIFE01",
          restaurant_id: "R001",
          restaurant_name: "Chaat Hub 1",
          status: "PREPARING",
          estimated_eta_minutes: 22,
          can_cancel: false,
          placed_at: new Date().toISOString(),
          accepted_at: new Date().toISOString(),
          preparing_at: new Date().toISOString(),
          out_for_delivery_at: null,
          delivered_at: null,
          cancelled_at: null,
          timeline: [],
        }}
      />,
    );
    expect(screen.getByText("ORD-LIFE01")).toBeDefined();
    expect(screen.getByText("PREPARING")).toBeDefined();
    expect(screen.getByText("On the Way")).toBeDefined();
    expect(screen.getByText("Delivered")).toBeDefined();
  });

  it("renders clarification question only once without a duplicate message bubble", () => {
    const clarificationText =
      "What cuisine, dish, or flavour are you in the mood for in Bengaluru today?";
    const msg: GenieUIMessage = {
      id: "clar-1",
      role: "assistant",
      content: clarificationText,
      clarificationQuestion: clarificationText,
      createdAt: new Date().toISOString(),
      toolCalls: [],
      recommendations: { restaurants: [], dishes: [] },
    };

    render(
      <MessageBubble
        message={msg}
        isLatest={true}
        streaming={false}
        onViewDish={vi.fn()}
        onQuickSend={vi.fn()}
        onAskRestaurant={vi.fn()}
      />,
    );

    expect(screen.getByText("Quick clarification")).toBeDefined();
    expect(screen.getAllByText(clarificationText)).toHaveLength(1);
  });

  it("renders shimmer text without dot when thinking and drives tracker cancel + delivery toast", async () => {
    const { container } = render(<ToolActivityTrace toolCalls={[]} isStreaming={true} />);
    const shimmerEl = container.querySelector(".genie-shimmer-text");
    expect(shimmerEl).not.toBeNull();
    expect(shimmerEl?.textContent).toContain("Understanding your craving...");
    expect(container.querySelector(".animate-pulse")).toBeNull();

    const baseTrack = {
      order_id: "ORD-TRK99",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      status: "PLACED" as const,
      estimated_eta_minutes: 25,
      can_cancel: true,
      placed_at: new Date().toISOString(),
      accepted_at: null,
      preparing_at: null,
      out_for_delivery_at: null,
      delivered_at: null,
      cancelled_at: null,
      timeline: [],
    };

    vi.spyOn(ordersApi, "track")
      .mockResolvedValueOnce(baseTrack)
      .mockResolvedValueOnce({ ...baseTrack, status: "CANCELLED", can_cancel: false });
    const cancelSpy = vi.spyOn(ordersApi, "cancel").mockResolvedValue({
      id: "ORD-TRK99",
      user_id: "u1",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      status: "CANCELLED",
      delivery_address: "MG Road",
      delivery_city: "Bengaluru",
      subtotal: 280,
      delivery_fee: 40,
      taxes: 14,
      total_amount: 334,
      estimated_eta_minutes: 25,
      can_cancel: false,
      notes: null,
      cancellation_reason: "Cancelled by user",
      placed_at: new Date().toISOString(),
      accepted_at: null,
      preparing_at: null,
      out_for_delivery_at: null,
      delivered_at: null,
      cancelled_at: new Date().toISOString(),
      items: [],
      timeline: [],
    });

    await act(async () => {
      await cartActions.refreshActiveOrder("ORD-TRK99");
    });

    render(<CommercePanel />);
    expect(screen.getByText("🛵")).toBeDefined();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Cancel Order/i }));
    });
    expect(cancelSpy).toHaveBeenCalledWith("ORD-TRK99", "Cancelled by user");
    expect(screen.getByText("Order Cancelled")).toBeDefined();

    // Test delivery arrival toast notification when transitioning to DELIVERED
    vi.restoreAllMocks();
    vi.spyOn(ordersApi, "track")
      .mockResolvedValueOnce({ ...baseTrack, status: "OUT_FOR_DELIVERY", can_cancel: false })
      .mockResolvedValueOnce({ ...baseTrack, status: "DELIVERED", can_cancel: false });

    await act(async () => {
      await cartActions.refreshActiveOrder("ORD-TRK99");
      await cartActions.refreshActiveOrder("ORD-TRK99");
    });
    render(<OrderArrivalToast />);
    expect(screen.getByText("Order Delivered!")).toBeDefined();
  });
});
