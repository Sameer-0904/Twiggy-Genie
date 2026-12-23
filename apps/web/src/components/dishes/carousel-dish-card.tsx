"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { Check, ChevronLeft, ChevronRight, Plus, Star } from "lucide-react";

import { DietMarker, cn } from "@/components/ui/primitives";
import { FALLBACK_PLATE_IMAGE, resolveFoodImage } from "@/lib/food-images";
import { formatInr } from "@/lib/formatters";
import { cartActions, useCartStore } from "@/stores/cart-store";
import type { DishItem } from "@/types/api";

interface CarouselDishCardProps {
  dish: DishItem;
  onViewDetails?: (dish: DishItem) => void;
}

export function CarouselDishCard({ dish, onViewDetails }: CarouselDishCardProps) {
  const { mutating } = useCartStore();
  const [imgSrc, setImgSrc] = useState(() => resolveFoodImage(dish.name, dish.cuisine));
  const [added, setAdded] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
    };
  }, []);

  async function handleQuickAdd(e: React.MouseEvent): Promise<void> {
    e.stopPropagation();
    const ok = await cartActions.addItem(dish.id, 1, { dishName: dish.name });
    if (ok) {
      setAdded(true);
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      timerRef.current = window.setTimeout(() => {
        setAdded(false);
        timerRef.current = null;
      }, 1200);
    }
  }

  return (
    <div
      onClick={() => onViewDetails?.(dish)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onViewDetails?.(dish);
        }
      }}
      className={cn(
        "group relative w-[184px] shrink-0 cursor-pointer overflow-hidden rounded-2xl border border-[var(--border-subtle)] bg-[#1B1612] transition-all hover:border-[var(--border-strong)] hover:bg-[#241D17] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]",
      )}
    >
      <div className="relative h-28 w-full overflow-hidden bg-[#13100D]">
        <Image
          src={imgSrc}
          alt={dish.name}
          fill
          sizes="200px"
          className="object-cover transition-transform duration-300 group-hover:scale-105"
          onError={() => {
            if (imgSrc !== FALLBACK_PLATE_IMAGE) {
              setImgSrc(FALLBACK_PLATE_IMAGE);
            }
          }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#1B1612] via-transparent to-black/25" />
        <div className="absolute left-2 top-2 rounded bg-[#0E0B09]/80 px-1 py-0.5 backdrop-blur-xs">
          <DietMarker vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
        </div>
      </div>

      <div className="p-2.5 pt-1.5">
        <p className="truncate text-[13px] font-medium text-[var(--text-primary)]">
          {dish.name}
        </p>

        <div className="mt-1.5 flex items-center justify-between gap-2">
          <div className="font-mono-tabular flex items-center gap-1 text-xs text-[var(--text-secondary)]">
            <span className="font-semibold text-[var(--text-primary)]">
              {formatInr(dish.price)}
            </span>
            <span>·</span>
            <span>{dish.rating.toFixed(1)}</span>
            <Star className="h-3 w-3 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
          </div>

          <button
            type="button"
            disabled={mutating || dish.is_compatible_with_profile === false}
            onClick={(e) => void handleQuickAdd(e)}
            aria-label={`Add ${dish.name} to cart`}
            className={cn(
              "flex h-7 w-7 shrink-0 items-center justify-center rounded-full transition-colors disabled:opacity-40",
              added
                ? "bg-[var(--diet-veg)] text-white"
                : "bg-[var(--accent-gold)] text-[#14100C] hover:bg-[var(--accent-gold-hover)]",
            )}
          >
            {added ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </div>
  );
}

export function DishCarousel({
  dishes,
  onViewDish,
}: {
  dishes: DishItem[];
  onViewDish?: (dish: DishItem) => void;
}) {
  const scrollRef = useRef<HTMLDivElement | null>(null);

  if (!dishes || dishes.length === 0) return null;

  function slide(direction: "left" | "right"): void {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollBy({ left: direction === "left" ? -240 : 240, behavior: "smooth" });
  }

  return (
    <div className="relative flex items-center">
      {dishes.length > 2 ? (
        <button
          type="button"
          onClick={() => slide("left")}
          aria-label="Scroll dishes left"
          className="absolute -left-2.5 z-10 flex h-7 w-7 items-center justify-center rounded-full border border-[var(--border-strong)] bg-[#14100D]/95 text-[var(--text-primary)] shadow-md hover:border-[var(--accent-gold)] hover:text-[var(--accent-gold)]"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
      ) : null}

      <div
        ref={scrollRef}
        className="flex gap-3 overflow-x-auto scroll-smooth px-1 py-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {dishes.map((dish) => (
          <CarouselDishCard
            key={dish.id}
            dish={dish}
            onViewDetails={onViewDish}
          />
        ))}
      </div>

      {dishes.length > 2 ? (
        <button
          type="button"
          onClick={() => slide("right")}
          aria-label="Scroll dishes right"
          className="absolute -right-2.5 z-10 flex h-7 w-7 items-center justify-center rounded-full border border-[var(--border-strong)] bg-[#14100D]/95 text-[var(--text-primary)] shadow-md hover:border-[var(--accent-gold)] hover:text-[var(--accent-gold)]"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      ) : null}
    </div>
  );
}
