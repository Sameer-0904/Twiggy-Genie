"use client";

import { useEffect } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  ChefHat,
  HelpCircle,
  ShieldAlert,
  User,
  XCircle,
} from "lucide-react";

import { DishCarousel } from "@/components/dishes/carousel-dish-card";
import { FormattedMessageText } from "@/components/genie/message-bubbles/rich-text";
import { ToolActivityTrace } from "@/components/genie/tool-call-trace/tool-activity-trace";
import { RestaurantCard } from "@/components/restaurant/restaurant-card";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { HIGH_VALUE_THRESHOLD_INR } from "@/config/constants";
import { useSmoothStream } from "@/hooks/use-smooth-stream";
import { formatInr, formatTimestampTime } from "@/lib/formatters";
import { cartActions, useCartStore } from "@/stores/cart-store";
import type { GenieUIMessage } from "@/stores/genie-store";
import type { DishItem, RestaurantSummary } from "@/types/api";

interface MessageBubbleProps {
  message: GenieUIMessage;
  isLatest: boolean;
  streaming: boolean;
  onViewDish: (dish: DishItem) => void;
  onQuickSend: (text: string) => void;
  onAskRestaurant: (restaurant: RestaurantSummary) => void;
  onStreamProgress?: () => void;
}

export function MessageBubble({
  message,
  isLatest,
  streaming,
  onViewDish,
  onQuickSend,
  onAskRestaurant,
  onStreamProgress,
}: MessageBubbleProps) {
  const { cart } = useCartStore();
  const isAssistant = message.role !== "user";
  const { displayedText, isRevealing } = useSmoothStream(
    isAssistant ? message.content : "",
    Boolean(isAssistant && message.isStreaming),
  );

  useEffect(() => {
    if (isLatest && isRevealing && displayedText) {
      onStreamProgress?.();
    }
  }, [isLatest, isRevealing, displayedText, onStreamProgress]);

  if (message.role === "user") {
    return (
      <div className="flex items-start justify-end gap-2.5">
        <div className="max-w-[78%] rounded-2xl rounded-tr-sm border border-white/[0.1] bg-[#26201A]/85 px-4 py-2.5 text-sm leading-relaxed text-[var(--text-primary)] shadow-[0_8px_24px_rgba(0,0,0,0.3)] backdrop-blur-md">
          <p className="whitespace-pre-wrap">{message.content}</p>
        </div>
        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#382F26] bg-[#201A15] text-[var(--text-secondary)]">
          <User className="h-4 w-4" />
        </div>
      </div>
    );
  }

  const hasDishes = (message.recommendations?.dishes?.length ?? 0) > 0;
  const hasRestaurants = (message.recommendations?.restaurants?.length ?? 0) > 0;
  const preview = message.confirmationPreview;
  const cartTouchedInTurn = message.toolCalls.some(
    (t) => (t.tool_name === "add_to_cart" || t.tool_name === "view_cart") && t.status === "completed",
  );
  const trimmedClarification = message.clarificationQuestion?.trim() ?? "";
  const trimmedDisplayed = displayedText.trim();
  const clarificationDuplicatesContent = Boolean(
    trimmedClarification &&
      (!trimmedDisplayed ||
        trimmedClarification.startsWith(trimmedDisplayed) ||
        trimmedDisplayed === trimmedClarification),
  );

  return (
    <div className="flex items-start gap-3">
      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#4D3B26] bg-[#1D1813] text-[var(--accent-gold)]">
        <ChefHat className="h-4 w-4" />
      </div>

      <div className="min-w-0 flex-1 space-y-3">
        {/* Tool Activity Trace (single unified streaming status when running) */}
        <ToolActivityTrace
          toolCalls={message.toolCalls}
          isStreaming={Boolean(message.isStreaming && !displayedText)}
        />

        {message.clarificationQuestion ? (
          <div className="flex items-start gap-2.5 rounded-2xl border border-[var(--accent-gold)]/40 bg-[#241B11]/85 px-4 py-3 text-xs text-[var(--text-primary)] shadow-[0_8px_24px_rgba(0,0,0,0.28)] backdrop-blur-md">
            <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent-gold)]" />
            <div>
              <p className="font-semibold text-[var(--accent-gold)]">Quick clarification</p>
              <p className="mt-0.5 text-[var(--text-primary)]">
                {clarificationDuplicatesContent && trimmedDisplayed
                  ? displayedText
                  : message.clarificationQuestion}
                {clarificationDuplicatesContent && isRevealing ? (
                  <span className="ml-0.5 inline-block h-3.5 w-1.5 animate-pulse rounded-xs bg-[var(--accent-gold)] align-middle" />
                ) : null}
              </p>
            </div>
          </div>
        ) : null}

        {/* Genie Bubble (smooth typewriter reveal once text arrives; omit if same as clarification) */}
        {displayedText && !clarificationDuplicatesContent ? (
          <div className="inline-block max-w-full rounded-2xl rounded-tl-sm border border-white/[0.09] bg-[#1B1612]/85 px-4 py-3 text-sm leading-relaxed text-[var(--text-primary)] shadow-[0_10px_30px_rgba(0,0,0,0.35)] backdrop-blur-md">
            <div>
              <FormattedMessageText content={displayedText} partial={isRevealing} />
              {isRevealing ? (
                <span className="ml-0.5 inline-block h-3.5 w-1.5 animate-pulse rounded-xs bg-[var(--accent-gold)] align-middle" />
              ) : null}
            </div>

            {!isRevealing && (cartTouchedInTurn || (cart && cart.item_count > 0 && isLatest)) ? (
              <div className="mt-2">
                <Link
                  href="/cart"
                  className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-gold)] hover:underline"
                >
                  View Cart <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
            ) : null}
          </div>
        ) : null}

        {/* Horizontal 4-Card Carousel for Dishes (Matches Screenshot) */}
        {hasDishes ? (
          <DishCarousel dishes={message.recommendations.dishes} onViewDish={onViewDish} />
        ) : hasRestaurants ? (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {message.recommendations.restaurants.slice(0, 4).map((rest) => (
              <RestaurantCard
                key={rest.id}
                restaurant={rest}
                onAskGenie={onAskRestaurant}
              />
            ))}
          </div>
        ) : null}

        {/* Order Preview & Explicit Approval Card */}
        {preview ? (
          <Card className="rounded-2xl border-[var(--accent-gold)]/45 bg-[#1B1612]/88 p-4 shadow-[0_14px_36px_rgba(0,0,0,0.42)] backdrop-blur-xl">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-wider text-[var(--accent-gold)]">
                  Order Preview &amp; Approval
                </p>
                <h4 className="font-display text-lg text-[var(--text-primary)]">
                  {preview.restaurant_name}
                </h4>
              </div>
              <Badge tone="gold" className="font-mono-tabular">
                {preview.confirmation_id}
              </Badge>
            </div>

            <div className="mt-3 space-y-1.5 text-xs">
              {preview.items.map((item) => (
                <div key={item.dish_id} className="flex justify-between">
                  <span className="text-[var(--text-primary)]">
                    {item.quantity}x {item.dish_name}
                  </span>
                  <span className="font-mono-tabular text-[var(--text-secondary)]">
                    {formatInr(item.line_total)}
                  </span>
                </div>
              ))}
              <div className="my-2 border-t border-[var(--border-subtle)]" />
              <div className="flex justify-between text-[var(--text-secondary)]">
                <span>Subtotal</span>
                <span className="font-mono-tabular">{formatInr(preview.subtotal)}</span>
              </div>
              <div className="flex justify-between text-[var(--text-secondary)]">
                <span>Delivery + Taxes</span>
                <span className="font-mono-tabular">
                  {formatInr(preview.delivery_fee + preview.taxes)}
                </span>
              </div>
              <div className="flex justify-between pt-1 text-sm font-semibold text-[var(--text-primary)]">
                <span>Total (ETA ~{preview.estimated_eta_minutes}m)</span>
                <span className="font-mono-tabular text-[var(--accent-gold)]">
                  {formatInr(preview.total_amount)}
                </span>
              </div>
            </div>

            {(preview.requires_high_value_confirmation ||
              preview.total_amount > HIGH_VALUE_THRESHOLD_INR) ? (
              <div className="mt-3 flex items-start gap-2 rounded-lg border border-[#C98A3A]/45 bg-[#C98A3A]/15 p-2.5 text-xs text-[#F2D199]">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  This order exceeds ₹2,000. Genie requires an additional confirmation before
                  final placement.
                </span>
              </div>
            ) : null}

            {isLatest && !streaming ? (
              <div className="mt-4 flex flex-wrap gap-2">
                <Button
                  className="rounded-full"
                  size="md"
                  onClick={() => {
                    cartActions.requestOrderNotifications();
                    onQuickSend("yes");
                  }}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve &amp; Place Order
                </Button>
                <Button
                  size="md"
                  variant="ghost"
                  onClick={() => onQuickSend("Wait, let me modify my cart first")}
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Hold / Modify
                </Button>
              </div>
            ) : null}
          </Card>
        ) : null}

        {/* Placed Order Card */}
        {message.placedOrder ? (
          <Card className="rounded-2xl border-[#5B8A5A]/50 bg-[#182418]/86 p-4 shadow-[0_12px_32px_rgba(0,0,0,0.38)] backdrop-blur-xl">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-5 w-5 text-[#9CC99B]" />
                <div>
                  <p className="text-sm font-semibold text-[var(--text-primary)]">
                    Order Confirmed · {message.placedOrder.restaurant_name}
                  </p>
                  <p className="font-mono-tabular text-xs text-[var(--text-secondary)]">
                    {message.placedOrder.order_id || message.placedOrder.id} ·{" "}
                    {formatInr(message.placedOrder.total_amount)}
                  </p>
                </div>
              </div>
              <Link
                href="/orders"
                className="rounded-full border border-[#5B8A5A]/50 bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[#9CC99B] hover:bg-[#5B8A5A]/20"
              >
                Track Order
              </Link>
            </div>
          </Card>
        ) : null}

        {!isRevealing && message.createdAt ? (
          <p className="font-mono-tabular text-[11px] text-[var(--text-muted)]">
            {formatTimestampTime(message.createdAt)}
          </p>
        ) : null}
      </div>
    </div>
  );
}
