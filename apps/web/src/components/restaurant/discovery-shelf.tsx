"use client";

import { useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";

import { DishCarousel } from "@/components/dishes/carousel-dish-card";
import { RestaurantCard } from "@/components/restaurant/restaurant-card";
import { Badge, Button, cn } from "@/components/ui/primitives";
import type { DiscoveryShelves } from "@/hooks/use-personalized-discovery";
import { formatInr } from "@/lib/formatters";
import type { DishItem, RestaurantSummary, UserProfileResponse } from "@/types/api";

interface DiscoveryShelfProps {
  profile: UserProfileResponse;
  shelves: DiscoveryShelves;
  onViewDish: (dish: DishItem) => void;
  onAskRestaurant: (restaurant: RestaurantSummary) => void;
}

type ShelfTab = "picked" | "budget" | "dietary" | "restaurants";

export function DiscoveryShelf({
  profile,
  shelves,
  onViewDish,
  onAskRestaurant,
}: DiscoveryShelfProps) {
  const [tab, setTab] = useState<ShelfTab>("picked");
  const budgetCap = profile.default_budget || 350;

  const tabs: Array<{ id: ShelfTab; label: string }> = [
    { id: "picked", label: "Picked for You" },
    { id: "budget", label: `Under ${formatInr(budgetCap)}` },
    {
      id: "dietary",
      label: profile.diet === "jain" ? "Jain-Friendly Picks" : "Vegetarian Favorites",
    },
    { id: "restaurants", label: `Popular in ${profile.city}` },
  ];

  const visibleDishes =
    tab === "picked"
      ? shelves.pickedForYou
      : tab === "budget"
        ? shelves.underBudget
        : shelves.dietarySafe;

  return (
    <section
      aria-label="Personalized culinary discovery"
      className="rounded-2xl border border-[var(--border-subtle)] bg-[#1B1612]/90 p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[var(--accent-gold)]" />
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            Safe Picks in {profile.city}
          </h2>
          <Badge tone="veg">Verified for your profile</Badge>
        </div>
        <button
          type="button"
          onClick={shelves.reload}
          disabled={shelves.loading}
          className="inline-flex items-center gap-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
        >
          <RefreshCw className={cn("h-3 w-3", shelves.loading && "animate-spin")} />
          Refresh
        </button>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={cn(
              "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
              tab === item.id
                ? "border-[var(--accent-gold)]/55 bg-[var(--accent-gold-soft)] text-[var(--accent-gold)]"
                : "border-[var(--border-subtle)] bg-[#14100D] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      {shelves.error ? (
        <div className="mt-3 flex items-center justify-between rounded-lg border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] px-4 py-2.5 text-xs text-[#F2A6A6]">
          <span>{shelves.error}</span>
          <Button size="sm" variant="secondary" onClick={shelves.reload}>
            Retry
          </Button>
        </div>
      ) : shelves.loading ? (
        <div className="mt-3 flex gap-3 overflow-hidden">
          {[1, 2, 3, 4].map((idx) => (
            <div
              key={idx}
              className="h-44 w-[184px] shrink-0 animate-pulse rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)]"
            />
          ))}
        </div>
      ) : tab === "restaurants" ? (
        shelves.popularRestaurants.length === 0 ? (
          <p className="mt-3 text-xs text-[var(--text-secondary)]">
            No open matching kitchens found right now in {profile.city}.
          </p>
        ) : (
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {shelves.popularRestaurants.slice(0, 4).map((rest) => (
              <RestaurantCard
                key={rest.id}
                restaurant={rest}
                onAskGenie={onAskRestaurant}
              />
            ))}
          </div>
        )
      ) : visibleDishes.length === 0 ? (
        <p className="mt-3 text-xs text-[var(--text-secondary)]">
          No dishes match this filter under your active allergen &amp; diet rules.
        </p>
      ) : (
        <div className="mt-3">
          <DishCarousel dishes={visibleDishes} onViewDish={onViewDish} />
        </div>
      )}
    </section>
  );
}
