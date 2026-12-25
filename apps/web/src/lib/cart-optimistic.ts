import type { CartItem, CartResponse, DishItem } from "@/types/api";

const FREE_DELIVERY_THRESHOLD_INR = 500;
const DEFAULT_DELIVERY_FEE_INR = 20;
const GST_RATE = 0.05;
const MAX_ITEM_QUANTITY = 20;

export function recalculateOptimisticCart(
  cart: CartResponse,
  userBudget?: number | null,
): CartResponse {
  if (cart.items.length === 0) {
    return {
      ...cart,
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
  }

  let subtotal = 0;
  let itemCount = 0;
  let maxPrep = 0;
  const items: CartItem[] = cart.items.map((item) => {
    const qty = Math.max(1, Math.min(MAX_ITEM_QUANTITY, item.quantity));
    const lineTotal = item.unit_price * qty;
    subtotal += lineTotal;
    itemCount += qty;
    if ((item.prep_minutes ?? 0) > maxPrep) {
      maxPrep = item.prep_minutes ?? 0;
    }
    return {
      ...item,
      quantity: qty,
      line_total: lineTotal,
    };
  });

  const deliveryFee =
    subtotal <= 0
      ? 0
      : subtotal >= FREE_DELIVERY_THRESHOLD_INR
        ? 0
        : cart.delivery_fee > 0
          ? cart.delivery_fee
          : DEFAULT_DELIVERY_FEE_INR;
  const taxes = Math.round(subtotal * GST_RATE);
  const totalAmount = subtotal + deliveryFee + taxes;
  const budgetExceeded = Boolean(userBudget && totalAmount > userBudget);

  return {
    ...cart,
    items,
    item_count: itemCount,
    subtotal,
    delivery_fee: deliveryFee,
    taxes,
    total_amount: totalAmount,
    estimated_eta_minutes:
      cart.estimated_eta_minutes ?? (maxPrep > 0 ? maxPrep + 12 : null),
    budget_exceeded: budgetExceeded,
  };
}

export function applyOptimisticAdd(
  baseCart: CartResponse | null,
  params: {
    dishId: string;
    quantity: number;
    replaceRestaurantCart?: boolean;
    dish?: DishItem;
    userBudget?: number | null;
  },
): CartResponse | null {
  const { dishId, quantity, replaceRestaurantCart = false, dish, userBudget } = params;
  const activeRestId = baseCart?.restaurant?.id;
  const switchingRestaurant = Boolean(
    activeRestId &&
      baseCart &&
      baseCart.items.length > 0 &&
      dish &&
      dish.restaurant_id !== activeRestId,
  );

  if (switchingRestaurant && !replaceRestaurantCart) {
    return baseCart;
  }

  const seedCart: CartResponse =
    !baseCart || (switchingRestaurant && replaceRestaurantCart)
      ? {
          cart_id: baseCart?.cart_id ?? null,
          version: (baseCart?.version ?? 0) + 1,
          restaurant: dish
            ? {
                id: dish.restaurant_id,
                name: dish.restaurant_name || dish.restaurant_id,
                city: "",
                cuisine: dish.cuisine || "",
                is_open: true,
              }
            : null,
          items: [],
          item_count: 0,
          subtotal: 0,
          delivery_fee: 0,
          taxes: 0,
          total_amount: 0,
          estimated_eta_minutes: dish?.estimated_eta_minutes ?? (dish ? dish.prep_minutes + 12 : null),
          restaurant_is_open: true,
          budget_exceeded: false,
        }
      : baseCart;

  const existing = seedCart.items.find((i) => i.dish_id === dishId);
  if (existing) {
    const updatedItems = seedCart.items.map((item) =>
      item.dish_id === dishId
        ? {
            ...item,
            quantity: Math.min(MAX_ITEM_QUANTITY, item.quantity + quantity),
          }
        : item,
    );
    return recalculateOptimisticCart({ ...seedCart, items: updatedItems }, userBudget);
  }

  if (!dish) {
    return baseCart;
  }

  const nextItem: CartItem = {
    id: `optimistic-${dish.id}`,
    dish_id: dish.id,
    dish_name: dish.name,
    veg_type: dish.veg_type,
    jain_friendly: dish.jain_friendly,
    allergens: dish.allergens || [],
    unit_price: dish.price,
    quantity: Math.max(1, Math.min(MAX_ITEM_QUANTITY, quantity)),
    line_total: dish.price * Math.max(1, quantity),
    prep_minutes: dish.prep_minutes,
  };

  return recalculateOptimisticCart(
    {
      ...seedCart,
      restaurant: seedCart.restaurant ?? {
        id: dish.restaurant_id,
        name: dish.restaurant_name || dish.restaurant_id,
        city: "",
        cuisine: dish.cuisine || "",
        is_open: true,
      },
      items: [...seedCart.items, nextItem],
      estimated_eta_minutes:
        seedCart.estimated_eta_minutes ?? dish.estimated_eta_minutes ?? dish.prep_minutes + 12,
      restaurant_is_open: true,
    },
    userBudget,
  );
}

export function applyOptimisticSetQuantity(
  baseCart: CartResponse | null,
  params: {
    itemId?: string;
    dishId?: string;
    quantity: number;
    userBudget?: number | null;
  },
): CartResponse | null {
  if (!baseCart) return null;
  const { itemId, dishId, quantity, userBudget } = params;
  const matchesTarget = (item: CartItem) =>
    (itemId && item.id === itemId) || (dishId && item.dish_id === dishId);

  const nextItems =
    quantity <= 0
      ? baseCart.items.filter((item) => !matchesTarget(item))
      : baseCart.items.map((item) =>
          matchesTarget(item) ? { ...item, quantity } : item,
        );

  return recalculateOptimisticCart({ ...baseCart, items: nextItems }, userBudget);
}

export function applyOptimisticClear(baseCart: CartResponse | null): CartResponse | null {
  if (!baseCart) return null;
  return recalculateOptimisticCart({ ...baseCart, items: [] });
}
