"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Search, SlidersHorizontal } from "lucide-react";

import { RestaurantCard } from "@/components/restaurant/restaurant-card";
import { Badge, Button, Card, cn } from "@/components/ui/primitives";
import { CUISINES, SUPPORTED_CITIES } from "@/config/constants";
import { restaurantsApi } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import { genieActions } from "@/stores/genie-store";
import type { PaginationMeta, RestaurantSummary } from "@/types/api";

export default function RestaurantsPage() {
  const router = useRouter();
  const { profile } = useAuthStore();

  const [city, setCity] = useState<string>(profile?.city || "Bengaluru");
  const [cuisine, setCuisine] = useState<string>("");
  const [query, setQuery] = useState<string>("");
  const [openOnly, setOpenOnly] = useState<boolean>(true);
  const [vegOnly, setVegOnly] = useState<boolean>(
    profile?.diet === "veg" || profile?.diet === "jain",
  );
  const [jainOnly, setJainOnly] = useState<boolean>(profile?.diet === "jain");
  const [sortBy, setSortBy] = useState<"rating" | "eta" | "price_band">("rating");
  const [page, setPage] = useState<number>(1);

  const [items, setItems] = useState<RestaurantSummary[]>([]);
  const [pagination, setPagination] = useState<PaginationMeta | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load(): Promise<void> {
      setLoading(true);
      setError(null);
      try {
        const defaultAddr =
          profile?.addresses.find((a) => a.is_default) ?? profile?.addresses[0];
        const res = await restaurantsApi.list({
          city,
          cuisine: cuisine || undefined,
          query: query.trim() || undefined,
          open_only: openOnly,
          veg_only: vegOnly,
          jain_only: jainOnly,
          sort_by: sortBy,
          page,
          page_size: 12,
          lat: defaultAddr?.lat ?? undefined,
          lng: defaultAddr?.lng ?? undefined,
        });
        if (!cancelled) {
          setItems(res.items);
          setPagination(res.pagination);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load restaurants.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [city, cuisine, query, openOnly, vegOnly, jainOnly, sortBy, page, profile]);

  function handleAskGenieAboutRestaurant(rest: RestaurantSummary): void {
    genieActions.startNewConversation();
    router.push("/genie");
    void genieActions.sendMessage(
      `Recommend top safe dishes from ${rest.name} (${rest.id}) in ${rest.city}`,
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl text-[var(--text-primary)]">
            Explore Kitchens
          </h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Browse curated restaurants with real delivery ETA and dietary dish counts.
          </p>
        </div>
        {pagination ? (
          <Badge tone="gold">{pagination.total_items} matching restaurants</Badge>
        ) : null}
      </div>

      {/* Filters */}
      <Card className="space-y-4 bg-[var(--bg-surface)] p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search restaurant, cuisine, or dish..."
              aria-label="Search restaurants"
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] py-2 pl-9 pr-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-gold)] focus:outline-none"
            />
          </div>

          <div className="md:col-span-3">
            <select
              value={city}
              onChange={(e) => {
                setCity(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by city"
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent-gold)] focus:outline-none"
            >
              {SUPPORTED_CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-4 flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 shrink-0 text-[var(--text-secondary)]" />
            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value as "rating" | "eta" | "price_band");
                setPage(1);
              }}
              aria-label="Sort restaurants"
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent-gold)] focus:outline-none"
            >
              <option value="rating">Top Rated</option>
              <option value="eta">Fastest Delivery</option>
              <option value="price_band">Price: Low to High</option>
            </select>
          </div>
        </div>

        {/* Cuisine Pills */}
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => {
              setCuisine("");
              setPage(1);
            }}
            className={cn(
              "rounded-full border px-3 py-1 text-xs transition-colors",
              cuisine === ""
                ? "border-[var(--accent-gold)]/50 bg-[var(--accent-gold-soft)] text-[var(--accent-gold)]"
                : "border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
            )}
          >
            All Cuisines
          </button>
          {CUISINES.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => {
                setCuisine(c);
                setPage(1);
              }}
              className={cn(
                "rounded-full border px-3 py-1 text-xs transition-colors",
                cuisine === c
                  ? "border-[var(--accent-gold)]/50 bg-[var(--accent-gold-soft)] text-[var(--accent-gold)]"
                  : "border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
              )}
            >
              {c}
            </button>
          ))}
        </div>

        {/* Dietary & Open Filters */}
        <div className="flex flex-wrap items-center gap-4 border-t border-[var(--border-subtle)] pt-3 text-xs text-[var(--text-secondary)]">
          <label className="inline-flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => {
                setOpenOnly(e.target.checked);
                setPage(1);
              }}
              className="accent-[var(--accent-gold)]"
            />
            Open kitchens only
          </label>
          <label className="inline-flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={vegOnly}
              onChange={(e) => {
                setVegOnly(e.target.checked);
                setPage(1);
              }}
              className="accent-[var(--diet-veg)]"
            />
            Vegetarian dishes
          </label>
          <label className="inline-flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={jainOnly}
              onChange={(e) => {
                setJainOnly(e.target.checked);
                if (e.target.checked) setVegOnly(true);
                setPage(1);
              }}
              className="accent-[var(--diet-veg)]"
            />
            Jain-friendly dishes
          </label>
        </div>
      </Card>

      {error ? (
        <div className="rounded-xl border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-4 text-sm text-[#F2A6A6]">
          {error}
        </div>
      ) : loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((idx) => (
            <div
              key={idx}
              className="h-72 animate-pulse rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]"
            />
          ))}
        </div>
      ) : items.length === 0 ? (
        <Card className="p-10 text-center">
          <p className="font-display text-xl text-[var(--text-primary)]">
            No matching restaurants found
          </p>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Try clearing a cuisine or dietary filter, or switch cities above.
          </p>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((rest) => (
              <RestaurantCard
                key={rest.id}
                restaurant={rest}
                onAskGenie={handleAskGenieAboutRestaurant}
              />
            ))}
          </div>

          {pagination && pagination.total_pages > 1 ? (
            <div className="flex items-center justify-between pt-2 text-xs text-[var(--text-secondary)]">
              <span>
                Page {pagination.page} of {pagination.total_pages}
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!pagination.has_prev}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!pagination.has_next}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
