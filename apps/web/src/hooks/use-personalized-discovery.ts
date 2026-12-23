import { useCallback, useEffect, useState } from "react";

import { restaurantsApi } from "@/lib/api-client";
import type { DishItem, RestaurantSummary, UserProfileResponse } from "@/types/api";

export interface DiscoveryShelves {
  loading: boolean;
  error: string | null;
  pickedForYou: DishItem[];
  underBudget: DishItem[];
  dietarySafe: DishItem[];
  popularRestaurants: RestaurantSummary[];
  reload: () => void;
}

export function usePersonalizedDiscovery(
  profile: UserProfileResponse | null,
): DiscoveryShelves {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pickedForYou, setPickedForYou] = useState<DishItem[]>([]);
  const [underBudget, setUnderBudget] = useState<DishItem[]>([]);
  const [dietarySafe, setDietarySafe] = useState<DishItem[]>([]);
  const [popularRestaurants, setPopularRestaurants] = useState<RestaurantSummary[]>([]);
  const [nonce, setNonce] = useState(0);

  const reload = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  const city = profile?.city ?? "";
  const diet = profile?.diet ?? "veg";
  const budget = profile?.default_budget ?? 350;
  const allergensKey = (profile?.allergens ?? []).join(",");

  useEffect(() => {
    if (!profile) return;
    let cancelled = false;

    async function load(): Promise<void> {
      setLoading(true);
      setError(null);
      try {
        const isVegOnly = diet === "veg" || diet === "jain";
        const isJainOnly = diet === "jain";
        const allergensList = allergensKey ? allergensKey.split(",") : [];

        const defaultAddr =
          profile?.addresses.find((a) => a.is_default) ?? profile?.addresses[0];

        const restList = await restaurantsApi.list({
          city,
          open_only: true,
          veg_only: isVegOnly,
          jain_only: isJainOnly,
          sort_by: "rating",
          page_size: 6,
          lat: defaultAddr?.lat ?? undefined,
          lng: defaultAddr?.lng ?? undefined,
        });

        if (cancelled) return;
        setPopularRestaurants(restList.items);

        const topSpots = restList.items.slice(0, 4);
        const menuResponses = await Promise.all(
          topSpots.map((r) =>
            restaurantsApi.getMenu(r.id, {
              veg_type: diet === "veg" || diet === "jain" ? "veg" : undefined,
              jain_only: isJainOnly,
              exclude_allergens: allergensList,
              lat: defaultAddr?.lat ?? undefined,
              lng: defaultAddr?.lng ?? undefined,
            }),
          ),
        );

        if (cancelled) return;

        const allSafeDishes: DishItem[] = [];
        for (const menu of menuResponses) {
          for (const dish of menu.items) {
            if (diet === "eggetarian" && dish.veg_type === "nonveg") continue;
            if ((diet === "veg" || diet === "jain") && dish.veg_type !== "veg") continue;
            if (diet === "jain" && !dish.jain_friendly) continue;
            allSafeDishes.push({
              ...dish,
              restaurant_name: menu.restaurant.name,
              cuisine: menu.restaurant.cuisine,
            });
          }
        }

        const sortedByRating = [...allSafeDishes].sort((a, b) => b.rating - a.rating);
        const budgetCeiling = budget > 0 ? budget : 350;
        const underBudgetItems = sortedByRating.filter((d) => d.price <= budgetCeiling);
        const dietaryItems =
          diet === "jain"
            ? sortedByRating.filter((d) => d.jain_friendly)
            : sortedByRating.filter((d) => d.veg_type === "veg");

        setPickedForYou(sortedByRating.slice(0, 6));
        setUnderBudget(underBudgetItems.slice(0, 6));
        setDietarySafe(dietaryItems.slice(0, 6));
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Could not load personalized picks.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [profile, city, diet, budget, allergensKey, nonce]);

  return {
    loading,
    error,
    pickedForYou,
    underBudget,
    dietarySafe,
    popularRestaurants,
    reload,
  };
}
