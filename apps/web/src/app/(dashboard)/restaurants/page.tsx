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

  const defaultCity = profile?.city || "Bengaluru";
  const defaultVeg = profile?.diet === "veg" || profile?.diet === "jain";
  const defaultJain = profile?.diet === "jain";

  const hasCustomFilters =
    Boolean(query.trim()) ||
    Boolean(cuisine) ||
    !openOnly ||
    city !== defaultCity ||
    sortBy !== "rating" ||
    vegOnly !== defaultVeg ||
    jainOnly !== defaultJain;

  function handleResetFilters(): void {
    setQuery("");
    setCuisine("");
    setCity(defaultCity);
    setOpenOnly(true);
    setVegOnly(defaultVeg);
    setJainOnly(defaultJain);
    setSortBy("rating");
    setPage(1);
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-4 py-5 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl text-[var(--text-primary)] sm:text-3xl">
            Explore Kitchens
          </h1>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)] sm:text-sm">
            Verified menus filtered by ETA, spice, diet, and allergens.
          </p>
        </div>
        {pagination ? (
          <Badge tone="gold" className="px-3 py-1">
            {pagination.total_items} kitchens
          </Badge>
        ) : null}
      </div>

      {/* Compact macOS Finder-Style Filter Bar */}
      <div className="space-y-2.5 rounded-[22px] border border-white/[0.08] bg-[#16120F]/95 p-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.05),0_10px_28px_rgba(0,0,0,0.3)] backdrop-blur-md">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[200px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search restaurant, dish, or flavour..."
              aria-label="Search restaurants"
              className="w-full rounded-xl border border-white/[0.07] bg-[#0F0C0A] py-1.5 pl-8.5 pr-3 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-gold)]/70 focus:outline-none sm:text-sm"
            />
          </div>

          <select
            value={city}
            onChange={(e) => {
              setCity(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by city"
            className="rounded-xl border border-white/[0.08] bg-[#1F1914] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] focus:border-[var(--accent-gold)]/70 focus:outline-none"
          >
            {SUPPORTED_CITIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <div className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-[#1F1914] px-2.5 py-1.5 shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]">
            <SlidersHorizontal className="h-3.5 w-3.5 shrink-0 text-[var(--accent-gold)]" />
            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value as "rating" | "eta" | "price_band");
                setPage(1);
              }}
              aria-label="Sort restaurants"
              className="bg-transparent text-xs font-medium text-[var(--text-primary)] focus:outline-none"
            >
              <option value="rating" className="bg-[#1F1914]">
                Top Rated
              </option>
              <option value="eta" className="bg-[#1F1914]">
                Fastest ETA
              </option>
              <option value="price_band" className="bg-[#1F1914]">
                Budget Friendly
              </option>
            </select>
          </div>

          {/* Tactile Pill Toggles */}
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              aria-pressed={openOnly}
              onClick={() => {
                setOpenOnly((v) => !v);
                setPage(1);
              }}
              className={cn(
                "rounded-full border px-3 py-1 text-xs font-medium transition-all active:scale-[0.97]",
                openOnly
                  ? "border-[var(--accent-gold)]/45 bg-[var(--accent-gold-soft)] text-[var(--accent-gold)] shadow-[inset_0_1px_0_rgba(255,255,255,0.12)]"
                  : "border-white/[0.08] bg-[#1B1612] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
              )}
            >
              Open now
            </button>
            <button
              type="button"
              aria-pressed={vegOnly}
              onClick={() => {
                setVegOnly((v) => {
                  const next = !v;
                  if (!next) setJainOnly(false);
                  return next;
                });
                setPage(1);
              }}
              className={cn(
                "rounded-full border px-3 py-1 text-xs font-medium transition-all active:scale-[0.97]",
                vegOnly
                  ? "border-[#5B8A5A]/50 bg-[#5B8A5A]/20 text-[#9CC99B] shadow-[inset_0_1px_0_rgba(255,255,255,0.1)]"
                  : "border-white/[0.08] bg-[#1B1612] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
              )}
            >
              Pure Veg
            </button>
            <button
              type="button"
              aria-pressed={jainOnly}
              onClick={() => {
                setJainOnly((v) => {
                  const next = !v;
                  if (next) setVegOnly(true);
                  return next;
                });
                setPage(1);
              }}
              className={cn(
                "rounded-full border px-3 py-1 text-xs font-medium transition-all active:scale-[0.97]",
                jainOnly
                  ? "border-[#5B8A5A]/50 bg-[#5B8A5A]/20 text-[#9CC99B] shadow-[inset_0_1px_0_rgba(255,255,255,0.1)]"
                  : "border-white/[0.08] bg-[#1B1612] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
              )}
            >
              Jain
            </button>
            {hasCustomFilters ? (
              <button
                type="button"
                onClick={handleResetFilters}
                className="rounded-full px-2.5 py-1 text-xs text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
              >
                Reset
              </button>
            ) : null}
          </div>
        </div>

        {/* Single-Line Scrollable Cuisine Capsule Rail */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5 pt-0.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          <button
            type="button"
            onClick={() => {
              setCuisine("");
              setPage(1);
            }}
            className={cn(
              "shrink-0 rounded-full border px-3 py-1 text-[11px] font-medium transition-all active:scale-[0.97]",
              cuisine === ""
                ? "border-[var(--accent-gold)]/55 bg-[var(--accent-gold)] text-[#14100C] font-semibold shadow-[inset_0_1px_0_rgba(255,255,255,0.3)]"
                : "border-white/[0.07] bg-[#1C1612] text-[var(--text-secondary)] hover:border-white/[0.15] hover:text-[var(--text-primary)]",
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
                "shrink-0 rounded-full border px-3 py-1 text-[11px] font-medium transition-all active:scale-[0.97]",
                cuisine === c
                  ? "border-[var(--accent-gold)]/55 bg-[var(--accent-gold)] text-[#14100C] font-semibold shadow-[inset_0_1px_0_rgba(255,255,255,0.3)]"
                  : "border-white/[0.07] bg-[#1C1612] text-[var(--text-secondary)] hover:border-white/[0.15] hover:text-[var(--text-primary)]",
              )}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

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
