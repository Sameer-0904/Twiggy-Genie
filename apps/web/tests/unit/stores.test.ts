import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiRequestError, cartsApi, ordersApi } from "@/lib/api-client";
import { cartActions } from "@/stores/cart-store";
import type {
  CartResponse,
  DishItem,
  OrderPreviewResponse,
  OrderResponse,
} from "@/types/api";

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

  it("updates cart optimistically on add/rapid +/-, serializes requests, and rolls back on failure", async () => {
    const sampleDish: DishItem = {
      id: "D0001",
      restaurant_id: "R001",
      restaurant_name: "Chaat Hub 1",
      cuisine: "South Indian",
      name: "Mysore Masala Dosa",
      veg_type: "veg",
      jain_friendly: false,
      spice_level: 3,
      allergens: [],
      price: 200,
      prep_minutes: 12,
      rating: 4.5,
      estimated_eta_minutes: 24,
      is_compatible_with_profile: true,
    };

    let resolveAdd!: (val: CartResponse) => void;
    const addPromise = new Promise<CartResponse>((res) => {
      resolveAdd = res;
    });
    vi.spyOn(cartsApi, "addItem").mockReturnValueOnce(addPromise);

    const serverAddCart: CartResponse = {
      cart_id: "c-1",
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
          id: "00000000-0000-0000-0000-000000000111",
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
      ],
      item_count: 1,
      subtotal: 200,
      delivery_fee: 20,
      taxes: 10,
      total_amount: 230,
      estimated_eta_minutes: 24,
      restaurant_is_open: true,
      budget_exceeded: false,
    };

    const serverQty2Cart: CartResponse = {
      ...serverAddCart,
      version: 2,
      items: [{ ...serverAddCart.items[0], quantity: 2, line_total: 400 }],
      item_count: 2,
      subtotal: 400,
      taxes: 20,
      total_amount: 440,
    };

    const updateSpy = vi
      .spyOn(cartsApi, "updateItem")
      .mockResolvedValueOnce(serverQty2Cart)
      .mockRejectedValueOnce(
        new ApiRequestError("Kitchen closed.", { status: 409, code: "RESTAURANT_CLOSED" }),
      );

    const p1 = cartActions.addItem("D0001", 1, { dishName: sampleDish.name, dish: sampleDish });
    // Optimistic state must appear synchronously BEFORE network response resolves
    const snapImmediate = cartActions.getSnapshot();
    expect(snapImmediate.cart?.item_count).toBe(1);
    expect(snapImmediate.cart?.subtotal).toBe(200);
    expect(snapImmediate.pendingMutationCount).toBe(1);

    // Rapid +1 click before POST finishes resolves real UUID cleanly via queue
    const p2 = cartActions.updateItemQuantity("optimistic-D0001", 2, "D0001");
    expect(cartActions.getSnapshot().cart?.item_count).toBe(2);
    expect(cartActions.getSnapshot().cart?.subtotal).toBe(400);

    resolveAdd(serverAddCart);
    await Promise.all([p1, p2]);

    expect(updateSpy).toHaveBeenCalledWith("00000000-0000-0000-0000-000000000111", 2);
    expect(cartActions.getSnapshot().cart?.items[0].id).toBe(
      "00000000-0000-0000-0000-000000000111",
    );
    expect(cartActions.getSnapshot().pendingMutationCount).toBe(0);

    // Failed mutation rolls back cleanly to last authoritative state (qty=2)
    await cartActions.updateItemQuantity(
      "00000000-0000-0000-0000-000000000111",
      3,
      "D0001",
    );
    expect(cartActions.getSnapshot().cart?.item_count).toBe(2);
    expect(cartActions.getSnapshot().error).toBe("Kitchen closed.");

    // Clear All must call DELETE /api/v1/carts (not /api/v1/carts/current)
    const emptyCleared: CartResponse = {
      cart_id: "c-1",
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
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify(emptyCleared), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    await cartActions.clearCart();
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/carts$/),
      expect.objectContaining({ method: "DELETE" }),
    );
    expect(cartActions.getSnapshot().cart?.item_count).toBe(0);
  });
});
