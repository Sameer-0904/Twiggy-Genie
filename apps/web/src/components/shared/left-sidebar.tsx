"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import {
  ArrowRight,
  ChefHat,
  ChevronDown,
  ChevronUp,
  ClipboardList,
  Compass,
  History,
  Home,
  LogOut,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";

import { cn } from "@/components/ui/primitives";
import { formatDietLabel } from "@/lib/formatters";
import { authActions, useAuthStore } from "@/stores/auth-store";
import { cartActions } from "@/stores/cart-store";
import { genieActions, useGenieStore } from "@/stores/genie-store";

interface LeftSidebarProps {
  onNavigate?: () => void;
  showClose?: boolean;
}

const NAV_ITEMS = [
  { href: "/genie", label: "Home", icon: Home },
  { href: "/restaurants", label: "Explore", icon: Compass },
  { href: "/orders", label: "Orders", icon: ClipboardList },
  { href: "/profile", label: "Profile & Preferences", icon: User },
];

export function LeftSidebar({ onNavigate, showClose = false }: LeftSidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { profile } = useAuthStore();
  const { conversations, activeConversationId } = useGenieStore();
  const [historyOpen, setHistoryOpen] = useState(true);

  function handleGeniePick(): void {
    genieActions.startNewConversation();
    if (pathname !== "/genie") {
      router.push("/genie");
    }
    onNavigate?.();
    const dietLabel = profile ? formatDietLabel(profile.diet) : "vegetarian";
    void genieActions.sendMessage(
      `Surprise me with something spicy and ${dietLabel.toLowerCase()} under my budget!`,
    );
  }

  function handleSignOut(): void {
    genieActions.reset();
    cartActions.reset();
    authActions.signOut();
    router.replace("/login");
  }

  return (
    <aside
      aria-label="Primary navigation"
      className="flex h-full w-full flex-col overflow-hidden border-r border-[var(--border-subtle)] bg-[#120F0C] lg:rounded-3xl lg:border"
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between px-5 pb-4 pt-5">
        <Link
          href="/genie"
          onClick={() => {
            genieActions.startNewConversation();
            onNavigate?.();
          }}
          className="flex items-center gap-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
        >
          <div className="flex h-9 w-9 items-center justify-center text-[var(--accent-gold)]">
            <ChefHat className="h-7 w-7 stroke-[1.75]" />
          </div>
          <div className="leading-tight">
            <span className="block text-base font-semibold tracking-tight text-[var(--text-primary)]">
              Twiggy
            </span>
            <span className="block text-base font-semibold tracking-tight text-[var(--accent-gold)]">
              Genie
            </span>
          </div>
        </Link>

        {showClose ? (
          <button
            type="button"
            onClick={onNavigate}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        ) : null}
      </div>

      {/* Navigation Links */}
      <nav className="flex min-h-0 flex-1 flex-col space-y-1.5 px-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active =
            item.href === "/genie"
              ? pathname === "/genie" || pathname.startsWith("/genie/")
              : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => {
                if (item.href === "/genie") {
                  genieActions.startNewConversation();
                }
                onNavigate?.();
              }}
              className={cn(
                "flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-sm transition-all",
                active
                  ? "border-[#5A4329]/60 bg-gradient-to-r from-[#382919] to-[#261C12] font-medium text-[var(--text-primary)] shadow-xs"
                  : "border-transparent text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]",
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  active ? "text-[var(--accent-gold)]" : "text-[var(--text-secondary)]",
                )}
              />
              <span>{item.label}</span>
            </Link>
          );
        })}

        {/* Shareable Thread History Links */}
        <button
          type="button"
          onClick={() => setHistoryOpen((v) => !v)}
          className="flex w-full items-center justify-between rounded-xl border border-transparent px-3.5 py-2 text-xs text-[var(--text-secondary)] transition-colors hover:bg-white/5 hover:text-[var(--text-primary)]"
        >
          <span className="inline-flex items-center gap-2.5">
            <History className="h-3.5 w-3.5" />
            <span>Recent Chats ({conversations.length})</span>
          </span>
          {historyOpen ? (
            <ChevronUp className="h-3.5 w-3.5" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5" />
          )}
        </button>

        {historyOpen ? (
          <div className="min-h-0 flex-1 space-y-1 overflow-y-auto pl-2 pr-1">
            {conversations.length === 0 ? (
              <p className="px-3 py-1.5 text-[11px] text-[var(--text-muted)]">No chats yet.</p>
            ) : (
              conversations.map((conv) => {
                const isSelected =
                  pathname === `/genie/${conv.id}` ||
                  (activeConversationId === conv.id && pathname.startsWith("/genie"));
                return (
                  <div
                    key={conv.id}
                    className={cn(
                      "group flex items-center justify-between gap-1 rounded-lg px-2.5 py-1.5 text-xs transition-colors",
                      isSelected
                        ? "bg-[var(--bg-card)] text-[var(--accent-gold)] font-medium"
                        : "text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]",
                    )}
                  >
                    <Link
                      href={`/genie/${conv.id}`}
                      onClick={onNavigate}
                      className="min-w-0 flex-1 truncate"
                      title={conv.title}
                    >
                      {conv.title}
                    </Link>
                    <button
                      type="button"
                      onClick={async () => {
                        await genieActions.deleteConversation(conv.id);
                        if (pathname === `/genie/${conv.id}`) {
                          router.push("/genie");
                        }
                      }}
                      aria-label={`Delete conversation ${conv.title}`}
                      className="opacity-0 group-hover:opacity-100 focus:opacity-100 text-[var(--text-muted)] hover:text-[#F2A6A6]"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        ) : (
          <div className="flex-1" />
        )}
      </nav>

      {/* Editorial Promo Card */}
      <div className="px-3.5 pb-3 pt-2">
        <div
          onClick={handleGeniePick}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              handleGeniePick();
            }
          }}
          className="group relative cursor-pointer overflow-hidden rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] transition-colors hover:border-[var(--accent-gold)]/55 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-gold)]"
        >
          <div className="relative h-40 w-full">
            <Image
              src="/images/cuisines/north-indian.jpg"
              alt="Signature spiced curry platter"
              fill
              sizes="240px"
              className="object-cover object-bottom transition-transform duration-500 group-hover:scale-105"
            />
            <div className="absolute inset-0 bg-gradient-to-b from-[#1A140F]/95 via-[#1A140F]/70 to-transparent" />
          </div>

          <div className="absolute inset-0 flex flex-col justify-between p-4">
            <div>
              <div className="flex items-start justify-between">
                <p className="text-sm leading-snug text-[#EAE1D5]">
                  Craving
                  <br />
                  <strong className="font-semibold text-white">Something Special?</strong>
                </p>
                <Sparkles className="h-4 w-4 text-[var(--accent-gold)]" />
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">Let Genie decide!</p>
            </div>

            <div className="flex justify-end">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-[var(--accent-gold)] text-[#14100C] shadow-md transition-transform group-hover:translate-x-0.5">
                <ArrowRight className="h-3.5 w-3.5" />
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom User Pill */}
      {profile ? (
        <div className="border-t border-[var(--border-subtle)] px-3.5 py-3">
          <div className="flex items-center justify-between gap-2 rounded-xl px-1.5 py-1">
            <div className="flex min-w-0 items-center gap-2.5">
              {profile.avatar_url ? (
                <Image
                  src={profile.avatar_url}
                  alt={profile.full_name || profile.email}
                  width={34}
                  height={34}
                  className="h-8 w-8 rounded-full border border-[var(--border-strong)] object-cover"
                />
              ) : (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-card)] text-xs font-semibold text-[var(--accent-gold)]">
                  {(profile.full_name || profile.email).slice(0, 1).toUpperCase()}
                </div>
              )}
              <div className="min-w-0">
                <p className="truncate text-xs font-medium text-[var(--text-primary)]">
                  {profile.full_name || "Twiggy Diner"}
                </p>
                <p className="truncate text-[11px] text-[var(--text-secondary)]">
                  {formatDietLabel(profile.diet)} · {profile.city}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleSignOut}
              title="Sign out"
              aria-label="Sign out"
              className="rounded-md p-1.5 text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      ) : null}
    </aside>
  );
}
