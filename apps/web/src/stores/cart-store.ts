import { useSyncExternalStore } from "react";

import { cartsApi, ordersApi } from "@/lib/api-client";
import type {
  CartResponse,
  OrderPreviewResponse,
  OrderResponse,
  OrderTrackResponse,
} from "@/types/api";

export interface OrderArrivalNotice {
  orderId: string;
  restaurantName: string;
  status: "OUT_FOR_DELIVERY" | "DELIVERED";
  etaMinutes: number;
}

export interface CartState {
  cart: CartResponse | null;
  loading: boolean;
  mutating: boolean;
  orderMutating: boolean;
  preview: OrderPreviewResponse | null;
  highValueConfirmRequiredStep: boolean;
  activeOrder: OrderTrackResponse | null;
  arrivalNotice: OrderArrivalNotice | null;
  error: string | null;
  orderError: string | null;
  conflictDishPending: { dishId: string; dishName: string } | null;
}

const initialState: CartState = {
  cart: null,
  loading: false,
  mutating: false,
  orderMutating: false,
  preview: null,
  highValueConfirmRequiredStep: false,
  activeOrder: null,
  arrivalNotice: null,
  error: null,
  orderError: null,
  conflictDishPending: null,
};

let state: CartState = { ...initialState };
const listeners = new Set<() => void>();
const milestoneHandlers = new Set<(order: OrderTrackResponse) => void>();

export function registerOrderMilestoneHandler(
  handler: (order: OrderTrackResponse) => void,
): () => void {
  milestoneHandlers.add(handler);
  return () => milestoneHandlers.delete(handler);
}

function emit(): void {
  for (const listener of listeners) {
    listener();
  }
}

function setState(patch: Partial<CartState>): void {
  state = { ...state, ...patch };
  emit();
}

export type ConfirmOrderOutcome =
  | { status: "need_high_value_confirm" }
  | { status: "placed"; order: OrderResponse };

const TERMINAL_ORDER_STATUSES = new Set(["DELIVERED", "CANCELLED"]);

export const cartActions = {
  getSnapshot(): CartState {
    return state;
  },

  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },

  requestOrderNotifications(): void {
    if (typeof window === "undefined" || typeof Notification === "undefined") return;
    if (Notification.permission === "default") {
      void Notification.requestPermission().catch(() => {});
    }
  },

  dismissArrivalNotice(): void {
    setState({ arrivalNotice: null });
  },

  dismissActiveOrder(): void {
    setState({ activeOrder: null, orderError: null, arrivalNotice: null });
  },

  async loadCart(): Promise<void> {
    setState({ loading: true, error: null });
    try {
      const cart = await cartsApi.getCurrent();
      setState({ cart, loading: false });
    } catch (err) {
      setState({
        loading: false,
        error: err instanceof Error ? err.message : "Unable to load cart",
      });
    }
  },

  async loadLatestActiveOrder(): Promise<void> {
    try {
      const list = await ordersApi.list(1, 5);
      const active = list.items.find((o) => !TERMINAL_ORDER_STATUSES.has(o.status));
      if (active) {
        const tracked = await ordersApi.track(active.id);
        setState({ activeOrder: tracked, orderError: null });
      } else {
        setState({ activeOrder: null, orderError: null });
      }
    } catch {
      // Non-critical initial sync failure
    }
  },

  applyStreamCart(cart: CartResponse | null): void {
    setState({
      cart,
      preview: null,
      highValueConfirmRequiredStep: false,
      conflictDishPending: null,
      error: null,
    });
  },

  applyStreamPreview(preview: OrderPreviewResponse): void {
    setState({
      preview,
      highValueConfirmRequiredStep: false,
      error: null,
    });
  },

  async applyStreamOrderPlaced(orderId: string): Promise<void> {
    setState({
      cart: null,
      preview: null,
      highValueConfirmRequiredStep: false,
      error: null,
      orderError: null,
    });
    if (orderId) {
      await cartActions.refreshActiveOrder(orderId);
    }
  },

  async syncOrderIfActive(): Promise<void> {
    if (state.activeOrder?.order_id) {
      await cartActions.refreshActiveOrder(state.activeOrder.order_id);
    } else {
      await cartActions.loadLatestActiveOrder();
    }
  },

  async addItem(
    dishId: string,
    quantity = 1,
    { replaceRestaurantCart = false, dishName = "dish" } = {},
  ): Promise<boolean> {
    setState({ mutating: true, error: null, conflictDishPending: null });
    try {
      const cart = await cartsApi.addItem(dishId, quantity, replaceRestaurantCart);
      setState({
        cart,
        mutating: false,
        preview: null,
        highValueConfirmRequiredStep: false,
      });
      return true;
    } catch (err: unknown) {
      const code = (err as { code?: string })?.code;
      if (code === "DIFFERENT_RESTAURANT_CART" && !replaceRestaurantCart) {
        setState({
          mutating: false,
          conflictDishPending: { dishId, dishName },
          error:
            err instanceof Error
              ? err.message
              : "Your cart currently belongs to another restaurant.",
        });
        return false;
      }
      setState({
        mutating: false,
        error: err instanceof Error ? err.message : "Could not add dish to cart",
      });
      return false;
    }
  },

  dismissRestaurantConflict(): void {
    setState({ conflictDishPending: null, error: null });
  },

  async updateItemQuantity(itemId: string, quantity: number): Promise<void> {
    setState({ mutating: true, error: null });
    try {
      const cart = await cartsApi.updateItem(itemId, quantity);
      setState({
        cart,
        mutating: false,
        preview: null,
        highValueConfirmRequiredStep: false,
      });
    } catch (err) {
      setState({
        mutating: false,
        error: err instanceof Error ? err.message : "Could not update item quantity",
      });
    }
  },

  async removeItem(itemId: string): Promise<void> {
    setState({ mutating: true, error: null });
    try {
      const cart = await cartsApi.removeItem(itemId);
      setState({
        cart,
        mutating: false,
        preview: null,
        highValueConfirmRequiredStep: false,
      });
    } catch (err) {
      setState({
        mutating: false,
        error: err instanceof Error ? err.message : "Could not remove item",
      });
    }
  },

  async clearCart(): Promise<void> {
    setState({ mutating: true, error: null });
    try {
      const cart = await cartsApi.clear();
      setState({
        cart,
        mutating: false,
        preview: null,
        highValueConfirmRequiredStep: false,
      });
    } catch (err) {
      setState({
        mutating: false,
        error: err instanceof Error ? err.message : "Could not clear cart",
      });
    }
  },

  async requestPreview(notes?: string): Promise<OrderPreviewResponse | null> {
    setState({ mutating: true, error: null });
    try {
      const preview = await ordersApi.preview({ notes });
      setState({
        preview,
        mutating: false,
        highValueConfirmRequiredStep: false,
      });
      return preview;
    } catch (err) {
      setState({
        mutating: false,
        error: err instanceof Error ? err.message : "Could not preview order",
      });
      return null;
    }
  },

  dismissPreview(): void {
    setState({ preview: null, highValueConfirmRequiredStep: false, error: null });
  },

  async confirmPreview(idempotencyKey?: string): Promise<ConfirmOrderOutcome | null> {
    if (!state.preview) return null;

    if (
      state.preview.requires_high_value_confirmation &&
      !state.highValueConfirmRequiredStep
    ) {
      setState({ highValueConfirmRequiredStep: true });
      return { status: "need_high_value_confirm" };
    }

    cartActions.requestOrderNotifications();
    setState({ mutating: true, error: null, orderError: null });
    try {
      const order = await ordersApi.confirm({
        confirmation_id: state.preview.confirmation_id,
        high_value_confirmed: state.preview.requires_high_value_confirmation,
        idempotency_key: idempotencyKey || `web-${state.preview.confirmation_id}`,
      });
      setState({
        cart: null,
        preview: null,
        highValueConfirmRequiredStep: false,
        mutating: false,
      });
      await cartActions.refreshActiveOrder(order.id);
      return { status: "placed", order };
    } catch (err) {
      setState({
        mutating: false,
        error: err instanceof Error ? err.message : "Order placement failed",
      });
      return null;
    }
  },

  async refreshActiveOrder(orderId: string): Promise<void> {
    try {
      const prevStatus = state.activeOrder?.order_id === orderId ? state.activeOrder.status : null;
      const tracked = await ordersApi.track(orderId);
      const nextArrival =
        prevStatus &&
        prevStatus !== tracked.status &&
        (tracked.status === "OUT_FOR_DELIVERY" || tracked.status === "DELIVERED")
          ? {
              orderId: tracked.order_id,
              restaurantName: tracked.restaurant_name,
              status: tracked.status,
              etaMinutes: tracked.estimated_eta_minutes,
            }
          : state.arrivalNotice;

      setState({
        activeOrder: tracked,
        orderError: null,
        arrivalNotice: nextArrival,
      });
      if (prevStatus && prevStatus !== tracked.status) {
        for (const handler of milestoneHandlers) {
          handler(tracked);
        }
      }
    } catch {
      // Retain existing state cleanly on transient polling error
    }
  },

  async cancelActiveOrder(orderId: string, reason?: string): Promise<void> {
    setState({ orderMutating: true, orderError: null });
    try {
      await ordersApi.cancel(orderId, reason);
      const tracked = await ordersApi.track(orderId);
      setState({ activeOrder: tracked, orderMutating: false, orderError: null });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Could not cancel order";
      try {
        const latest = await ordersApi.track(orderId);
        setState({ activeOrder: latest, orderMutating: false, orderError: message });
      } catch {
        setState({ orderMutating: false, orderError: message });
      }
    }
  },

  reset(): void {
    state = { ...initialState };
    emit();
  },
};

export function useCartStore(): CartState {
  return useSyncExternalStore(
    cartActions.subscribe,
    cartActions.getSnapshot,
    cartActions.getSnapshot,
  );
}
