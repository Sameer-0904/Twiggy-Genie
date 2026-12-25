import { useSyncExternalStore } from "react";

import { genieApi } from "@/lib/api-client";
import { streamGenieChat } from "@/lib/sse-client";
import { cartActions, registerOrderMilestoneHandler } from "@/stores/cart-store";
import type {
  ConversationSummaryDTO,
  GenieCatalogRecommendations,
  GenieToolCallRecord,
  GenieUsageStats,
  OrderPreviewResponse,
  OrderResponse,
  OrderTrackResponse,
} from "@/types/api";

export interface GenieUIMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  toolCalls: GenieToolCallRecord[];
  recommendations: GenieCatalogRecommendations;
  clarificationQuestion?: string | null;
  confirmationPreview?: OrderPreviewResponse | null;
  requiresHighValueConfirmation?: boolean;
  placedOrder?: (OrderResponse & { order_id?: string }) | null;
  usage?: GenieUsageStats | null;
  isStreaming?: boolean;
}

export interface GenieState {
  conversations: ConversationSummaryDTO[];
  loadingThreads: boolean;
  activeConversationId: string | null;
  messages: GenieUIMessage[];
  streaming: boolean;
  error: string | null;
}

const EMPTY_REC: GenieCatalogRecommendations = { restaurants: [], dishes: [] };

const initialState: GenieState = {
  conversations: [],
  loadingThreads: false,
  activeConversationId: null,
  messages: [],
  streaming: false,
  error: null,
};

let state: GenieState = { ...initialState };
let activeAbortController: AbortController | null = null;
const pushedOrderMilestones = new Set<string>();
const listeners = new Set<() => void>();

function emit(): void {
  for (const listener of listeners) {
    listener();
  }
}

function setState(patch: Partial<GenieState>): void {
  state = { ...state, ...patch };
  emit();
}

function patchMessage(id: string, updater: (msg: GenieUIMessage) => GenieUIMessage): void {
  state = {
    ...state,
    messages: state.messages.map((m) => (m.id === id ? updater(m) : m)),
  };
  emit();
}

function mergeRecommendations(
  current: GenieCatalogRecommendations,
  restaurants: GenieCatalogRecommendations["restaurants"],
  dishes: GenieCatalogRecommendations["dishes"],
): GenieCatalogRecommendations {
  const rMap = new Map(current.restaurants.map((r) => [r.id, r]));
  for (const r of restaurants) rMap.set(r.id, r);
  const dMap = new Map(current.dishes.map((d) => [d.id, d]));
  for (const d of dishes) dMap.set(d.id, d);
  return {
    restaurants: Array.from(rMap.values()).slice(0, 6),
    dishes: Array.from(dMap.values()).slice(0, 12),
  };
}

export const genieActions = {
  getSnapshot(): GenieState {
    return state;
  },

  pushLiveOrderStatusUpdate(order: OrderTrackResponse): void {
    const milestoneKey = `${order.order_id}:${order.status}`;
    if (pushedOrderMilestones.has(milestoneKey)) return;
    pushedOrderMilestones.add(milestoneKey);

    const statusLabels: Record<string, string> = {
      ACCEPTED: `Kitchen accepted your order #${order.order_id} from ${order.restaurant_name}.`,
      PREPARING: `${order.restaurant_name} is now preparing your order #${order.order_id} (~${order.estimated_eta_minutes}m ETA).`,
      OUT_FOR_DELIVERY: `Courier picked up #${order.order_id} from ${order.restaurant_name} and is on the way!`,
      DELIVERED: `Order #${order.order_id} from ${order.restaurant_name} has been delivered. Enjoy your meal!`,
      CANCELLED: `Order #${order.order_id} from ${order.restaurant_name} has been cancelled.`,
    };
    const statusMsg = statusLabels[order.status];
    if (!statusMsg) return;

    const liveMsg: GenieUIMessage = {
      id: `live-${order.order_id}-${order.status}`,
      role: "assistant",
      content: statusMsg,
      createdAt: new Date().toISOString(),
      toolCalls: [],
      recommendations: EMPTY_REC,
      isStreaming: false,
    };
    setState({ messages: [...state.messages, liveMsg] });
  },

  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },

  async loadConversations(): Promise<void> {
    setState({ loadingThreads: true });
    try {
      const conversations = await genieApi.listConversations(25);
      setState({ conversations, loadingThreads: false });
    } catch {
      setState({ loadingThreads: false });
    }
  },

  async selectConversation(id: string): Promise<boolean> {
    if (
      state.activeConversationId === id &&
      state.messages.length > 0 &&
      !state.streaming
    ) {
      return true;
    }
    genieActions.stopStreaming();
    setState({ error: null, activeConversationId: id });
    try {
      const detail = await genieApi.getConversation(id);
      const uiMessages: GenieUIMessage[] = detail.messages
        .filter((m) => m.role === "user" || m.role === "assistant")
        .map((m) => ({
          id: m.id,
          role: m.role as "user" | "assistant",
          content: m.content,
          createdAt: m.created_at,
          toolCalls: m.tool_calls || [],
          recommendations: m.recommendations || EMPTY_REC,
        }));
      setState({ activeConversationId: detail.id, messages: uiMessages });
      return true;
    } catch (err) {
      setState({
        activeConversationId: null,
        messages: [],
        error: err instanceof Error ? err.message : "Could not load conversation",
      });
      return false;
    }
  },

  startNewConversation(): void {
    genieActions.stopStreaming();
    setState({
      activeConversationId: null,
      messages: [],
      error: null,
    });
  },

  async deleteConversation(id: string): Promise<void> {
    try {
      await genieApi.deleteConversation(id);
      const next = state.conversations.filter((c) => c.id !== id);
      const resetCurrent = state.activeConversationId === id;
      setState({
        conversations: next,
        ...(resetCurrent ? { activeConversationId: null, messages: [] } : {}),
      });
    } catch (err) {
      setState({
        error: err instanceof Error ? err.message : "Could not delete conversation",
      });
    }
  },

  stopStreaming(): void {
    if (activeAbortController) {
      activeAbortController.abort();
      activeAbortController = null;
    }
    if (state.streaming) {
      setState({
        streaming: false,
        messages: state.messages.map((m) =>
          m.isStreaming ? { ...m, isStreaming: false } : m,
        ),
      });
    }
  },

  async sendMessage(text: string): Promise<void> {
    const trimmed = text.trim();
    if (!trimmed || state.streaming) return;

    const userMsgId = `u-${Date.now()}`;
    const assistantMsgId = `a-${Date.now() + 1}`;
    const nowIso = new Date().toISOString();

    const userMsg: GenieUIMessage = {
      id: userMsgId,
      role: "user",
      content: trimmed,
      createdAt: nowIso,
      toolCalls: [],
      recommendations: EMPTY_REC,
    };

    const assistantMsg: GenieUIMessage = {
      id: assistantMsgId,
      role: "assistant",
      content: "",
      createdAt: nowIso,
      toolCalls: [],
      recommendations: EMPTY_REC,
      isStreaming: true,
    };

    activeAbortController = new AbortController();
    setState({
      messages: [...state.messages, userMsg, assistantMsg],
      streaming: true,
      error: null,
    });

    try {
      await streamGenieChat({
        message: trimmed,
        conversationId: state.activeConversationId,
        signal: activeAbortController.signal,
        onEvent: (evt) => {
          switch (evt.event) {
            case "tool_call_started":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                toolCalls: [
                  ...m.toolCalls,
                  {
                    tool_call_id: evt.data.tool_call_id,
                    tool_name: evt.data.tool_name,
                    arguments: evt.data.arguments,
                    status: "running",
                    summary: "Running...",
                    duration_ms: 0,
                  },
                ],
              }));
              break;

            case "tool_call_completed":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                toolCalls: m.toolCalls.map((t) =>
                  t.tool_call_id === evt.data.tool_call_id
                    ? {
                        ...t,
                        status: "completed",
                        summary: evt.data.summary,
                        duration_ms: evt.data.duration_ms,
                      }
                    : t,
                ),
              }));
              break;

            case "tool_call_failed":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                toolCalls: m.toolCalls.map((t) =>
                  t.tool_call_id === evt.data.tool_call_id
                    ? {
                        ...t,
                        status: evt.data.error_code.includes("GATE") ||
                          evt.data.error_code.includes("CONFIRMATION") ||
                          evt.data.error_code.includes("APPROVAL")
                          ? "blocked"
                          : "failed",
                        error_code: evt.data.error_code,
                        summary: evt.data.message,
                      }
                    : t,
                ),
              }));
              break;

            case "catalog_results":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                recommendations: mergeRecommendations(
                  m.recommendations,
                  evt.data.restaurants || [],
                  evt.data.dishes || [],
                ),
              }));
              break;

            case "clarification_required":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                clarificationQuestion: evt.data.question,
              }));
              break;

            case "cart_updated":
              cartActions.applyStreamCart(evt.data.cart);
              break;

            case "confirmation_required":
              cartActions.applyStreamPreview(evt.data.preview);
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                confirmationPreview: evt.data.preview,
                requiresHighValueConfirmation: evt.data.requires_high_value_confirmation,
              }));
              break;

            case "order_placed": {
              const ordId = evt.data.order.order_id || evt.data.order.id;
              void cartActions.applyStreamOrderPlaced(ordId);
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                placedOrder: evt.data.order,
                confirmationPreview: null,
              }));
              break;
            }

            case "token":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                content: `${m.content}${evt.data.delta}`,
              }));
              break;

            case "done": {
              const finalPayload = evt.data;
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                content: finalPayload.message || m.content,
                toolCalls:
                  finalPayload.tool_calls?.length ? finalPayload.tool_calls : m.toolCalls,
                recommendations:
                  finalPayload.recommendations?.dishes?.length ||
                  finalPayload.recommendations?.restaurants?.length
                    ? finalPayload.recommendations
                    : m.recommendations,
                placedOrder: finalPayload.order ?? m.placedOrder,
                usage: finalPayload.usage,
                isStreaming: false,
              }));
              const resolvedTitle = finalPayload.conversation_title;
              if (
                finalPayload.tool_calls?.some(
                  (t) =>
                    (t.tool_name === "cancel_order" || t.tool_name === "track_order") &&
                    t.status === "completed",
                )
              ) {
                void cartActions.syncOrderIfActive();
              }
              const updatedThreads = state.conversations.some(
                (c) => c.id === finalPayload.conversation_id,
              )
                ? state.conversations.map((c) =>
                    c.id === finalPayload.conversation_id && resolvedTitle
                      ? { ...c, title: resolvedTitle, updated_at: new Date().toISOString() }
                      : c,
                  )
                : resolvedTitle
                  ? [
                      {
                        id: finalPayload.conversation_id,
                        title: resolvedTitle,
                        created_at: new Date().toISOString(),
                        updated_at: new Date().toISOString(),
                      },
                      ...state.conversations,
                    ]
                  : state.conversations;

              setState({
                activeConversationId: finalPayload.conversation_id,
                conversations: updatedThreads,
                streaming: false,
              });
              if (
                typeof window !== "undefined" &&
                (window.location.pathname === "/genie" ||
                  window.location.pathname === "/genie/") &&
                finalPayload.conversation_id
              ) {
                window.history.replaceState(
                  null,
                  "",
                  `/genie/${finalPayload.conversation_id}`,
                );
              }
              void genieActions.loadConversations();
              break;
            }

            case "error":
              patchMessage(assistantMsgId, (m) => ({
                ...m,
                content: m.content || evt.data.message,
                isStreaming: false,
              }));
              setState({ streaming: false, error: evt.data.message });
              break;
          }
        },
      });
    } catch (err) {
      if ((err as { name?: string })?.name === "AbortError") {
        patchMessage(assistantMsgId, (m) => ({
          ...m,
          content: m.content ? `${m.content} *(stopped)*` : "Response stopped.",
          isStreaming: false,
        }));
      } else {
        const message =
          err instanceof Error ? err.message : "Could not reach Genie right now.";
        patchMessage(assistantMsgId, (m) => ({
          ...m,
          content:
            m.content ||
            "I couldn't finish that request right now. Your cart and orders remain safely unchanged.",
          isStreaming: false,
        }));
        setState({ error: message });
      }
    } finally {
      activeAbortController = null;
      setState({ streaming: false });
      patchMessage(assistantMsgId, (m) => ({ ...m, isStreaming: false }));
    }
  },

  reset(): void {
    genieActions.stopStreaming();
    state = { ...initialState };
    emit();
  },
};

export function useGenieStore(): GenieState {
  return useSyncExternalStore(
    genieActions.subscribe,
    genieActions.getSnapshot,
    genieActions.getSnapshot,
  );
}

if (typeof window !== "undefined") {
  registerOrderMilestoneHandler((order) => {
    genieActions.pushLiveOrderStatusUpdate(order);
  });
}
