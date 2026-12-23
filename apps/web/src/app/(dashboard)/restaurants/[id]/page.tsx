"use client";

import Image from "next/image";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, Clock, MapPin, Search, ShieldCheck, Sparkles, Star } from "lucide-react";

import { DishCard } from "@/components/dishes/dish-card";
import { DishDetailModal } from "@/components/dishes/dish-detail-modal";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { restaurantsApi } from "@/lib/api-client";
import { resolveFoodImage } from "@/lib/food-images";
import { useAuthStore } from "@/stores/auth-store";
import { genieActions } from "@/stores/genie-store";
import type { DishItem, RestaurantSummary } from "@/types/api";

export default function RestaurantDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { profile } = useAuthStore();
  const restaurantId = params?.id || "";

  const [restaurant, setRestaurant] = useState<RestaurantSummary | null>(null);
  const [dishes, setDishes] = useState<DishItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [applySafetyFilters, setApplySafetyFilters] = useState(true);
  const [maxPrice, setMaxPrice] = useState<string>("");
  const [selectedDish, setSelectedDish] = useState<DishItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!restaurantId) return;
    let cancelled = false;
    async function load(): Promise<void> {
      setLoading(true);
      setError(null);
      try {
        const defaultAddr =
          profile?.addresses.find((a) => a.is_default) ?? profile?.addresses[0];
        const parsedMaxPrice = maxPrice ? Number.parseInt(maxPrice, 10) : undefined;
        const diet = profile?.diet;
        const useVeg =
          applySafetyFilters && (diet === "veg" || diet === "jain") ? "veg" : undefined;
        const useJain = applySafetyFilters && diet === "jain";

        const res = await restaurantsApi.getMenu(restaurantId, {
          veg_type: useVeg,
          jain_only: useJain,
          exclude_allergens: applySafetyFilters ? profile?.allergens : undefined,
          max_price: parsedMaxPrice && parsedMaxPrice > 0 ? parsedMaxPrice : undefined,
          query: searchQuery.trim() || undefined,
          lat: defaultAddr?.lat ?? undefined,
          lng: defaultAddr?.lng ?? undefined,
        });

        if (!cancelled) {
          setRestaurant(res.restaurant);
          const filtered = applySafetyFilters && diet === "eggetarian"
            ? res.items.filter((d) => d.veg_type !== "nonveg")
            : res.items;
          setDishes(
            filtered.map((d) => ({
              ...d,
              restaurant_name: res.restaurant.name,
              cuisine: res.restaurant.cuisine,
            })),
          );
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load restaurant menu.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [restaurantId, profile, searchQuery, applySafetyFilters, maxPrice]);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <Link
        href="/restaurants"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Restaurants
      </Link>

      {error ? (
        <Card className="border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-6 text-sm text-[#F2A6A6]">
          {error}
        </Card>
      ) : loading && !restaurant ? (
        <div className="h-56 animate-pulse rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]" />
      ) : restaurant ? (
        <>
          {/* Restaurant Header Banner */}
          <Card className="overflow-hidden bg-[var(--bg-surface)]">
            <div className="grid grid-cols-1 md:grid-cols-12">
              <div className="relative h-52 md:col-span-4 md:h-auto">
                <Image
                  src={resolveFoodImage(null, restaurant.cuisine)}
                  alt={restaurant.name}
                  fill
                  sizes="400px"
                  className="object-cover"
                />
              </div>
              <div className="flex flex-col justify-between p-6 md:col-span-8">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={restaurant.is_open ? "veg" : "danger"}>
                      {restaurant.is_open ? "Open Now" : "Closed"}
                    </Badge>
                    <Badge tone="neutral">{restaurant.cuisine}</Badge>
                    <Badge tone="gold">
                      <Star className="h-3 w-3 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
                      {restaurant.rating.toFixed(1)}
                    </Badge>
                  </div>
                  <h1 className="mt-3 font-display text-3xl text-[var(--text-primary)]">
                    {restaurant.name}
                  </h1>
                  <p className="mt-1.5 text-sm text-[var(--text-secondary)]">
                    {restaurant.description}
                  </p>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-subtle)] pt-4 text-xs text-[var(--text-secondary)]">
                  <div className="flex flex-wrap items-center gap-4">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" />
                      {restaurant.city} · {restaurant.open_hours}
                    </span>
                    {restaurant.estimated_min_eta_minutes ? (
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
                        From {restaurant.estimated_min_eta_minutes} mins ETA
                      </span>
                    ) : null}
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      genieActions.startNewConversation();
                      router.push("/genie");
                      void genieActions.sendMessage(
                        `Help me pick the best safe meal from ${restaurant.name} (${restaurant.id})`,
                      );
                    }}
                  >
                    <Sparkles className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
                    Order with Genie
                  </Button>
                </div>
              </div>
            </div>
          </Card>

          {/* Menu Filter Bar */}
          <Card className="flex flex-wrap items-center justify-between gap-3 bg-[var(--bg-surface)] p-4">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search dishes on this menu..."
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] py-2 pl-9 pr-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-gold)] focus:outline-none"
              />
            </div>

            <input
              type="number"
              min={50}
              step={50}
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="Max price ₹"
              aria-label="Maximum dish price"
              className="w-32 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-gold)] focus:outline-none"
            />

            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[var(--text-secondary)]">
              <input
                type="checkbox"
                checked={applySafetyFilters}
                onChange={(e) => setApplySafetyFilters(e.target.checked)}
                className="accent-[var(--diet-veg)]"
              />
              <ShieldCheck className="h-3.5 w-3.5 text-[var(--diet-veg)]" />
              Match my diet & allergen guardrails
            </label>
          </Card>

          {/* Menu Grid */}
          {dishes.length === 0 ? (
            <Card className="p-8 text-center">
              <p className="text-sm font-medium text-[var(--text-primary)]">
                No dishes match these filters
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Adjust max price or search terms to see more menu items.
              </p>
            </Card>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {dishes.map((dish) => (
                <DishCard
                  key={dish.id}
                  dish={dish}
                  onViewDetails={(item) => setSelectedDish(item)}
                />
              ))}
            </div>
          )}
        </>
      ) : null}

      <DishDetailModal
        dish={selectedDish}
        onClose={() => setSelectedDish(null)}
        onAskGenie={(dish) => {
          genieActions.startNewConversation();
          router.push("/genie");
          void genieActions.sendMessage(
            `Is ${dish.name} from ${restaurant?.name || dish.restaurant_id} good for my profile and can you add it to my cart?`,
          );
        }}
      />
    </div>
  );
}
