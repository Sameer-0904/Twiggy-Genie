"use client";

import { useState, type FormEvent } from "react";
import { Check, MapPin, Plus, ShieldCheck, Trash2 } from "lucide-react";

import { Badge, Button, Card, cn } from "@/components/ui/primitives";
import {
  COMMON_ALLERGENS,
  DIETARY_OPTIONS,
  SUPPORTED_CITIES,
} from "@/config/constants";
import { authActions, useAuthStore } from "@/stores/auth-store";
import type { DietaryPreference, UserProfileResponse } from "@/types/api";

function ProfileForm({ profile }: { profile: UserProfileResponse }) {
  const [fullName, setFullName] = useState(profile.full_name || "");
  const [diet, setDiet] = useState<DietaryPreference>(profile.diet);
  const [allergens, setAllergens] = useState<string[]>(profile.allergens || []);
  const [customAllergen, setCustomAllergen] = useState("");
  const [city, setCity] = useState(profile.city || "Bengaluru");
  const [budget, setBudget] = useState(
    profile.default_budget ? String(profile.default_budget) : "",
  );

  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [addrLabel, setAddrLabel] = useState("Home");
  const [addrLine, setAddrLine] = useState("");
  const [addrCity, setAddrCity] = useState(profile.city || "Bengaluru");
  const [addrDefault, setAddrDefault] = useState(true);
  const [savingAddr, setSavingAddr] = useState(false);

  function toggleAllergen(item: string): void {
    const normalized = item.trim().toLowerCase();
    setAllergens((prev) =>
      prev.includes(normalized)
        ? prev.filter((a) => a !== normalized)
        : [...prev, normalized],
    );
  }

  function handleAddCustomAllergen(): void {
    const cleaned = customAllergen.trim().toLowerCase();
    if (!cleaned) return;
    if (!allergens.includes(cleaned)) {
      setAllergens((prev) => [...prev, cleaned]);
    }
    setCustomAllergen("");
  }

  async function handleSavePreferences(e: FormEvent): Promise<void> {
    e.preventDefault();
    setSaving(true);
    setSavedNotice(false);
    setError(null);
    try {
      const parsedBudget = budget.trim() ? Number.parseInt(budget, 10) : null;
      await authActions.updateProfile({
        full_name: fullName.trim() || undefined,
        diet,
        allergens,
        city,
        default_budget: parsedBudget && parsedBudget > 0 ? parsedBudget : null,
      });
      setSavedNotice(true);
      window.setTimeout(() => setSavedNotice(false), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save preferences.");
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateAddress(e: FormEvent): Promise<void> {
    e.preventDefault();
    if (addrLine.trim().length < 3) return;
    setSavingAddr(true);
    setError(null);
    try {
      await authActions.addAddress({
        label: addrLabel.trim() || "Home",
        address_line: addrLine.trim(),
        city: addrCity,
        is_default: addrDefault,
      });
      setAddrLine("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save delivery address.");
    } finally {
      setSavingAddr(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <h1 className="font-display text-3xl text-[var(--text-primary)]">
          Dining Profile & Safety Guardrails
        </h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          Your dietary and allergen settings are strictly enforced across every Genie chat,
          menu filter, and cart action.
        </p>
      </div>

      {error ? (
        <div className="rounded-xl border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] p-4 text-xs text-[#F2A6A6]">
          {error}
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSavePreferences(e)} className="space-y-6">
        <Card className="space-y-5 bg-[var(--bg-surface)] p-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Full Name</span>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent-gold)] focus:outline-none"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Primary City</span>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent-gold)] focus:outline-none"
              >
                {SUPPORTED_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {/* Diet Selector */}
          <div className="space-y-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)]">
              <ShieldCheck className="h-3.5 w-3.5 text-[var(--diet-veg)]" />
              Dietary Classification
            </span>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {DIETARY_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setDiet(opt.value)}
                  className={cn(
                    "rounded-xl border p-3.5 text-left transition-colors",
                    diet === opt.value
                      ? "border-[var(--accent-gold)]/60 bg-[var(--accent-gold-soft)]"
                      : "border-[var(--border-subtle)] bg-[var(--bg-card)]/60 hover:border-[var(--border-strong)]",
                  )}
                >
                  <p className="text-sm font-semibold text-[var(--text-primary)]">
                    {opt.label}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                    {opt.description}
                  </p>
                </button>
              ))}
            </div>
          </div>

          {/* Allergen Selector */}
          <div className="space-y-2.5">
            <span className="block text-xs font-medium text-[var(--text-secondary)]">
              Declared Allergens (strictly blocked before adding to cart)
            </span>
            <div className="flex flex-wrap gap-2">
              {Array.from(new Set([...COMMON_ALLERGENS, ...allergens])).map((item) => {
                const active = allergens.includes(item);
                return (
                  <button
                    key={item}
                    type="button"
                    onClick={() => toggleAllergen(item)}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs capitalize transition-colors",
                      active
                        ? "border-[#C94A4A]/60 bg-[var(--status-danger-soft)] text-[#F2A6A6]"
                        : "border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]",
                    )}
                  >
                    {active ? "Blocking: " : ""}
                    {item.replace("_", " ")}
                  </button>
                );
              })}
            </div>
            <div className="flex max-w-sm gap-2 pt-1">
              <input
                type="text"
                value={customAllergen}
                onChange={(e) => setCustomAllergen(e.target.value)}
                placeholder="Add another allergen (e.g. cashew)"
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-1.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-gold)] focus:outline-none"
              />
              <Button size="sm" variant="secondary" onClick={handleAddCustomAllergen}>
                Add
              </Button>
            </div>
          </div>

          {/* Default Budget */}
          <label className="block max-w-xs space-y-1.5">
            <span className="text-xs font-medium text-[var(--text-secondary)]">
              Default Order Budget Ceiling (INR ₹)
            </span>
            <input
              type="number"
              min={50}
              step={50}
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              placeholder="e.g. 500"
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent-gold)] focus:outline-none"
            />
          </label>

          <div className="flex items-center gap-3 pt-2">
            <Button type="submit" size="md" loading={saving}>
              Save Preferences
            </Button>
            {savedNotice ? (
              <span className="inline-flex items-center gap-1 text-xs text-[#9CC99B]">
                <Check className="h-3.5 w-3.5" />
                Saved cleanly
              </span>
            ) : null}
          </div>
        </Card>
      </form>

      {/* Delivery Addresses */}
      <Card className="space-y-4 bg-[var(--bg-surface)] p-6">
        <div className="flex items-center gap-2">
          <MapPin className="h-4 w-4 text-[var(--accent-gold)]" />
          <h2 className="font-display text-xl text-[var(--text-primary)]">
            Delivery Addresses
          </h2>
        </div>

        <div className="space-y-2.5">
          {profile.addresses.length === 0 ? (
            <p className="text-xs text-[var(--text-secondary)]">
              No saved addresses yet. Add one below for accurate delivery ETA estimation.
            </p>
          ) : (
            profile.addresses.map((addr) => (
              <div
                key={addr.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3.5"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-[var(--text-primary)]">
                      {addr.label}
                    </span>
                    {addr.is_default ? <Badge tone="gold">Default</Badge> : null}
                  </div>
                  <p className="mt-1 text-xs text-[var(--text-secondary)]">
                    {addr.address_line} · {addr.city}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {!addr.is_default ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        void authActions.updateAddress(addr.id, { is_default: true })
                      }
                    >
                      Set Default
                    </Button>
                  ) : null}
                  <button
                    type="button"
                    aria-label={`Delete address ${addr.label}`}
                    onClick={() => void authActions.removeAddress(addr.id)}
                    className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-white/5 hover:text-[#F2A6A6]"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        <form
          onSubmit={(e) => void handleCreateAddress(e)}
          className="grid grid-cols-1 gap-3 border-t border-[var(--border-subtle)] pt-4 sm:grid-cols-12"
        >
          <input
            type="text"
            value={addrLabel}
            onChange={(e) => setAddrLabel(e.target.value)}
            placeholder="Label (Home / Work)"
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-xs text-[var(--text-primary)] sm:col-span-3"
          />
          <input
            type="text"
            required
            value={addrLine}
            onChange={(e) => setAddrLine(e.target.value)}
            placeholder="Street address, landmark, apartment..."
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-xs text-[var(--text-primary)] sm:col-span-5"
          />
          <select
            value={addrCity}
            onChange={(e) => setAddrCity(e.target.value)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-2 text-xs text-[var(--text-primary)] sm:col-span-2"
          >
            {SUPPORTED_CITIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <Button type="submit" size="sm" loading={savingAddr} className="sm:col-span-2">
            <Plus className="h-3.5 w-3.5" />
            Add
          </Button>
          <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] sm:col-span-12">
            <input
              type="checkbox"
              checked={addrDefault}
              onChange={(e) => setAddrDefault(e.target.checked)}
              className="accent-[var(--accent-gold)]"
            />
            Set as default delivery address
          </label>
        </form>
      </Card>
    </div>
  );
}

export default function ProfilePage() {
  const { profile } = useAuthStore();
  if (!profile) return null;
  return <ProfileForm key={profile.id} profile={profile} />;
}
