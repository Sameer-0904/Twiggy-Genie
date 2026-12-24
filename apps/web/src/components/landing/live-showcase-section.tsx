"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Clock, Star, Store } from "lucide-react";

import { DietMarker } from "@/components/ui/primitives";
import { SUPPORTED_CITIES } from "@/config/constants";
import { restaurantsApi } from "@/lib/api-client";
import { resolveFoodImage } from "@/lib/food-images";
import { formatInr } from "@/lib/formatters";
import type { DishItem, RestaurantSummary } from "@/types/api";

interface ShowcaseDishEntry {
  dish: DishItem;
  restaurant: RestaurantSummary;
}

export function LiveShowcaseSection() {
  const [city, setCity] = useState<string>("Bengaluru");
  const [dietTab, setDietTab] = useState<"all" | "veg" | "jain">("all");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [entries, setEntries] = useState<ShowcaseDishEntry[]>([]);

  useEffect(() => {
    let active = true;

    async function loadPublicShowcase() {
      setLoading(true);
      setError(null);
      try {
        const list = await restaurantsApi.list({
          city,
          open_only: true,
          veg_only: dietTab === "veg",
          jain_only: dietTab === "jain",
          sort_by: "rating",
          page: 1,
          page_size: 4,
        });

        const topRestaurants = list.items.slice(0, 3);
        const menus = await Promise.all(
          topRestaurants.map(async (rest) => {
            const menu = await restaurantsApi.getMenu(rest.id, {
              veg_type: dietTab === "veg" ? "veg" : undefined,
              jain_only: dietTab === "jain",
            });
            return { rest, items: menu.items.slice(0, 2) };
          }),
        );

        if (!active) return;
        const flattened: ShowcaseDishEntry[] = [];
        for (const group of menus) {
          for (const dish of group.items) {
            flattened.push({ dish, restaurant: group.rest });
          }
        }
        setEntries(flattened.slice(0, 6));
      } catch (err) {
        if (!active) return;
        setEntries([]);
        setError(
          err instanceof Error
            ? err.message
            : "Live partner catalog could not be loaded right now.",
        );
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadPublicShowcase();
    return () => {
      active = false;
    };
  }, [city, dietTab]);

  return (
    <section
      id="partner-kitchens"
      aria-label="Live partner restaurant and dish gallery"
      className="border-t border-[var(--border-subtle)] bg-[#0E0B09] py-24 sm:py-32"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent-gold)]">
              Live Commerce Catalog
            </p>
            <h2 className="mt-3 font-display text-4xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-5xl">
              From verified{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">
                partner kitchens.
              </span>
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-[var(--text-secondary)] sm:text-base">
              Pulled live from Twiggy’s Commerce API — inspect real dishes, verified prices, and
              ratings across six Indian cities.
            </p>
          </div>

          <Link
            href="/restaurants"
            className="inline-flex items-center gap-2 self-start rounded-full border border-[var(--border-strong)] bg-[#16120F] px-5 py-2.5 text-xs font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent-gold)]/60 hover:text-[var(--accent-gold)] lg:self-auto"
          >
            <span>Explore Full Catalog</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {/* City + Dietary Filter Bar */}
        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-y border-[var(--border-subtle)] py-4">
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter showcase by city">
            {SUPPORTED_CITIES.map((c) => {
              const active = c === city;
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() => setCity(c)}
                  className={`rounded-full px-3.5 py-1.5 text-xs transition-colors ${
                    active
                      ? "bg-[var(--accent-gold)] font-semibold text-[#14100C]"
                      : "border border-[var(--border-subtle)] bg-[#16120F] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {c}
                </button>
              );
            })}
          </div>

          <div className="flex gap-2" role="group" aria-label="Filter showcase by diet">
            {(
              [
                { id: "all", label: "All Menus" },
                { id: "veg", label: "Pure Veg" },
                { id: "jain", label: "Jain-Friendly" },
              ] as const
            ).map((opt) => {
              const active = opt.id === dietTab;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setDietTab(opt.id)}
                  className={`rounded-full border px-3.5 py-1.5 text-xs transition-colors ${
                    active
                      ? "border-[var(--accent-gold)]/70 bg-[var(--accent-gold-soft)] font-medium text-[var(--accent-gold)]"
                      : "border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Gallery States */}
        {loading ? (
          <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, idx) => (
              <div
                key={idx}
                className="h-72 animate-pulse rounded-3xl border border-[var(--border-subtle)] bg-[#16120F]"
              />
            ))}
          </div>
        ) : error || entries.length === 0 ? (
          <div className="mt-8 rounded-3xl border border-[var(--border-subtle)] bg-[#15110E] p-10 text-center">
            <Store className="mx-auto h-7 w-7 text-[var(--accent-gold)]" />
            <h3 className="mt-3 font-display text-xl text-[var(--text-primary)]">
              {error ? "Live catalog temporarily offline" : `No matching dishes found in ${city}`}
            </h3>
            <p className="mx-auto mt-2 max-w-md text-xs leading-relaxed text-[var(--text-secondary)]">
              {error
                ? "Connect the Twiggy Commerce API server to browse real partner restaurant ratings, menus, and prices."
                : "Try switching city or selecting All Menus to browse verified open kitchens."}
            </p>
            <div className="mt-5">
              <Link
                href="/genie"
                className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-gold)] px-5 py-2.5 text-xs font-semibold text-[#14100C]"
              >
                <span>Open Genie Concierge</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        ) : (
          <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {entries.map(({ dish, restaurant }) => {
              const photo = resolveFoodImage(dish.name, restaurant.cuisine);
              return (
                <article
                  key={dish.id}
                  className="group overflow-hidden rounded-3xl border border-[var(--border-subtle)] bg-[#17130F] transition-colors hover:border-[var(--border-strong)]"
                >
                  <div className="relative aspect-[16/10] w-full overflow-hidden">
                    <Image
                      src={photo}
                      alt={`${dish.name} from ${restaurant.name}`}
                      fill
                      sizes="(max-width: 768px) 100vw, 33vw"
                      className="object-cover transition-transform duration-500 group-hover:scale-105"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-[#17130F] via-transparent to-black/25" />

                    <div className="absolute left-3.5 top-3.5 flex items-center gap-2">
                      <DietMarker vegType={dish.veg_type} />
                      {dish.jain_friendly ? (
                        <span className="rounded-full bg-[#1C301E]/90 px-2.5 py-0.5 text-[10px] font-medium text-[#A9D6A8]">
                          Jain
                        </span>
                      ) : null}
                    </div>

                    <div className="absolute right-3.5 top-3.5 rounded-full bg-[#120E0B]/85 px-2.5 py-1 text-[11px] font-medium text-[var(--text-primary)] backdrop-blur-xs">
                      {restaurant.cuisine}
                    </div>
                  </div>

                  <div className="p-5">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h3 className="truncate font-display text-xl font-medium text-[var(--text-primary)]">
                          {dish.name}
                        </h3>
                        <p className="mt-0.5 truncate text-xs text-[var(--text-secondary)]">
                          {restaurant.name} · {restaurant.city}
                        </p>
                      </div>
                      <span className="font-mono-tabular shrink-0 text-base font-semibold text-[var(--accent-gold)]">
                        {formatInr(dish.price)}
                      </span>
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-[var(--border-subtle)] pt-3.5 text-xs text-[var(--text-secondary)]">
                      <span className="font-mono-tabular inline-flex items-center gap-1.5">
                        <Star className="h-3.5 w-3.5 fill-[var(--accent-gold)] text-[var(--accent-gold)]" />
                        {dish.rating.toFixed(1)}
                        <span className="text-[var(--text-muted)]">·</span>
                        <Clock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                        {dish.prep_minutes}m prep
                      </span>

                      <Link
                        href={`/restaurants/${encodeURIComponent(restaurant.id)}`}
                        className="inline-flex items-center gap-1 font-medium text-[var(--accent-gold)] hover:underline"
                      >
                        <span>View Kitchen</span>
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
