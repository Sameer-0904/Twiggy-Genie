"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Menu, ShoppingBag, UtensilsCrossed } from "lucide-react";

import { CommercePanel } from "@/components/cart/commerce-panel";
import { OrderArrivalToast } from "@/components/orders/order-arrival-toast";
import { LeftSidebar } from "@/components/shared/left-sidebar";
import { useOrderPolling } from "@/hooks/use-order-polling";
import { useAuthStore } from "@/stores/auth-store";
import { cartActions, useCartStore } from "@/stores/cart-store";
import { genieActions } from "@/stores/genie-store";

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? "";
  const isGenieRoute = pathname === "/genie" || pathname.startsWith("/genie/");
  const { profile } = useAuthStore();
  const { cart, activeOrder } = useCartStore();
  const [navOpen, setNavOpen] = useState(false);
  const [cartOpen, setCartOpen] = useState(false);

  useEffect(() => {
    if (!profile) return;
    void cartActions.loadCart();
    void cartActions.loadLatestActiveOrder();
    void genieActions.loadConversations();
  }, [profile]);

  useOrderPolling(activeOrder, cartActions.refreshActiveOrder);

  return (
    <div className="fixed inset-0 flex h-dvh w-full overflow-hidden overscroll-none bg-[#080605] text-[var(--text-primary)] lg:gap-3.5 lg:p-3.5">
      <OrderArrivalToast />
      {/* Desktop Left Sidebar */}
      <div className="hidden h-full w-[264px] shrink-0 lg:block">
        <LeftSidebar />
      </div>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden bg-[#14100D] lg:rounded-3xl lg:border lg:border-[var(--border-subtle)]">
        {/* Mobile Header */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 lg:hidden">
          <button
            type="button"
            onClick={() => setNavOpen(true)}
            aria-label="Open navigation menu"
            className="rounded-lg p-2 text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
          >
            <Menu className="h-5 w-5" />
          </button>

          <div className="flex items-center gap-2">
            <UtensilsCrossed className="h-4 w-4 text-[var(--accent-gold)]" />
            <span className="font-display text-lg text-[var(--text-primary)]">
              Twiggy Genie
            </span>
          </div>

          <button
            type="button"
            onClick={() => setCartOpen(true)}
            aria-label="Open live cart"
            className="relative rounded-lg p-2 text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)] xl:hidden"
          >
            <ShoppingBag className="h-5 w-5" />
            {cart && cart.item_count > 0 ? (
              <span className="font-mono-tabular absolute right-1 top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[var(--accent-gold)] px-1 text-[10px] font-bold text-[#14100C]">
                {cart.item_count}
              </span>
            ) : null}
          </button>
        </header>

        <main
          className={
            isGenieRoute
              ? "flex min-h-0 flex-1 flex-col overflow-hidden"
              : "min-h-0 flex-1 overflow-y-auto overscroll-contain"
          }
        >
          {children}
        </main>
      </div>

      {/* Desktop Right Commerce Panel */}
      <div className="hidden h-full w-[360px] shrink-0 xl:block">
        <CommercePanel />
      </div>

      {/* Tablet Floating Cart Button (visible on lg screens below xl) */}
      <button
        type="button"
        onClick={() => setCartOpen(true)}
        aria-label="Open order drawer"
        className="fixed bottom-5 right-5 z-30 hidden items-center gap-2 rounded-full border border-[var(--border-strong)] bg-[var(--bg-card)] px-4 py-2.5 text-sm font-medium text-[var(--text-primary)] shadow-lg hover:bg-[var(--bg-card-hover)] lg:inline-flex xl:hidden"
      >
        <ShoppingBag className="h-4 w-4 text-[var(--accent-gold)]" />
        <span>Cart ({cart?.item_count ?? 0})</span>
      </button>

      {/* Mobile Left Drawer */}
      {navOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setNavOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 h-full w-72 max-w-[85vw]">
            <LeftSidebar showClose onNavigate={() => setNavOpen(false)} />
          </div>
        </div>
      ) : null}

      {/* Mobile/Tablet Right Cart Drawer */}
      {cartOpen ? (
        <div className="fixed inset-0 z-50 flex justify-end xl:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setCartOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 h-full w-96 max-w-[92vw]">
            <CommercePanel showClose onCloseDrawer={() => setCartOpen(false)} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
