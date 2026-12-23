import type { DietaryPreference, OrderStatus } from "@/types/api";

export function formatInr(amount: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatSpiceLabel(spiceLevel: number): string {
  if (spiceLevel <= 1) return "Mild";
  if (spiceLevel === 2) return "Gentle";
  if (spiceLevel === 3) return "Medium Spice";
  if (spiceLevel === 4) return "Spicy";
  return "Fiery";
}

export function formatDietLabel(diet: DietaryPreference): string {
  switch (diet) {
    case "veg":
      return "Vegetarian";
    case "jain":
      return "Jain";
    case "eggetarian":
      return "Eggetarian";
    case "nonveg":
      return "Non-Veg";
  }
}

export function formatToolHumanActivity(toolName: string): string {
  switch (toolName) {
    case "search_restaurants":
      return "Searching restaurants matching your cravings";
    case "get_menu":
      return "Checking menu, dietary rules, and allergens";
    case "add_to_cart":
      return "Updating your cart safely";
    case "view_cart":
      return "Calculating cart totals and ETA";
    case "preview_order":
      return "Preparing verified order summary";
    case "place_order":
      return "Submitting confirmed order";
    case "track_order":
      return "Checking live kitchen status";
    case "cancel_order":
      return "Processing order cancellation";
    default:
      return `Running ${toolName}`;
  }
}

export const ORDER_STEPS: Array<{ status: OrderStatus; label: string; subtitle: string }> = [
  { status: "PLACED", label: "Placed", subtitle: "Order received by restaurant" },
  { status: "ACCEPTED", label: "Accepted", subtitle: "Kitchen confirmed your items" },
  { status: "PREPARING", label: "Preparing", subtitle: "Chef cooking fresh now" },
  { status: "OUT_FOR_DELIVERY", label: "On the Way", subtitle: "Courier en route to you" },
  { status: "DELIVERED", label: "Delivered", subtitle: "Enjoy your meal" },
];

export function formatTimestampTime(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}
