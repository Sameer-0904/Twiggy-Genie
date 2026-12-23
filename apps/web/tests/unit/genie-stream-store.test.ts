import { afterEach, describe, expect, it, vi } from "vitest";

import { genieApi } from "@/lib/api-client";
import * as sseClient from "@/lib/sse-client";
import { cartActions } from "@/stores/cart-store";
import { genieActions } from "@/stores/genie-store";
import type { GenieSSEEvent } from "@/types/api";

afterEach(() => {
  genieActions.reset();
  cartActions.reset();
  vi.restoreAllMocks();
});

describe("Genie Store SSE Streaming Synchronization", () => {
  it("streams tool calls, catalog recommendations, cart updates, and order preview cleanly", async () => {
    vi.spyOn(genieApi, "listConversations").mockResolvedValue([
      {
        id: "conv-1",
        title: "Spicy Dosa Picks",
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);

    vi.spyOn(sseClient, "streamGenieChat").mockImplementation(async ({ onEvent }) => {
      const events: GenieSSEEvent[] = [
        {
          event: "tool_call_started",
          data: {
            tool_call_id: "tc-1",
            tool_name: "get_menu",
            arguments: { restaurant_id: "R001" },
          },
        },
        {
          event: "tool_call_completed",
          data: {
            tool_call_id: "tc-1",
            tool_name: "get_menu",
            summary: "Loaded safe dishes.",
            duration_ms: 19,
          },
        },
        {
          event: "catalog_results",
          data: {
            source_tool: "get_menu",
            restaurants: [],
            dishes: [
              {
                id: "D0001",
                restaurant_id: "R001",
                restaurant_name: "Chaat Hub 1",
                cuisine: "South Indian",
                name: "Mysore Masala Dosa",
                veg_type: "veg",
                jain_friendly: false,
                spice_level: 4,
                allergens: [],
                price: 250,
                prep_minutes: 10,
                rating: 4.5,
                estimated_eta_minutes: 22,
              },
            ],
          },
        },
        {
          event: "cart_updated",
          data: {
            cart: {
              cart_id: "cart-1",
              version: 1,
              restaurant: {
                id: "R001",
                name: "Chaat Hub 1",
                city: "Bengaluru",
                cuisine: "South Indian",
                is_open: true,
              },
              items: [],
              item_count: 1,
              subtotal: 250,
              delivery_fee: 40,
              taxes: 13,
              total_amount: 303,
              estimated_eta_minutes: 22,
              restaurant_is_open: true,
              budget_exceeded: false,
            },
          },
        },
        {
          event: "token",
          data: { delta: "Added Mysore Masala Dosa! " },
        },
        {
          event: "done",
          data: {
            conversation_id: "conv-1",
            conversation_title: "Spicy Dosa Picks",
            message: "Added Mysore Masala Dosa!",
            clarification_required: false,
            confirmation_required: true,
            pending_confirmation_id: "CNF-STREAM01",
            requires_high_value_confirmation: false,
            cart: null,
            order: null,
            tool_calls: [],
            recommendations: {
              restaurants: [],
              dishes: [
                {
                  id: "D0001",
                  restaurant_id: "R001",
                  name: "Mysore Masala Dosa",
                  veg_type: "veg",
                  jain_friendly: false,
                  spice_level: 4,
                  allergens: [],
                  price: 250,
                  prep_minutes: 10,
                  rating: 4.5,
                  estimated_eta_minutes: 22,
                },
              ],
            },
            usage: {
              model: "gemini-3.1-flash-lite",
              input_tokens: 100,
              output_tokens: 30,
              total_tokens: 130,
              tool_calls_count: 1,
              latency_ms: 42,
            },
          },
        },
      ];

      for (const evt of events) {
        onEvent(evt);
      }
    });

    await genieActions.sendMessage("Order spicy dosa under 300");

    const genieSnap = genieActions.getSnapshot();
    expect(genieSnap.activeConversationId).toBe("conv-1");
    expect(genieSnap.conversations[0]?.title).toBe("Spicy Dosa Picks");
    expect(genieSnap.streaming).toBe(false);
    expect(genieSnap.messages).toHaveLength(2);
    expect(genieSnap.messages[1].toolCalls[0].status).toBe("completed");
    expect(genieSnap.messages[1].recommendations.dishes[0].id).toBe("D0001");
    expect(cartActions.getSnapshot().cart?.total_amount).toBe(303);
  });
});
