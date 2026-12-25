export type DietaryPreference = "veg" | "jain" | "eggetarian" | "nonveg";
export type VegType = "veg" | "egg" | "nonveg";
export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export interface GoogleOAuthUrlResponse {
  url: string;
}

export interface AuthenticatedUserResponse {
  id: string;
  email: string;
  full_name: string;
  avatar_url: string | null;
  auth_provider: string;
  is_eval_user: boolean;
  diet: DietaryPreference;
  allergens: string[];
  city: string;
  default_budget: number | null;
  session_token?: string | null;
  expires_in_seconds?: number | null;
}

export interface UserAddress {
  id: string;
  label: string;
  address_line: string;
  city: string;
  lat: number | null;
  lng: number | null;
  is_default: boolean;
}

export interface UserAddressCreatePayload {
  label: string;
  address_line: string;
  city: string;
  lat?: number | null;
  lng?: number | null;
  is_default: boolean;
}

export interface UserProfileResponse extends AuthenticatedUserResponse {
  addresses: UserAddress[];
}

export interface UserProfileUpdatePayload {
  full_name?: string;
  diet?: DietaryPreference;
  allergens?: string[];
  city?: string;
  default_budget?: number | null;
}

export interface RestaurantSummary {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  lat?: number;
  lng?: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  dish_count: number;
  veg_dish_count: number;
  jain_dish_count: number;
  min_dish_price: number | null;
  max_dish_price: number | null;
  estimated_travel_minutes: number | null;
  estimated_min_eta_minutes: number | null;
  city_centroid_fallback_used?: boolean;
  injection_sanitized?: boolean;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface RestaurantListResponse {
  items: RestaurantSummary[];
  pagination: PaginationMeta;
}

export interface DishItem {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  estimated_eta_minutes: number | null;
  is_compatible_with_profile?: boolean;
  incompatibility_reasons?: string[];
  restaurant_name?: string;
  cuisine?: string;
}

export interface RestaurantMenuResponse {
  restaurant: RestaurantSummary;
  items: DishItem[];
  total_items: number;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  allergens: string[];
  unit_price: number;
  quantity: number;
  line_total: number;
  prep_minutes: number;
  contributors?: string[];
}

export interface CartRestaurantSummary {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  is_open: boolean;
}

export interface CartResponse {
  cart_id: string | null;
  version: number;
  restaurant: CartRestaurantSummary | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total_amount: number;
  estimated_eta_minutes: number | null;
  restaurant_is_open: boolean | null;
  budget_exceeded: boolean;
}

export interface PreviewItemSummary {
  dish_id: string;
  dish_name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  allergens: string[];
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface OrderPreviewResponse {
  confirmation_id: string;
  expires_at: string;
  cart_id: string;
  cart_version: number;
  restaurant_id: string;
  restaurant_name: string;
  delivery_address: string;
  delivery_city: string;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total_amount: number;
  estimated_eta_minutes: number;
  budget_exceeded: boolean;
  requires_high_value_confirmation: boolean;
  items: PreviewItemSummary[];
  notes: string | null;
}

export interface OrderItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: VegType;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface OrderStatusEvent {
  from_status: OrderStatus | null;
  to_status: OrderStatus;
  actor: string;
  note: string | null;
  created_at: string;
}

export interface OrderResponse {
  id: string;
  order_id?: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: OrderStatus;
  delivery_address: string;
  delivery_city: string;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total_amount: number;
  estimated_eta_minutes: number;
  can_cancel: boolean;
  notes: string | null;
  cancellation_reason: string | null;
  placed_at: string;
  accepted_at: string | null;
  preparing_at: string | null;
  out_for_delivery_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  items: OrderItem[];
  timeline: OrderStatusEvent[];
}

export interface OrderListResponse {
  items: OrderResponse[];
  pagination: PaginationMeta;
}

export interface OrderTrackResponse {
  order_id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: OrderStatus;
  estimated_eta_minutes: number;
  can_cancel: boolean;
  placed_at: string;
  accepted_at: string | null;
  preparing_at: string | null;
  out_for_delivery_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  timeline: OrderStatusEvent[];
}

export interface GenieToolCallRecord {
  tool_call_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: "running" | "completed" | "failed" | "blocked";
  summary: string;
  error_code?: string | null;
  duration_ms: number;
}

export interface GenieCatalogRecommendations {
  restaurants: RestaurantSummary[];
  dishes: DishItem[];
}

export interface GenieUsageStats {
  model: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  tool_calls_count: number;
  latency_ms: number;
  llm_ms?: number;
  mcp_ms?: number;
  db_ms?: number;
}

export interface WeatherSnapshot {
  city: string;
  temperature_c: number;
  condition: string;
  is_rainy: boolean;
  source: string;
}

export interface UsualFavoriteItem {
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  cuisine: string;
  order_count: number;
  price: number;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
}

export interface ContextualRecommendationsResponse {
  meal_window: string;
  greeting: string;
  context_label: string;
  weather: WeatherSnapshot | null;
  time_prompts: string[];
  usual_favorites: UsualFavoriteItem[];
  contextual_dishes: DishItem[];
}

export interface GroupCartItemResponse {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  participant_name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  note: string | null;
}

export interface GroupCartResponse {
  id: string;
  share_code: string;
  title: string;
  status: "OPEN" | "LOCKED" | "CLOSED";
  host_label: string;
  host_city: string;
  host_diet: DietaryPreference;
  host_allergens: string[];
  is_owner: boolean;
  restaurant: CartRestaurantSummary | null;
  items: GroupCartItemResponse[];
  participant_count: number;
  item_count: number;
  subtotal: number;
  expires_at: string;
  created_at: string;
}

export interface GenieChatResponse {
  conversation_id: string;
  conversation_title?: string;
  message: string;
  clarification_required: boolean;
  confirmation_required: boolean;
  pending_confirmation_id: string | null;
  requires_high_value_confirmation: boolean;
  cart: CartResponse | null;
  order: (OrderResponse & { order_id?: string }) | null;
  tool_calls: GenieToolCallRecord[];
  recommendations: GenieCatalogRecommendations;
  usage: GenieUsageStats;
}

export interface ConversationSummaryDTO {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessageDTO {
  id: string;
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls: GenieToolCallRecord[];
  recommendations: GenieCatalogRecommendations;
  created_at: string;
}

export interface ConversationDetailDTO {
  id: string;
  title: string;
  context_state: Record<string, unknown>;
  messages: ConversationMessageDTO[];
  created_at: string;
  updated_at: string;
}

export type GenieSSEEvent =
  | {
      event: "tool_call_started";
      data: { tool_call_id: string; tool_name: string; arguments: Record<string, unknown> };
    }
  | {
      event: "tool_call_completed";
      data: { tool_call_id: string; tool_name: string; summary: string; duration_ms: number };
    }
  | {
      event: "tool_call_failed";
      data: { tool_call_id: string; tool_name: string; error_code: string; message: string };
    }
  | {
      event: "catalog_results";
      data: {
        source_tool: "search_restaurants" | "get_menu";
        restaurants: RestaurantSummary[];
        dishes: DishItem[];
      };
    }
  | { event: "clarification_required"; data: { question: string } }
  | { event: "cart_updated"; data: { cart: CartResponse | null } }
  | {
      event: "confirmation_required";
      data: { preview: OrderPreviewResponse; requires_high_value_confirmation: boolean };
    }
  | { event: "order_placed"; data: { order: OrderResponse & { order_id?: string } } }
  | { event: "token"; data: { delta: string } }
  | { event: "done"; data: GenieChatResponse }
  | { event: "error"; data: { code: string; message: string } };
