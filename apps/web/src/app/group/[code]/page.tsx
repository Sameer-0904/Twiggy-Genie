"use client";

import Image from "next/image";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Check,
  Copy,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";

import { Badge, Button, Card, DietMarker, SpiceMeter } from "@/components/ui/primitives";
import { groupCartsApi, restaurantsApi } from "@/lib/api-client";
import { resolveFoodImage } from "@/lib/food-images";
import { formatDietLabel, formatInr } from "@/lib/formatters";
import { cartActions } from "@/stores/cart-store";
import type { DishItem, GroupCartResponse, RestaurantSummary } from "@/types/api";

export default function GroupCartPage() {
  const params = useParams<{ code: string }>();
  const router = useRouter();
  const shareCode = (params?.code || "").toUpperCase();

  const [group, setGroup] = useState<GroupCartResponse | null>(null);
  const [participantName, setParticipantName] = useState("Friend");
  const [restaurants, setRestaurants] = useState<RestaurantSummary[]>([]);
  const [selectedRestId, setSelectedRestId] = useState<string>("");
  const [menuDishes, setMenuDishes] = useState<DishItem[]>([]);
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(true);
  const [mutating, setMutating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mutatingRef = useRef(false);
  const syncEpochRef = useRef(0);

  useEffect(() => {
    if (!shareCode) return;
    let cancelled = false;
    async function init(): Promise<void> {
      try {
        const g = await groupCartsApi.getByCode(shareCode);
        if (cancelled) return;
        setGroup(g);
        const restId = g.restaurant?.id || "";
        if (restId) {
          setSelectedRestId(restId);
        } else {
          const listRes = await restaurantsApi.list({
            city: g.host_city,
            open_only: true,
            veg_only: g.host_diet === "veg" || g.host_diet === "jain",
            jain_only: g.host_diet === "jain",
            page: 1,
            page_size: 12,
          });
          if (!cancelled) {
            setRestaurants(listRes.items);
            if (listRes.items.length > 0) {
              setSelectedRestId((prev) => prev || listRes.items[0].id);
            }
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Group order link not found.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [shareCode]);

  useEffect(() => {
    if (!group || !selectedRestId) return;
    const hostDiet = group.host_diet;
    const hostAllergens = group.host_allergens;
    let cancelled = false;
    async function loadMenu(): Promise<void> {
      try {
        const menuRes = await restaurantsApi.getMenu(selectedRestId, {
          veg_type: hostDiet === "veg" || hostDiet === "jain" ? "veg" : undefined,
          jain_only: hostDiet === "jain",
          exclude_allergens: hostAllergens,
        });
        if (cancelled) return;
        const safe =
          hostDiet === "eggetarian"
            ? menuRes.items.filter((d) => d.veg_type !== "nonveg")
            : menuRes.items;
        setMenuDishes(
          safe.map((d) => ({
            ...d,
            restaurant_name: menuRes.restaurant.name,
            cuisine: menuRes.restaurant.cuisine,
          })),
        );
      } catch {
        if (!cancelled) setMenuDishes([]);
      }
    }
    void loadMenu();
    return () => {
      cancelled = true;
    };
  }, [group, selectedRestId]);

  const groupStatus = group?.status;

  useEffect(() => {
    if (!shareCode || groupStatus !== "OPEN") return;

    let cancelled = false;

    async function refreshGroup(): Promise<void> {
      if (mutatingRef.current) return;
      if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
      const startEpoch = syncEpochRef.current;
      try {
        const latest = await groupCartsApi.getByCode(shareCode);
        if (cancelled || mutatingRef.current || startEpoch !== syncEpochRef.current) return;
        setGroup(latest);
        if (latest.restaurant?.id) {
          setSelectedRestId((prev) => prev || latest.restaurant!.id);
        }
      } catch {
        // Silent background refresh
      }
    }

    const intervalId = window.setInterval(() => {
      void refreshGroup();
    }, 4000);
    const onFocusOrVisible = () => {
      if (typeof document === "undefined" || document.visibilityState === "visible") {
        void refreshGroup();
      }
    };
    window.addEventListener("focus", onFocusOrVisible);
    document.addEventListener("visibilitychange", onFocusOrVisible);

    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
      window.removeEventListener("focus", onFocusOrVisible);
      document.removeEventListener("visibilitychange", onFocusOrVisible);
    };
  }, [shareCode, groupStatus]);

  async function handleCopyLink(): Promise<void> {
    if (typeof window === "undefined") return;
    await navigator.clipboard.writeText(window.location.href);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  }

  async function handleAddDish(dishId: string): Promise<void> {
    if (!group || !participantName.trim()) {
      setError("Enter your name before adding dishes.");
      return;
    }
    syncEpochRef.current += 1;
    mutatingRef.current = true;
    setMutating(true);
    setError(null);
    try {
      const updated = await groupCartsApi.addItem(group.share_code, {
        dish_id: dishId,
        participant_name: participantName.trim(),
        quantity: 1,
      });
      setGroup(updated);
      if (updated.restaurant?.id) {
        setSelectedRestId(updated.restaurant.id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add dish to group cart.");
    } finally {
      mutatingRef.current = false;
      setMutating(false);
    }
  }

  async function handleRemoveItem(itemId: string): Promise<void> {
    if (!group) return;
    syncEpochRef.current += 1;
    mutatingRef.current = true;
    setMutating(true);
    setError(null);
    try {
      const updated = await groupCartsApi.removeItem(
        group.share_code,
        itemId,
        participantName.trim(),
      );
      setGroup(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove item.");
    } finally {
      mutatingRef.current = false;
      setMutating(false);
    }
  }

  async function handleOwnerCheckout(): Promise<void> {
    if (!group) return;
    syncEpochRef.current += 1;
    mutatingRef.current = true;
    setMutating(true);
    setError(null);
    try {
      const syncedCart = await groupCartsApi.syncToCart(group.share_code);
      cartActions.applyStreamCart(syncedCart);
      router.push("/genie");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Only the host can check out this order.");
    } finally {
      mutatingRef.current = false;
      setMutating(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#080605] px-4 py-6 text-[var(--text-primary)] sm:px-6">
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/genie"
            className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#16120F] px-3.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Twiggy Genie Workspace
          </Link>

          <Button size="sm" variant="secondary" pill onClick={() => void handleCopyLink()}>
            {copied ? <Check className="h-3.5 w-3.5 text-[#9CC99B]" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "Share Link Copied" : `Copy Link (${shareCode})`}
          </Button>
        </div>

        {loading && !group ? (
          <div className="h-64 animate-pulse rounded-3xl border border-white/[0.08] bg-[#16120F]" />
        ) : !group ? (
          <Card className="p-8 text-center">
            <p className="font-display text-xl">{error || "Group order link not found"}</p>
          </Card>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left: Menu Browser */}
            <div className="space-y-4 lg:col-span-7">
              <Card className="space-y-3 bg-[#16120F] p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <Badge tone="gold" className="mb-2">
                      <Users className="h-3 w-3" />
                      Hosted by {group.host_label} · {group.status}
                    </Badge>
                    <h1 className="font-display text-2xl sm:text-3xl">{group.title}</h1>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-secondary)]">
                  <Badge tone="veg">
                    <ShieldCheck className="h-3 w-3" />
                    Host Safe: {formatDietLabel(group.host_diet)}
                    {group.host_allergens.length > 0
                      ? ` · No ${group.host_allergens.join(", ")}`
                      : ""}
                  </Badge>
                  {group.restaurant ? (
                    <Badge tone="neutral">Kitchen locked: {group.restaurant.name}</Badge>
                  ) : null}
                </div>

                <div className="grid grid-cols-1 gap-2.5 pt-2 sm:grid-cols-2">
                  <div>
                    <label className="text-[11px] font-medium text-[var(--text-secondary)]">
                      Your Name on This Order
                    </label>
                    <input
                      type="text"
                      value={participantName}
                      onChange={(e) => setParticipantName(e.target.value)}
                      maxLength={60}
                      placeholder="e.g. Aarav"
                      className="mt-1 w-full rounded-xl border border-white/[0.08] bg-[#0E0B09] px-3 py-2 text-sm focus:border-[var(--accent-gold)] focus:outline-none"
                    />
                  </div>
                  {!group.restaurant && restaurants.length > 0 ? (
                    <div>
                      <label className="text-[11px] font-medium text-[var(--text-secondary)]">
                        Choose Kitchen in {group.host_city}
                      </label>
                      <select
                        value={selectedRestId}
                        onChange={(e) => setSelectedRestId(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-white/[0.08] bg-[#0E0B09] px-3 py-2 text-sm focus:border-[var(--accent-gold)] focus:outline-none"
                      >
                        {restaurants.map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.name} ({r.cuisine})
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                </div>
              </Card>

              {error ? (
                <div className="rounded-2xl border border-[#C94A4A]/45 bg-[var(--status-danger-soft)] p-3 text-xs text-[#F2A6A6]">
                  {error}
                </div>
              ) : null}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {menuDishes.slice(0, 10).map((dish) => (
                  <Card key={dish.id} className="flex items-center gap-3 bg-[#191410] p-3">
                    <div className="relative h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-[#120E0B]">
                      <Image
                        src={resolveFoodImage(dish.name, dish.cuisine)}
                        alt={dish.name}
                        fill
                        sizes="64px"
                        className="object-cover"
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <DietMarker vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
                        <p className="truncate text-sm font-medium">{dish.name}</p>
                      </div>
                      <div className="mt-1 flex items-center gap-2 text-xs text-[var(--text-secondary)]">
                        <span className="font-mono-tabular font-semibold text-[var(--text-primary)]">
                          {formatInr(dish.price)}
                        </span>
                        <SpiceMeter level={dish.spice_level} />
                      </div>
                    </div>
                    <Button
                      size="sm"
                      disabled={mutating || group.status !== "OPEN"}
                      onClick={() => void handleAddDish(dish.id)}
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Add
                    </Button>
                  </Card>
                ))}
              </div>
            </div>

            {/* Right: Shared Basket Summary */}
            <div className="lg:col-span-5">
              <Card className="sticky top-6 space-y-4 bg-[#16120F] p-5">
                <div className="flex items-center justify-between border-b border-white/[0.07] pb-3">
                  <div className="flex items-center gap-2">
                    <ShoppingBag className="h-4 w-4 text-[var(--accent-gold)]" />
                    <h2 className="font-semibold">
                      Shared Basket ({group.item_count} items)
                    </h2>
                  </div>
                  <Badge tone="neutral">{group.participant_count} joined</Badge>
                </div>

                {group.items.length === 0 ? (
                  <p className="py-8 text-center text-xs text-[var(--text-secondary)]">
                    No dishes added yet. Share this link with friends to build your feast together.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {group.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between gap-2 rounded-xl border border-white/[0.07] bg-[#110D0A] px-3 py-2.5"
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <Badge tone="gold" className="text-[10px]">
                              {item.participant_name}
                            </Badge>
                            <span className="truncate text-xs font-medium">{item.dish_name}</span>
                          </div>
                          <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
                            {item.quantity} × {formatInr(item.unit_price)}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono-tabular text-xs font-semibold">
                            {formatInr(item.line_total)}
                          </span>
                          {group.status === "OPEN" ? (
                            <button
                              type="button"
                              onClick={() => void handleRemoveItem(item.id)}
                              aria-label={`Remove ${item.dish_name}`}
                              className="rounded-lg p-1 text-[var(--text-muted)] hover:text-[#F2A6A6]"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          ) : null}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex items-center justify-between border-t border-white/[0.07] pt-3 text-sm font-semibold">
                  <span>Group Subtotal</span>
                  <span className="font-mono-tabular text-[var(--accent-gold)]">
                    {formatInr(group.subtotal)}
                  </span>
                </div>

                {group.is_owner ? (
                  <Button
                    size="lg"
                    pill
                    className="w-full"
                    loading={mutating}
                    disabled={group.items.length === 0}
                    onClick={() => void handleOwnerCheckout()}
                  >
                    <Sparkles className="h-4 w-4" />
                    Load Group Items to Checkout Cart
                  </Button>
                ) : (
                  <p className="rounded-xl border border-white/[0.07] bg-[#120E0B] px-3 py-2.5 text-center text-[11px] text-[var(--text-secondary)]">
                    Final preview and explicit confirmation stay protected with {group.host_label}.
                  </p>
                )}
              </Card>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
