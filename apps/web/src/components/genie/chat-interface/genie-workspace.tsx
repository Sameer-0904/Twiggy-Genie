"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { RotateCcw, Send, Sparkles, Square } from "lucide-react";

import { DishDetailModal } from "@/components/dishes/dish-detail-modal";
import { MessageBubble } from "@/components/genie/message-bubbles/message-bubble";
import { Badge } from "@/components/ui/primitives";
import { STARTER_PROMPTS } from "@/config/constants";
import { formatDietLabel } from "@/lib/formatters";
import { useAuthStore } from "@/stores/auth-store";
import { useCartStore } from "@/stores/cart-store";
import { genieActions, useGenieStore } from "@/stores/genie-store";
import type { DishItem } from "@/types/api";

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
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, streaming]);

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
  const hasCartItems = Boolean(cart && cart.items.length > 0);

  return (
    <div className="flex h-full flex-col overflow-hidden bg-[#14100D]">
      {/* Pinned Stationary Hero Banner */}
      <header className="relative flex min-h-[210px] shrink-0 flex-col justify-end overflow-hidden px-6 pb-10 pt-8 sm:min-h-[240px] sm:px-9 sm:pb-11 sm:pt-10">
        <div className="pointer-events-none absolute inset-0">
          <Image
            src="/images/cuisines/biryani.jpg"
            alt="Steaming aromatic saffron biryani"
            fill
            priority
            sizes="1000px"
            className="object-cover object-right opacity-85"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#0E0B09] via-[#0E0B09]/78 to-transparent" />
          <div className="absolute inset-0 bg-gradient-to-b from-[#0E0B09]/25 via-transparent to-[#14100D]" />
        </div>

        <div className="relative z-10 flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-xl">
            <h1 className="font-display text-4xl font-semibold tracking-tight text-white sm:text-5xl">
              What are you{" "}
              <span className="italic font-medium text-[var(--accent-gold)]">
                craving
              </span>{" "}
              today?
            </h1>
            <p className="mt-2.5 text-sm leading-relaxed text-[#DDD3C7] sm:text-[15px]">
              Tell Genie your mood, spice level, or budget — safe for{" "}
              <span className="font-medium text-white">
                {formatDietLabel(profile.diet)}
              </span>{" "}
              dining in {profile.city}.
            </p>
          </div>

          {hasConversation || conversationId ? (
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[#191410]/85 px-3.5 py-1.5 text-xs text-[var(--text-secondary)] backdrop-blur-xs hover:border-[var(--accent-gold)]/50 hover:text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              New Chat
            </button>
          ) : null}
        </div>
      </header>

      {/* Scrollable Conversational Sheet with Smooth Dissolve Fade Into Hero Banner */}
      <div className="relative -mt-5 flex min-h-0 flex-1 flex-col overflow-hidden rounded-t-3xl border-t border-[var(--border-subtle)]/80 bg-[#14100D]">
        {/* Smooth Top Gradient Dissolve Mask */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 z-10 h-10 bg-gradient-to-b from-[#14100D] via-[#14100D]/80 to-transparent"
        />

        <div ref={scrollAreaRef} className="flex-1 overflow-y-auto px-4 pb-6 pt-7 sm:px-8">
          <div className="mx-auto max-w-4xl space-y-5">
            {!hasConversation ? (
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[#1A1511] p-6 text-center sm:p-7">
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-gold)]">
                  Try asking Genie
                </p>
                <div className="mt-4 flex flex-wrap justify-center gap-2.5">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void submitText(prompt)}
                      className="rounded-full border border-[var(--border-subtle)] bg-[#231C16] px-4 py-2 text-xs text-[var(--text-primary)] transition-colors hover:border-[var(--accent-gold)]/55 hover:bg-[#2C231B]"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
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
                className="rounded-xl border border-[#C94A4A]/40 bg-[var(--status-danger-soft)] px-4 py-3 text-xs text-[#F2A6A6]"
              >
                {error}
              </div>
            ) : null}

            <div ref={endRef} />
          </div>
        </div>
      </div>

      {/* Bottom Pill Composer */}
      <div className="shrink-0 border-t border-[var(--border-subtle)]/70 bg-[#14100D] px-4 py-3.5 sm:px-8">
        <div className="mx-auto max-w-4xl space-y-2">
          {hasCartItems && !streaming ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone="neutral" className="text-[10px]">
                Quick edits
              </Badge>
              {["Make it two", "Swap for something less spicy", "Preview my order"].map(
                (chip) => (
                  <button
                    key={chip}
                    type="button"
                    onClick={() => void submitText(chip)}
                    className="rounded-full border border-[var(--border-subtle)] bg-[#1E1914] px-3 py-1 text-[11px] text-[var(--text-secondary)] hover:border-[var(--accent-gold)]/50 hover:text-[var(--text-primary)]"
                  >
                    {chip}
                  </button>
                ),
              )}
            </div>
          ) : null}

          <div className="flex items-center gap-2 rounded-2xl border border-[var(--border-strong)] bg-[#1B1612] px-3.5 py-1.5 focus-within:border-[var(--accent-gold)]">
            <Sparkles className="h-4 w-4 shrink-0 text-[var(--accent-gold)]" />
            <textarea
              rows={1}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type your request..."
              aria-label="Message Genie"
              className="max-h-32 min-h-[38px] flex-1 resize-none bg-transparent py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
            />
            {streaming ? (
              <button
                type="button"
                onClick={() => genieActions.stopStreaming()}
                aria-label="Stop response"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#C94A4A] text-white transition-opacity hover:opacity-90"
              >
                <Square className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                type="button"
                disabled={!draft.trim()}
                onClick={() => void submitText(draft)}
                aria-label="Send message"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[var(--accent-gold)] text-[#14100C] transition-colors hover:bg-[var(--accent-gold-hover)] disabled:cursor-not-allowed disabled:opacity-40"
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
