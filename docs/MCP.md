# Twiggy Genie MCP Server (`/mcp`)

Twiggy Genie exposes a single remote **Streamable HTTP** Model Context Protocol (MCP) server using the official `mcp` Python SDK (`v2.4.0`, `MCPServer`). Every tool delegates directly to shared Commerce API application services and deterministic guardrails — the LLM and MCP layer never access PostgreSQL directly.

---

## Endpoint & Authentication

- **Endpoint:** `POST /mcp` (and Streamable HTTP session endpoints at `/mcp`)
- **Authentication:** `Authorization: Bearer <token>` header required on every request (`401 Unauthorized` if missing, expired, malformed, or non-Google OAuth).

### Obtaining a Bearer Token

1. **Automated Evaluation / Testing (`POST /api/eval/token`):**
   ```bash
   curl -X POST http://localhost:8000/api/eval/token \
     -H "Content-Type: application/json" \
     -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
   ```
   Returns `{"token": "<jwt>"}` bound to a fresh isolated evaluation user.

2. **Human Users:** Sign in via Supabase Google OAuth (`GET /api/v1/auth/google/url`) and supply the Supabase JWT Bearer token.

---

## Connecting Real MCP Clients

### MCP Inspector
```bash
npx @modelcontextprotocol/inspector http://localhost:8000/mcp \
  --header "Authorization: Bearer <YOUR_BEARER_TOKEN>"
```

### Claude Desktop / Cursor (Remote HTTP MCP Configuration)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_BEARER_TOKEN>"
      }
    }
  }
}
```

---

## Available MCP Tools (8)

1. **`search_restaurants`**
   - *Inputs:* `city?`, `cuisine?`, `query?`, `veg_only?`, `jain_only?`, `max_dish_price?`, `min_rating?`, `max_eta_minutes?`, `open_only=true`, `sort_by="rating"|"eta"|"price_band"`, `limit=10`
   - *Behavior:* Defaults `city`, `veg_only`, and `jain_only` from the authenticated user's profile; sanitizes catalog descriptions against prompt injections.

2. **`get_menu`**
   - *Inputs:* `restaurant_id`, `max_price?`, `min_spice?`, `max_spice?`, `query?`, `max_eta_minutes?`, `include_incompatible=false`
   - *Behavior:* Filters out or annotates dishes violating the user's diet or declared allergens (conservatively blocking missing/unknown allergen metadata) and calculates per-dish `estimated_eta_minutes`.

3. **`add_to_cart`**
   - *Inputs:* `dish_id`, `quantity=1` (`1..20`), `replace_restaurant_cart=false`
   - *Behavior:* Deterministically blocks closed restaurants, diet/Jain mismatches, allergen conflicts, and cross-restaurant additions unless `replace_restaurant_cart=true`.

4. **`view_cart`**
   - *Inputs:* *(none)*
   - *Behavior:* Returns current cart items, server-computed `subtotal`, `delivery_fee`, `taxes`, `total_amount`, `cart_version`, `estimated_eta_minutes`, and `requires_high_value_confirmation`.

5. **`preview_order`**
   - *Inputs:* `address_id?`, `delivery_address?`, `delivery_city?`, `notes?`
   - *Behavior:* Re-validates availability, diet, allergens, pricing, and ETA; mints an expiring (`CONFIRMATION_TTL_SECONDS`) single-use `confirmation_id` (`CNF-...`) bound to `(user_id, cart_id, cart_version, total_amount)`.

6. **`place_order`**
   - *Inputs:* `confirmation_id`, `high_value_confirmed=false`, `idempotency_key?`
   - *Behavior:* Atomically (`FOR UPDATE` + CAS `consumed_at IS NULL`) verifies ownership, expiry, single-use status, unchanged `cart_version`, restaurant `is_open`, live prices, diet/allergens, and `high_value_confirmed=true` when `total_amount > ₹2,000`.

7. **`track_order`**
   - *Inputs:* `order_id?` (defaults to user's latest order when omitted)
   - *Behavior:* Returns live lifecycle status (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` or `CANCELLED`), `can_cancel`, and timeline events.

8. **`cancel_order`**
   - *Inputs:* `order_id`, `reason?`
   - *Behavior:* Cancels an owned order only while `PLACED` or `ACCEPTED` (`409` / tool error once `PREPARING` or later).
