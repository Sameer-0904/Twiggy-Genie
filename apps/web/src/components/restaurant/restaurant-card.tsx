"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { Clock, MapPin, Sparkles, Star } from "lucide-react";

import { Badge, Button, Card } from "@/components/ui/primitives";
import { FALLBACK_PLATE_IMAGE, resolveFoodImage } from "@/lib/food-images";
import type { RestaurantSummary } from "@/types/api";

interface RestaurantCardProps {
  restaurant: RestaurantSummary;
  onAskGenie?: (restaurant: RestaurantSummary) => void;
}

export function RestaurantCard({ restaurant, onAskGenie }: RestaurantCardProps) {
  const priceBandSymbols = "₹".repeat(Math.max(1, Math.min(4, restaurant.price_band)));
  const [imgSrc, setImgSrc] = useState(() => resolveFoodImage(null, restaurant.cuisine));

  return (
    <Card className="group flex flex-col overflow-hidden transition-colors duration-150 hover:border-[var(--border-strong)] hover:bg-[var(--bg-card-hover)]">
      <div className="relative h-36 w-full overflow-hidden bg-[#14100D]">
        <Image
          src={imgSrc}
          alt={`${restaurant.name} — ${restaurant.cuisine}`}
          fill
          sizes="(max-width: 768px) 100vw, 340px"
          className="object-cover transition-transform duration-300 group-hover:scale-[1.03]"
          onError={() => {
            if (imgSrc !== FALLBACK_PLATE_IMAGE) {
              setImgSrc(FALLBACK_PLATE_IMAGE);
            }
          }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#0F0D0B]/90 via-transparent to-transparent" />

        <div className="absolute left-3 top-3 flex gap-1.5">
          <Badge tone={restaurant.is_open ? "veg" : "danger"}>
            {restaurant.is_open ? "Open" : "Closed"}
          </Badge>
          <Badge tone="neutral">{restaurant.cuisine}</Badge>
        </div>

        <div className="absolute bottom-2.5 left-3 right-3 flex items-center justify-between text-xs text-white">
          <span className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-[#0E0B09]/75 px-2.5 py-0.5 font-medium backdrop-blur-md">
            <Star className="h-3 w-3 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
            {restaurant.rating.toFixed(1)}
          </span>
          {restaurant.estimated_min_eta_minutes ? (
            <span className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-[#0E0B09]/75 px-2.5 py-0.5 backdrop-blur-md">
              <Clock className="h-3 w-3 text-[var(--accent-gold)]" />
              {restaurant.estimated_min_eta_minutes} mins
            </span>
          ) : null}
        </div>
      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-start justify-between gap-2">
          <h3 className="line-clamp-1 font-display text-lg text-[var(--text-primary)]">
            {restaurant.name}
          </h3>
          <span className="font-mono-tabular text-xs font-medium text-[var(--accent-gold)]">
            {priceBandSymbols}
          </span>
        </div>

        <p className="mt-1 inline-flex items-center gap-1 text-xs text-[var(--text-secondary)]">
          <MapPin className="h-3 w-3" />
          {restaurant.city} · {restaurant.open_hours}
        </p>

        <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-[var(--text-secondary)]">
          {restaurant.description}
        </p>

        <div className="mt-3 flex flex-wrap gap-1.5">
          <Badge tone="neutral">{restaurant.veg_dish_count} Veg</Badge>
          {restaurant.jain_dish_count > 0 ? (
            <Badge tone="veg">{restaurant.jain_dish_count} Jain</Badge>
          ) : null}
          {restaurant.min_dish_price ? (
            <Badge tone="neutral">From ₹{restaurant.min_dish_price}</Badge>
          ) : null}
        </div>

        <div className="mt-auto flex items-center gap-2 pt-4">
          <Link
            href={`/restaurants/${restaurant.id}`}
            className="flex-1 rounded-xl border border-white/[0.09] bg-[#16120F] px-3 py-1.5 text-center text-xs font-medium text-[var(--text-primary)] shadow-[inset_0_1px_0_rgba(255,255,255,0.05)] transition-all hover:border-white/[0.18] hover:bg-[var(--bg-card-hover)] active:scale-[0.98]"
          >
            Browse Menu
          </Link>
          {onAskGenie ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => onAskGenie(restaurant)}
            >
              <Sparkles className="h-3 w-3 text-[var(--accent-gold)]" />
              Ask Genie
            </Button>
          ) : null}
        </div>
      </div>
    </Card>
  );
}
