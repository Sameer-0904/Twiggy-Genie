"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Clock, CloudRain, History, RotateCcw, Send, Sparkles, Square, Sun } from "lucide-react";

import { DishDetailModal } from "@/components/dishes/dish-detail-modal";
import { MessageBubble } from "@/components/genie/message-bubbles/message-bubble";
import { Badge } from "@/components/ui/primitives";
import { STARTER_PROMPTS } from "@/config/constants";
import { recommendationsApi } from "@/lib/api-client";
import { formatDietLabel } from "@/lib/formatters";
import { useAuthStore } from "@/stores/auth-store";
import { useCartStore } from "@/stores/cart-store";
import { genieActions, useGenieStore } from "@/stores/genie-store";
import type { ContextualRecommendationsResponse, DishItem } from "@/types/api";

interface GenieWorkspaceProps {
  conversationId?: string;
}

export function GenieWorkspace({ conversationId }: GenieWorkspaceProps) {
  const router = useRouter();
  const { profile } = useAuthStore();
  const { cart } = useCartStore();
  const { messages, streaming, error } = useGenieStore();

  const [draft, setDraft] = useState("");
  const [selectedDish, setSelectedDish] = useState<DishItem | null>(null);
  const [contextual, setContextual] = useState<ContextualRecommendationsResponse | null>(null);
  const scrollAreaRef = useRef<HTMLDivElement | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const handleStreamProgress = useCallback(() => {
    const container = scrollAreaRef.current;
    if (!container) return;
    const distanceFromBottom =
      container.scrollHeight - container.scrollTop - container.clientHeight;
    if (distanceFromBottom < 180) {
      container.scrollTop = container.scrollHeight;
    }
  }, []);

  useEffect(() => {
    if (!conversationId) return;
    let cancelled = false;
    void genieActions.selectConversation(conversationId).then((ok) => {
      if (!cancelled && !ok) {
        router.replace("/genie");
      }
    });
    return () => {
      cancelled = true;
    };
  }, [conversationId, router]);

  useEffect(() => {
    if (messages.length === 0) return;
    const container = scrollAreaRef.current;
    if (!container) return;
    if (typeof container.scrollTo === "function") {
      container.scrollTo({ top: container.scrollHeight, behavior: "smooth" });
    } else {
      container.scrollTop = container.scrollHeight;
    }
  }, [messages.length, streaming]);

  useEffect(() => {
    if (!profile) return;
    let cancelled = false;
    const clientHour = new Date().getHours();
    recommendationsApi
      .getContextual({ client_hour: clientHour, include_weather: true, limit: 4 })
      .then((res) => {
        if (!cancelled) setContextual(res);
      })
      .catch(() => {
        // Non-critical contextual header stays optional
      });
    return () => {
      cancelled = true;
    };
  }, [profile]);

  async function submitText(text: string): Promise<void> {
    const trimmed = text.trim();
    if (!trimmed || streaming) return;
    setDraft("");
    await genieActions.sendMessage(trimmed);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>): void {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitText(draft);
    }
  }

  function handleNewChat(): void {
    genieActions.startNewConversation();
    if (typeof window !== "undefined" && window.location.pathname !== "/genie") {
      router.push("/genie");
    }
  }

  if (!profile) return null;

  const hasConversation = messages.length > 0;
  const showWelcomeHero = !hasConversation && !conversationId;
  const hasCartItems = Boolean(cart && cart.items.length > 0);
  const suggestionChips = [
    ...(contextual?.time_prompts?.length ? contextual.time_prompts : STARTER_PROMPTS).slice(0, 2),
    "Hinglish: Kuch teekha ₹300 ke andar",
  ];

  return (
    <div className="relative flex h-full min-h-0 flex-1 flex-col overflow-hidden bg-[#120E0B]">
      {/* Full-Workspace Culinary Background Banner */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-0">
        <Image
          src="/images/cuisines/biryani.jpg"
          alt=""
          fill
          priority
          sizes="1200px"
          className="object-cover object-center opacity-55"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-[#0C0907]/92 via-[#0F0B09]/72 to-[#120E0B]/50" />
        <div className="absolute inset-0 bg-gradient-to-b from-[#0C0907]/25 via-[#130E0B]/58 to-[#110D0A]/86" />
      </div>

      {/* Foreground Header Floating Over Full Banner */}
      <header
        className={`relative z-10 flex shrink-0 flex-wrap items-end gap-2.5 px-4 sm:gap-4 sm:px-9 ${
          showWelcomeHero
            ? "justify-between pb-2 pt-4 sm:pb-4 sm:pt-8"
            : "justify-end pb-2 pt-3 sm:pt-4"
        }`}
      >
        {showWelcomeHero ? (
          <div className="max-w-xl">
            <h1 className="font-display text-3xl font-semibold tracking-tight text-white sm:text-5xl">
              What are you{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">craving</span>{" "}
              today?
            </h1>
            <p className="mt-1.5 text-xs leading-relaxed text-[#E3D9CD] sm:mt-2.5 sm:text-[15px]">
              Tell Genie your mood, spice level, or budget — safe for{" "}
              <span className="font-medium text-white">{formatDietLabel(profile.diet)}</span>{" "}
              dining in {profile.city}.
            </p>
          </div>
        ) : null}

        <div className="flex items-center gap-2">
          {contextual ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-[#191410]/80 px-3 py-1.5 text-[11px] text-[#E6DDD0] backdrop-blur-md">
              {contextual.weather?.is_rainy ? (
                <CloudRain className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
              ) : contextual.weather ? (
                <Sun className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
              ) : (
                <Clock className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
              )}
              {contextual.context_label}
            </span>
          ) : null}

          {hasConversation || conversationId ? (
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.14] bg-[#191410]/85 px-3.5 py-1.5 text-xs text-[var(--text-secondary)] shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-md transition-all hover:border-[var(--accent-gold)]/50 hover:text-white active:scale-[0.97]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              New Chat
            </button>
          ) : null}
        </div>
      </header>

      {/* Transparent Chat Foreground Over Full Banner (Scrolls only when messages exist) */}
      <div className="relative z-10 flex min-h-0 flex-1 flex-col overflow-hidden">
        <div
          ref={scrollAreaRef}
          data-testid="genie-scroll-area"
          className={
            hasConversation
              ? "flex-1 overflow-y-auto overscroll-contain px-4 pb-3 pt-2 sm:px-8 sm:pb-6 sm:pt-3 [mask-image:linear-gradient(to_bottom,transparent_0px,black_16px,black_calc(100%-8px),transparent_100%)]"
              : "flex flex-1 flex-col justify-center overflow-hidden px-4 py-1.5 sm:px-8 sm:py-4"
          }
        >
          <div className="mx-auto w-full max-w-4xl space-y-3 sm:space-y-5">
            {!hasConversation ? (
              <div className="space-y-2.5 rounded-[22px] border border-white/[0.1] bg-[#18130F]/78 p-3.5 text-center shadow-[0_18px_50px_rgba(0,0,0,0.45),inset_0_1px_0_rgba(255,255,255,0.06)] backdrop-blur-xl sm:space-y-4 sm:p-7">
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-gold)]">
                  {contextual ? `${contextual.greeting} · Try asking Genie` : "Try asking Genie"}
                </p>
                <div className="mt-2 flex flex-wrap justify-center gap-2 sm:mt-3">
                  {suggestionChips.map((prompt) => {
                    const isHinglishChip = prompt.startsWith("Hinglish:");
                    const query = isHinglishChip
                      ? "Kuch teekha aur veg ₹300 ke andar dikhao"
                      : prompt;
                    return (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => void submitText(query)}
                        className={
                          isHinglishChip
                            ? "rounded-full border border-[var(--accent-gold)]/35 bg-[var(--accent-gold-soft)] px-3.5 py-1.5 text-xs font-medium text-[var(--accent-gold)] shadow-[inset_0_1px_0_rgba(255,255,255,0.08)] transition-all hover:border-[var(--accent-gold)]/60 active:scale-[0.98] sm:px-4 sm:py-2"
                            : "rounded-full border border-white/[0.1] bg-[#231C16]/85 px-3.5 py-1.5 text-xs text-[var(--text-primary)] shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] transition-all hover:border-[var(--accent-gold)]/55 hover:bg-[#2C231B] active:scale-[0.98] sm:px-4 sm:py-2"
                        }
                      >
                        {prompt}
                      </button>
                    );
                  })}
                </div>

                {contextual?.usual_favorites && contextual.usual_favorites.length > 0 ? (
                  <div className="border-t border-white/[0.08] pt-3">
                    <p className="mb-1.5 inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--text-secondary)]">
                      <History className="h-3.5 w-3.5 text-[var(--accent-gold)]" />
                      Your Safe Usuals
                    </p>
                    <div className="flex flex-wrap justify-center gap-2">
                      {contextual.usual_favorites.slice(0, 2).map((fav) => (
                        <button
                          key={fav.dish_id}
                          type="button"
                          onClick={() =>
                            void submitText(
                              `Order my usual ${fav.dish_name} from ${fav.restaurant_name} (${fav.restaurant_id})`,
                            )
                          }
                          className="rounded-full border border-[#5B8A5A]/40 bg-[#5B8A5A]/20 px-3 py-1 text-xs text-[#C6E5C5] transition-all hover:bg-[#5B8A5A]/30 active:scale-[0.98] sm:px-3.5 sm:py-1.5"
                        >
                          {fav.dish_name} · {fav.restaurant_name} ({fav.order_count}×)
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : (
              <div className="space-y-5">
                {messages.map((msg, idx) => (
                  <MessageBubble
                    key={msg.id}
                    message={msg}
                    isLatest={idx === messages.length - 1}
                    streaming={streaming}
                    onViewDish={(dish) => setSelectedDish(dish)}
                    onQuickSend={(text) => void submitText(text)}
                    onAskRestaurant={(rest) =>
                      void submitText(
                        `Show me compatible dishes from ${rest.name} (${rest.id})`,
                      )
                    }
                    onStreamProgress={handleStreamProgress}
                  />
                ))}
              </div>
            )}

            {error ? (
              <div
                role="alert"
                className="rounded-xl border border-[#C94A4A]/45 bg-[#2A1414]/88 px-4 py-3 text-xs text-[#F2A6A6] backdrop-blur-md"
              >
                {error}
              </div>
            ) : null}

            <div ref={endRef} />
          </div>
        </div>
      </div>

      {/* Bottom Floating Pill Composer */}
      <div className="relative z-10 shrink-0 px-3.5 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-1 sm:px-8 sm:pb-3.5 sm:pt-1.5">
        <div className="mx-auto max-w-4xl space-y-2">
          {hasCartItems && !streaming ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone="neutral" className="bg-[#1C1612]/80 text-[10px] backdrop-blur-md">
                Quick edits
              </Badge>
              {["Make it two", "Swap for something less spicy", "Preview my order"].map(
                (chip) => (
                  <button
                    key={chip}
                    type="button"
                    onClick={() => void submitText(chip)}
                    className="rounded-full border border-white/[0.1] bg-[#1E1914]/85 px-3 py-1 text-[11px] text-[var(--text-secondary)] backdrop-blur-md hover:border-[var(--accent-gold)]/50 hover:text-[var(--text-primary)]"
                  >
                    {chip}
                  </button>
                ),
              )}
            </div>
          ) : null}

          <div className="flex items-center gap-2 rounded-2xl border border-white/[0.12] bg-[#18130F]/84 px-3.5 py-1.5 shadow-[0_14px_34px_rgba(0,0,0,0.48),inset_0_1px_0_rgba(255,255,255,0.07)] backdrop-blur-xl focus-within:border-[var(--accent-gold)]">
            <Sparkles className="h-4 w-4 shrink-0 text-[var(--accent-gold)]" />
            <textarea
              rows={1}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask Genie"
              aria-label="Message Genie"
              className="max-h-32 min-h-[36px] flex-1 resize-none bg-transparent py-1.5 text-sm leading-5 text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
            />
            {streaming ? (
              <button
                type="button"
                onClick={() => genieActions.stopStreaming()}
                aria-label="Stop response"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#C94A4A] text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.2)] transition-all hover:opacity-90 active:scale-[0.95]"
              >
                <Square className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                type="button"
                disabled={!draft.trim()}
                onClick={() => void submitText(draft)}
                aria-label="Send message"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[var(--accent-gold)] text-[#14100C] shadow-[inset_0_1px_0_rgba(255,255,255,0.3)] transition-all hover:bg-[var(--accent-gold-hover)] active:scale-[0.95] disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Send className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
      </div>

      <DishDetailModal
        dish={selectedDish}
        onClose={() => setSelectedDish(null)}
        onAskGenie={(dish) =>
          void submitText(
            `Tell me about ${dish.name} from ${dish.restaurant_name || dish.restaurant_id} and suggest similar safe options`,
          )
        }
      />
    </div>
  );
}
