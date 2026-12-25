import { API_BASE_URL } from "@/config/constants";
import { clearStoredAccessToken, getStoredAccessToken } from "@/lib/auth";
import type {
  ApiErrorEnvelope,
  AuthenticatedUserResponse,
  CartResponse,
  ContextualRecommendationsResponse,
  ConversationDetailDTO,
  ConversationSummaryDTO,
  GoogleOAuthUrlResponse,
  GroupCartResponse,
  OrderListResponse,
  OrderPreviewResponse,
  OrderResponse,
  OrderTrackResponse,
  RestaurantListResponse,
  RestaurantMenuResponse,
  RestaurantSummary,
  UserAddress,
  UserAddressCreatePayload,
  UserProfileResponse,
  UserProfileUpdatePayload,
} from "@/types/api";

export class ApiRequestError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(
    message: string,
    {
      status,
      code,
      details = {},
    }: { status: number; code: string; details?: Record<string, unknown> },
  ) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function registerUnauthorizedHandler(handler: () => void): void {
  unauthorizedHandler = handler;
}

export async function parseErrorResponse(response: Response): Promise<ApiRequestError> {
  try {
    const body = (await response.json()) as Partial<ApiErrorEnvelope> & { detail?: string };
    if (body?.error?.message) {
      return new ApiRequestError(body.error.message, {
        status: response.status,
        code: body.error.code || "API_ERROR",
        details: body.error.details || {},
      });
    }
    if (typeof body?.detail === "string") {
      return new ApiRequestError(body.detail, {
        status: response.status,
        code: "HTTP_ERROR",
      });
    }
  } catch {
    // Response is not JSON
  }
  return new ApiRequestError(`Request failed with status ${response.status}`, {
    status: response.status,
    code: "HTTP_ERROR",
  });
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [key, val] of Object.entries(params)) {
    if (val === undefined || val === null || val === "") continue;
    qs.set(key, String(val));
  }
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { tokenOverride?: string | null; skipAuthRedirect?: boolean } = {},
): Promise<T> {
  const { tokenOverride, skipAuthRedirect, headers, ...rest } = options;
  const token = tokenOverride ?? getStoredAccessToken();
  const mergedHeaders = new Headers(headers);

  if (!mergedHeaders.has("Content-Type") && rest.body && typeof rest.body === "string") {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: mergedHeaders,
  });

  if (response.status === 401 && !skipAuthRedirect) {
    clearStoredAccessToken();
    unauthorizedHandler?.();
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const authApi = {
  getGoogleUrl: (redirectTo?: string) =>
    apiFetch<GoogleOAuthUrlResponse>(
      `/api/v1/auth/google/url${buildQuery({ redirect_to: redirectTo })}`,
      { skipAuthRedirect: true },
    ),
  syncSession: (token: string) =>
    apiFetch<AuthenticatedUserResponse>("/api/v1/auth/session", {
      method: "POST",
      tokenOverride: token,
      skipAuthRedirect: true,
    }),
  getMe: () => apiFetch<AuthenticatedUserResponse>("/api/v1/auth/me"),
};

export const usersApi = {
  getProfile: () => apiFetch<UserProfileResponse>("/api/v1/users/me"),
  updateProfile: (payload: UserProfileUpdatePayload) =>
    apiFetch<UserProfileResponse>("/api/v1/users/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listAddresses: () => apiFetch<UserAddress[]>("/api/v1/users/me/addresses"),
  createAddress: (payload: UserAddressCreatePayload) =>
    apiFetch<UserAddress>("/api/v1/users/me/addresses", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAddress: (id: string, payload: Partial<UserAddressCreatePayload>) =>
    apiFetch<UserAddress>(`/api/v1/users/me/addresses/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteAddress: (id: string) =>
    apiFetch<void>(`/api/v1/users/me/addresses/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
};

export const restaurantsApi = {
  list: (params: {
    city?: string;
    cuisine?: string;
    query?: string;
    veg_only?: boolean;
    jain_only?: boolean;
    open_only?: boolean;
    min_rating?: number;
    max_price_band?: number;
    max_dish_price?: number;
    max_eta_minutes?: number;
    lat?: number;
    lng?: number;
    sort_by?: "rating" | "eta" | "price_band";
    page?: number;
    page_size?: number;
  }) => apiFetch<RestaurantListResponse>(`/api/v1/restaurants${buildQuery(params)}`),
  getDetail: (id: string, lat?: number, lng?: number) =>
    apiFetch<RestaurantSummary>(
      `/api/v1/restaurants/${encodeURIComponent(id)}${buildQuery({ lat, lng })}`,
    ),
  getMenu: (
    id: string,
    params: {
      veg_type?: "veg" | "egg" | "nonveg";
      jain_only?: boolean;
      min_spice?: number;
      max_spice?: number;
      exclude_allergens?: string[];
      max_price?: number;
      query?: string;
      max_eta_minutes?: number;
      lat?: number;
      lng?: number;
    } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.veg_type) qs.set("veg_type", params.veg_type);
    if (params.jain_only) qs.set("jain_only", "true");
    if (params.min_spice !== undefined) qs.set("min_spice", String(params.min_spice));
    if (params.max_spice !== undefined) qs.set("max_spice", String(params.max_spice));
    if (params.max_price !== undefined) qs.set("max_price", String(params.max_price));
    if (params.query) qs.set("query", params.query);
    if (params.max_eta_minutes !== undefined) {
      qs.set("max_eta_minutes", String(params.max_eta_minutes));
    }
    if (params.lat !== undefined && params.lng !== undefined) {
      qs.set("lat", String(params.lat));
      qs.set("lng", String(params.lng));
    }
    if (params.exclude_allergens?.length) {
      qs.set("exclude_allergens", params.exclude_allergens.join(","));
    }
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<RestaurantMenuResponse>(
      `/api/v1/restaurants/${encodeURIComponent(id)}/menu${suffix}`,
    );
  },
};

export const cartsApi = {
  getCurrent: () => apiFetch<CartResponse>("/api/v1/carts/current"),
  addItem: (dishId: string, quantity = 1, replaceRestaurantCart = false) =>
    apiFetch<CartResponse>("/api/v1/carts/items", {
      method: "POST",
      body: JSON.stringify({
        dish_id: dishId,
        quantity,
        replace_restaurant_cart: replaceRestaurantCart,
      }),
    }),
  updateItem: (itemId: string, quantity: number) =>
    apiFetch<CartResponse>(`/api/v1/carts/items/${encodeURIComponent(itemId)}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),
  removeItem: (itemId: string) =>
    apiFetch<CartResponse>(`/api/v1/carts/items/${encodeURIComponent(itemId)}`, {
      method: "DELETE",
    }),
  clear: () =>
    apiFetch<CartResponse>("/api/v1/carts/current", {
      method: "DELETE",
    }),
};

export const ordersApi = {
  preview: (payload: { notes?: string; address_id?: string } = {}) =>
    apiFetch<OrderPreviewResponse>("/api/v1/orders/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  confirm: (
    payload: {
      confirmation_id: string;
      high_value_confirmed: boolean;
      idempotency_key?: string;
    },
  ) =>
    apiFetch<OrderResponse>("/api/v1/orders/confirm", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  list: (page = 1, pageSize = 20) =>
    apiFetch<OrderListResponse>(`/api/v1/orders${buildQuery({ page, page_size: pageSize })}`),
  getDetail: (orderId: string) =>
    apiFetch<OrderResponse>(`/api/v1/orders/${encodeURIComponent(orderId)}`),
  track: (orderId: string) =>
    apiFetch<OrderTrackResponse>(`/api/v1/orders/${encodeURIComponent(orderId)}/track`),
  cancel: (orderId: string, reason?: string) =>
    apiFetch<OrderResponse>(`/api/v1/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason: reason || null }),
    }),
};

export const genieApi = {
  listConversations: (limit = 25) =>
    apiFetch<ConversationSummaryDTO[]>(`/api/v1/genie/conversations${buildQuery({ limit })}`),
  getConversation: (id: string) =>
    apiFetch<ConversationDetailDTO>(`/api/v1/genie/conversations/${encodeURIComponent(id)}`),
  deleteConversation: (id: string) =>
    apiFetch<void>(`/api/v1/genie/conversations/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
};

export const recommendationsApi = {
  getContextual: (params: { client_hour?: number; include_weather?: boolean; limit?: number } = {}) =>
    apiFetch<ContextualRecommendationsResponse>(
      `/api/v1/recommendations/contextual${buildQuery(params)}`,
    ),
};

export const groupCartsApi = {
  create: (payload: { title: string; restaurant_id?: string | null }) =>
    apiFetch<GroupCartResponse>("/api/v1/group-carts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getByCode: (shareCode: string) =>
    apiFetch<GroupCartResponse>(`/api/v1/group-carts/${encodeURIComponent(shareCode)}`, {
      skipAuthRedirect: true,
    }),
  addItem: (
    shareCode: string,
    payload: { dish_id: string; participant_name: string; quantity?: number; note?: string | null },
  ) =>
    apiFetch<GroupCartResponse>(`/api/v1/group-carts/${encodeURIComponent(shareCode)}/items`, {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRedirect: true,
    }),
  removeItem: (shareCode: string, itemId: string, participantName?: string) =>
    apiFetch<GroupCartResponse>(
      `/api/v1/group-carts/${encodeURIComponent(shareCode)}/items/${encodeURIComponent(itemId)}${buildQuery({ participant_name: participantName })}`,
      {
        method: "DELETE",
        skipAuthRedirect: true,
      },
    ),
  syncToCart: (shareCode: string) =>
    apiFetch<CartResponse>(
      `/api/v1/group-carts/${encodeURIComponent(shareCode)}/sync-to-cart`,
      { method: "POST" },
    ),
};
