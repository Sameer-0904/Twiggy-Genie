import { afterEach, describe, expect, it, vi } from "vitest";

import { cartsApi, ordersApi } from "@/lib/api-client";
import { cartActions } from "@/stores/cart-store";
import type { CartResponse, OrderPreviewResponse, OrderResponse } from "@/types/api";

const SAMPLE_PREVIEW: OrderPreviewResponse = {
  confirmation_id: "CNF-HIGHVALUE01",
  expires_at: new Date(Date.now() + 180_000).toISOString(),
  cart_id: "00000000-0000-0000-0000-000000000001",
  cart_version: 2,
  restaurant_id: "R001",
  restaurant_name: "Chaat Hub 1",
  delivery_address: "MG Road",
  delivery_city: "Bengaluru",
  subtotal: 2100,
  delivery_fee: 40,
  taxes: 105,
  total_amount: 2245,
  estimated_eta_minutes: 28,
  budget_exceeded: true,
  requires_high_value_confirmation: true,
  items: [],
  notes: null,
};

afterEach(() => {
  cartActions.reset();
  vi.restoreAllMocks();
});

describe("Cart Store Safety & Conflict Handling", () => {
  it("enforces two-step confirmation when total exceeds ₹2,000", async () => {
    const mockOrder: OrderResponse = {
      id: "ORD-1234",
      user_id: "u1",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      status: "PLACED",
      delivery_address: "MG Road",
      delivery_city: "Bengaluru",
      subtotal: 2100,
      delivery_fee: 40,
      taxes: 105,
      total_amount: 2245,
      estimated_eta_minutes: 28,
      can_cancel: true,
      notes: null,
      cancellation_reason: null,
      placed_at: new Date().toISOString(),
      accepted_at: null,
      preparing_at: null,
      out_for_delivery_at: null,
      delivered_at: null,
      cancelled_at: null,
      items: [],
      timeline: [],
    };

    const confirmSpy = vi.spyOn(ordersApi, "confirm").mockResolvedValue(mockOrder);
    vi.spyOn(ordersApi, "track").mockResolvedValue({
      order_id: "ORD-1234",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      status: "PLACED",
      estimated_eta_minutes: 28,
      can_cancel: true,
      placed_at: mockOrder.placed_at,
      accepted_at: null,
      preparing_at: null,
      out_for_delivery_at: null,
      delivered_at: null,
      cancelled_at: null,
      timeline: [],
    });

    cartActions.applyStreamPreview(SAMPLE_PREVIEW);

    // Step 1 triggers secondary confirmation without calling backend confirm yet
    const step1 = await cartActions.confirmPreview();
    expect(step1).toEqual({ status: "need_high_value_confirm" });
    expect(confirmSpy).not.toHaveBeenCalled();

    // Step 2 submits high_value_confirmed=true after secondary confirmation
    const step2 = await cartActions.confirmPreview("idem-1");
    expect(step2?.status).toBe("placed");
    expect(confirmSpy).toHaveBeenCalledWith({
      confirmation_id: "CNF-HIGHVALUE01",
      high_value_confirmed: true,
      idempotency_key: "idem-1",
    });
  });

  it("handles different-restaurant cart conflicts cleanly", async () => {
    vi.spyOn(cartsApi, "addItem").mockRejectedValueOnce({
      code: "DIFFERENT_RESTAURANT_CART",
      message: "Cart belongs to another restaurant.",
    });

    const ok = await cartActions.addItem("D0099", 1, { dishName: "Masala Dosa" });
    expect(ok).toBe(false);
    expect(cartActions.getSnapshot().conflictDishPending).toEqual({
      dishId: "D0099",
      dishName: "Masala Dosa",
    });

    const emptyCart: CartResponse = {
      cart_id: null,
      version: 3,
      restaurant: null,
      items: [],
      item_count: 0,
      subtotal: 0,
      delivery_fee: 0,
      taxes: 0,
      total_amount: 0,
      estimated_eta_minutes: null,
      restaurant_is_open: null,
      budget_exceeded: false,
    };
    vi.spyOn(cartsApi, "clear").mockResolvedValueOnce(emptyCart);
    await cartActions.clearCart();
    expect(cartActions.getSnapshot().cart?.item_count).toBe(0);
  });
});
