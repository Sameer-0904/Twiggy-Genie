"use client";

import Image from "next/image";
import Link from "next/link";
import { Clock, Plus, Sparkles, Star, X } from "lucide-react";

import { Badge, Button, Card, DietMarker, SpiceMeter } from "@/components/ui/primitives";
import { resolveFoodImage } from "@/lib/food-images";
import { formatInr, formatSpiceLabel } from "@/lib/formatters";
import { cartActions, useCartStore } from "@/stores/cart-store";
import type { DishItem } from "@/types/api";

interface DishDetailModalProps {
  dish: DishItem | null;
  onClose: () => void;
  onAskGenie?: (dish: DishItem) => void;
}

export function DishDetailModal({ dish, onClose, onAskGenie }: DishDetailModalProps) {
  const { mutating } = useCartStore();
  if (!dish) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="dish-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
    >
      <Card className="w-full max-w-lg overflow-hidden bg-[var(--bg-surface)] shadow-2xl">
        <div className="relative h-56 w-full bg-[#14100D]">
          <Image
            src={resolveFoodImage(dish.name, dish.cuisine)}
            alt={dish.name}
            fill
            sizes="512px"
            className="object-cover"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dish details"
            className="absolute right-3 top-3 rounded-full bg-black/70 p-2 text-white hover:bg-black"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <DietMarker vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                <span className="text-xs text-[var(--text-secondary)]">
                  {dish.cuisine || "Kitchen Special"}
                </span>
              </div>
              <h2
                id="dish-modal-title"
                className="mt-1.5 font-display text-2xl text-[var(--text-primary)]"
              >
                {dish.name}
              </h2>
              {dish.restaurant_name ? (
                <Link
                  href={`/restaurants/${dish.restaurant_id}`}
                  onClick={onClose}
                  className="mt-0.5 inline-block text-xs text-[var(--accent-gold)] hover:underline"
                >
                  {dish.restaurant_name} · View full menu
                </Link>
              ) : null}
            </div>
            <span className="font-mono-tabular text-xl font-semibold text-[var(--accent-gold)]">
              {formatInr(dish.price)}
            </span>
          </div>

          <div className="flex flex-wrap gap-2 text-xs">
            <Badge tone="neutral">
              <Star className="h-3 w-3 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
              {dish.rating.toFixed(1)} rating
            </Badge>
            <Badge tone="neutral">
              <Clock className="h-3 w-3" />
              {dish.prep_minutes}m prep
              {dish.estimated_eta_minutes ? ` (~${dish.estimated_eta_minutes}m ETA)` : ""}
            </Badge>
            <Badge tone="neutral">
              <SpiceMeter level={dish.spice_level} /> ({formatSpiceLabel(dish.spice_level)})
            </Badge>
          </div>

          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3.5 text-xs">
            <p className="font-medium text-[var(--text-primary)]">Dietary & Allergen Profile</p>
            <p className="mt-1 text-[var(--text-secondary)]">
              Allergens:{" "}
              {dish.allergens && dish.allergens.length > 0
                ? dish.allergens.join(", ")
                : "None listed for this dish"}
            </p>
            {dish.jain_friendly ? (
              <p className="mt-1 text-[#9CC99B]">Verified Jain-friendly preparation.</p>
            ) : null}
          </div>

          <div className="flex flex-wrap gap-2.5 pt-2">
            <Button
              size="lg"
              className="flex-1"
              loading={mutating}
              onClick={() => {
                void cartActions.addItem(dish.id, 1, { dishName: dish.name }).then((ok) => {
                  if (ok) onClose();
                });
              }}
            >
              <Plus className="h-4 w-4" />
              Add to Cart · {formatInr(dish.price)}
            </Button>
            {onAskGenie ? (
              <Button
                size="lg"
                variant="secondary"
                onClick={() => {
                  onAskGenie(dish);
                  onClose();
                }}
              >
                <Sparkles className="h-4 w-4 text-[var(--accent-gold)]" />
                Ask Genie
              </Button>
            ) : null}
          </div>
        </div>
      </Card>
    </div>
  );
}
