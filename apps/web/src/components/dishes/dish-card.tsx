"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { Clock, Info, Plus, ShieldAlert, Star } from "lucide-react";

import { Badge, Button, Card, DietMarker, SpiceMeter, cn } from "@/components/ui/primitives";
import { FALLBACK_PLATE_IMAGE, resolveFoodImage } from "@/lib/food-images";
import { formatInr } from "@/lib/formatters";
import { cartActions, useCartStore } from "@/stores/cart-store";
import type { DishItem } from "@/types/api";

interface DishCardProps {
  dish: DishItem;
  compact?: boolean;
  onViewDetails?: (dish: DishItem) => void;
}

export function DishCard({ dish, compact = false, onViewDetails }: DishCardProps) {
  const { mutating } = useCartStore();
  const [imgSrc, setImgSrc] = useState(() => resolveFoodImage(dish.name, dish.cuisine));
  const [addedFeedback, setAddedFeedback] = useState(false);
  const feedbackTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (feedbackTimerRef.current !== null) {
        window.clearTimeout(feedbackTimerRef.current);
      }
    };
  }, []);

  async function handleAdd(): Promise<void> {
    const ok = await cartActions.addItem(dish.id, 1, { dishName: dish.name });
    if (ok) {
      setAddedFeedback(true);
      if (feedbackTimerRef.current !== null) {
        window.clearTimeout(feedbackTimerRef.current);
      }
      feedbackTimerRef.current = window.setTimeout(() => {
        setAddedFeedback(false);
        feedbackTimerRef.current = null;
      }, 1400);
    }
  }

  return (
    <Card
      className={cn(
        "group flex flex-col overflow-hidden transition-colors duration-150 hover:border-[var(--border-strong)] hover:bg-[var(--bg-card-hover)]",
      )}
    >
      {/* Food Photography */}
      <div className={cn("relative w-full overflow-hidden bg-[#14100D]", compact ? "h-32" : "h-40")}>
        <Image
          src={imgSrc}
          alt={dish.name}
          fill
          sizes="(max-width: 768px) 100vw, 320px"
          className="object-cover transition-transform duration-300 group-hover:scale-[1.03]"
          onError={() => {
            if (imgSrc !== FALLBACK_PLATE_IMAGE) {
              setImgSrc(FALLBACK_PLATE_IMAGE);
            }
          }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#0F0D0B]/85 via-transparent to-transparent" />

        <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
          <div className="rounded-full border border-white/10 bg-[#0F0D0B]/80 px-2 py-1 backdrop-blur-md">
            <DietMarker vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
          </div>
        </div>

        <div className="absolute bottom-2 left-2.5 right-2.5 flex items-center justify-between text-xs text-white">
          <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-[#0F0D0B]/75 px-2 py-0.5 text-[11px] font-medium backdrop-blur-md">
            <Star className="h-3 w-3 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
            {dish.rating.toFixed(1)}
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-[#0F0D0B]/75 px-2 py-0.5 text-[11px] text-[#E6DDD0] backdrop-blur-md">
            <Clock className="h-3 w-3 text-[var(--accent-gold)]" />
            {dish.estimated_eta_minutes
              ? `${dish.estimated_eta_minutes}m ETA`
              : `${dish.prep_minutes}m prep`}
          </span>
        </div>
      </div>

      {/* Details */}
      <div className="flex flex-1 flex-col p-3.5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="line-clamp-1 text-sm font-semibold text-[var(--text-primary)]">
              {dish.name}
            </h3>
            {dish.restaurant_name ? (
              <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
                {dish.restaurant_name}
                {dish.cuisine ? ` · ${dish.cuisine}` : ""}
              </p>
            ) : dish.cuisine ? (
              <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
                {dish.cuisine}
              </p>
            ) : null}
          </div>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <SpiceMeter level={dish.spice_level} />
          {dish.allergens && dish.allergens.length > 0 ? (
            <Badge tone="neutral" className="text-[10px]">
              <ShieldAlert className="h-2.5 w-2.5 text-[var(--accent-gold)]" />
              Contains: {dish.allergens.join(", ")}
            </Badge>
          ) : (
            <Badge tone="veg" className="text-[10px]">
              No top allergens
            </Badge>
          )}
        </div>

        <div className="mt-auto flex items-center justify-between gap-2 pt-3">
          <span className="font-mono-tabular text-base font-semibold text-[var(--text-primary)]">
            {formatInr(dish.price)}
          </span>
          <div className="flex items-center gap-1.5">
            {onViewDetails ? (
              <button
                type="button"
                onClick={() => onViewDetails(dish)}
                aria-label={`View details for ${dish.name}`}
                className="rounded-xl border border-white/[0.08] bg-[#16120F] p-1.5 text-[var(--text-secondary)] shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] transition-all hover:bg-white/[0.07] hover:text-[var(--text-primary)] active:scale-[0.96]"
              >
                <Info className="h-3.5 w-3.5" />
              </button>
            ) : null}
            <Button
              size="sm"
              variant={addedFeedback ? "secondary" : "primary"}
              disabled={mutating || dish.is_compatible_with_profile === false}
              onClick={() => void handleAdd()}
            >
              {addedFeedback ? (
                "Added"
              ) : (
                <>
                  <Plus className="h-3.5 w-3.5" />
                  Add
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </Card>
  );
}
