import { useSyncExternalStore } from "react";

import { cartsApi, ordersApi } from "@/lib/api-client";
import {
  applyOptimisticAdd,
  applyOptimisticClear,
  applyOptimisticSetQuantity,
} from "@/lib/cart-optimistic";
import type {
  CartResponse,
  DishItem,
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

type PendingCartOp =
  | {
      opId: number;
      kind: "add";
      dishId: string;
      quantity: number;
      replaceRestaurantCart: boolean;
      dish?: DishItem;
    }
  | {
      opId: number;
      kind: "set";
      itemId: string;
      dishId?: string;
      quantity: number;
    }
  | {
      opId: number;
      kind: "clear";
    };

export interface CartState {
  cart: CartResponse | null;
  loading: boolean;
  mutating: boolean;
  pendingMutationCount: number;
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
  pendingMutationCount: 0,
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
let lastConfirmedCart: CartResponse | null = null;
let pendingOps: PendingCartOp[] = [];
let nextOpId = 1;
let mutationEpoch = 1;
let queueChain: Promise<void> = Promise.resolve();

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

function projectCartFromConfirmed(confirmed: CartResponse | null, ops: PendingCartOp[]): CartResponse | null {
  let current = confirmed;
  for (const op of ops) {
    if (op.kind === "add") {
      current = applyOptimisticAdd(current, {
        dishId: op.dishId,
        quantity: op.quantity,
        replaceRestaurantCart: op.replaceRestaurantCart,
        dish: op.dish,
      });
    } else if (op.kind === "set") {
      current = applyOptimisticSetQuantity(current, {
        itemId: op.itemId,
        dishId: op.dishId,
        quantity: op.quantity,
      });
    } else if (op.kind === "clear") {
      current = applyOptimisticClear(current);
    }
  }
  return current;
}

function applyQueueProjection(extraPatch: Partial<CartState> = {}): void {
  const projected = projectCartFromConfirmed(lastConfirmedCart, pendingOps);
  setState({
    cart: projected,
    pendingMutationCount: pendingOps.length,
    mutating: pendingOps.length > 0,
    preview: null,
    highValueConfirmRequiredStep: false,
    ...extraPatch,
  });
}

function enqueueCartTask<T>(
  op: PendingCartOp,
  runner: () => Promise<T>,
): Promise<T> {
  const startEpoch = mutationEpoch;
  pendingOps = [...pendingOps, op];
  applyQueueProjection({
    error: null,
    conflictDishPending: null,
  });

  const taskPromise = queueChain.then(async () => {
    if (startEpoch !== mutationEpoch) {
      throw new DOMException("Aborted stale cart operation", "AbortError");
    }
    return runner();
  });

  queueChain = taskPromise.then(
    () => undefined,
    () => undefined,
  );
  return taskPromise;
}

export type ConfirmOrderOutcome =
  | { status: "need_high_value_confirm" }
  | { status: "placed"; order: OrderResponse };

function extractCartErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message) return err.message;
  const msg = (err as { message?: unknown } | null)?.message;
  return typeof msg === "string" && msg ? msg : fallback;
}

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
      lastConfirmedCart = cart;
      setState({
        cart: pendingOps.length > 0 ? projectCartFromConfirmed(cart, pendingOps) : cart,
        loading: false,
      });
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
    mutationEpoch += 1;
    pendingOps = [];
    lastConfirmedCart = cart;
    setState({
      cart,
      pendingMutationCount: 0,
      mutating: false,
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
    mutationEpoch += 1;
    pendingOps = [];
    lastConfirmedCart = null;
    setState({
      cart: null,
      pendingMutationCount: 0,
      mutating: false,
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
    {
      replaceRestaurantCart = false,
      dishName = "dish",
      dish,
    }: { replaceRestaurantCart?: boolean; dishName?: string; dish?: DishItem } = {},
  ): Promise<boolean> {
    // Immediate client check for obvious multi-restaurant collision avoids flicker & rollback
    const activeRestId = state.cart?.restaurant?.id;
    if (
      activeRestId &&
      state.cart &&
      state.cart.items.length > 0 &&
      dish &&
      dish.restaurant_id !== activeRestId &&
      !replaceRestaurantCart
    ) {
      setState({
        conflictDishPending: { dishId, dishName },
        error: "Your cart already contains items from another restaurant.",
      });
      return false;
    }

    const op: PendingCartOp = {
      opId: nextOpId++,
      kind: "add",
      dishId,
      quantity,
      replaceRestaurantCart,
      dish,
    };

    try {
      await enqueueCartTask(op, async () => {
        const authoritative = await cartsApi.addItem(dishId, quantity, replaceRestaurantCart);
        lastConfirmedCart = authoritative;
        pendingOps = pendingOps.filter((item) => item.opId !== op.opId);
        applyQueueProjection();
      });
      return true;
    } catch (err: unknown) {
      if ((err as { name?: string })?.name === "AbortError") {
        return false;
      }
      // Roll back remaining queued ops cleanly to last confirmed server state
      mutationEpoch += 1;
      pendingOps = [];
      const code = (err as { code?: string })?.code;
      const isConflict =
        (code === "RESTAURANT_CONFLICT" || code === "DIFFERENT_RESTAURANT_CART") &&
        !replaceRestaurantCart;

      setState({
        cart: lastConfirmedCart,
        pendingMutationCount: 0,
        mutating: false,
        conflictDishPending: isConflict ? { dishId, dishName } : null,
        error: extractCartErrorMessage(
          err,
          isConflict
            ? "Your cart currently belongs to another restaurant."
            : "Could not add dish to cart",
        ),
      });
      return false;
    }
  },

  dismissRestaurantConflict(): void {
    setState({ conflictDishPending: null, error: null });
  },

  async updateItemQuantity(
    itemId: string,
    quantity: number,
    dishId?: string,
  ): Promise<void> {
    const targetDishId =
      dishId ?? state.cart?.items.find((entry) => entry.id === itemId)?.dish_id;

    const op: PendingCartOp = {
      opId: nextOpId++,
      kind: "set",
      itemId,
      dishId: targetDishId,
      quantity,
    };

    try {
      await enqueueCartTask(op, async () => {
        const resolvedId =
          itemId.startsWith("optimistic-") && targetDishId
            ? lastConfirmedCart?.items.find((entry) => entry.dish_id === targetDishId)?.id
            : itemId;

        if (!resolvedId) {
          throw new Error("Item could not be synchronized with the cart yet.");
        }

        const authoritative = await cartsApi.updateItem(resolvedId, quantity);
        lastConfirmedCart = authoritative;
        pendingOps = pendingOps.filter((item) => item.opId !== op.opId);
        applyQueueProjection();
      });
    } catch (err) {
      if ((err as { name?: string })?.name === "AbortError") return;
      mutationEpoch += 1;
      pendingOps = [];
      setState({
        cart: lastConfirmedCart,
        pendingMutationCount: 0,
        mutating: false,
        error: extractCartErrorMessage(err, "Could not update item quantity"),
      });
    }
  },

  async removeItem(itemId: string, dishId?: string): Promise<void> {
    const targetDishId =
      dishId ?? state.cart?.items.find((entry) => entry.id === itemId)?.dish_id;

    const op: PendingCartOp = {
      opId: nextOpId++,
      kind: "set",
      itemId,
      dishId: targetDishId,
      quantity: 0,
    };

    try {
      await enqueueCartTask(op, async () => {
        const resolvedId =
          itemId.startsWith("optimistic-") && targetDishId
            ? lastConfirmedCart?.items.find((entry) => entry.dish_id === targetDishId)?.id
            : itemId;

        if (!resolvedId) {
          throw new Error("Item could not be synchronized with the cart yet.");
        }

        const authoritative = await cartsApi.removeItem(resolvedId);
        lastConfirmedCart = authoritative;
        pendingOps = pendingOps.filter((item) => item.opId !== op.opId);
        applyQueueProjection();
      });
    } catch (err) {
      if ((err as { name?: string })?.name === "AbortError") return;
      mutationEpoch += 1;
      pendingOps = [];
      setState({
        cart: lastConfirmedCart,
        pendingMutationCount: 0,
        mutating: false,
        error: extractCartErrorMessage(err, "Could not remove item"),
      });
    }
  },

  async clearCart(): Promise<void> {
    const op: PendingCartOp = {
      opId: nextOpId++,
      kind: "clear",
    };

    try {
      await enqueueCartTask(op, async () => {
        const authoritative = await cartsApi.clear();
        lastConfirmedCart = authoritative;
        pendingOps = pendingOps.filter((item) => item.opId !== op.opId);
        applyQueueProjection();
      });
    } catch (err) {
      if ((err as { name?: string })?.name === "AbortError") return;
      mutationEpoch += 1;
      pendingOps = [];
      setState({
        cart: lastConfirmedCart,
        pendingMutationCount: 0,
        mutating: false,
        error: extractCartErrorMessage(err, "Could not clear cart"),
      });
    }
  },

  async requestPreview(notes?: string): Promise<OrderPreviewResponse | null> {
    if (pendingOps.length > 0) {
      await queueChain;
    }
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
    if (!state.preview || pendingOps.length > 0) return null;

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
      lastConfirmedCart = null;
      pendingOps = [];
      setState({
        cart: null,
        pendingMutationCount: 0,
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
    mutationEpoch += 1;
    pendingOps = [];
    lastConfirmedCart = null;
    queueChain = Promise.resolve();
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
