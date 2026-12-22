from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.infrastructure.database.models import DishModel


async def _eval_headers(client: AsyncClient, *, city: str = "Bengaluru") -> dict[str, str]:
    resp = await client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": city, "budget": 1000},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


async def test_cart_operations_pricing_and_restaurant_rules(
    seeded_client: AsyncClient,
    seeded_session: AsyncSession,
) -> None:
    """Verify add, update, remove, clear, server-side pricing, closed and conflict checks."""
    headers = await _eval_headers(seeded_client)

    # D0001 belongs to R001 (open), price 343.
    add1 = await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert add1.status_code == 200
    c1 = add1.json()
    assert c1["subtotal"] == 343
    assert c1["delivery_fee"] in (20, 30)
    assert c1["taxes"] == round(343 * 0.05)
    assert c1["total_amount"] == c1["subtotal"] + c1["delivery_fee"] + c1["taxes"]
    item_id = c1["items"][0]["id"]

    # Adding same dish increments quantity; > 500 waives delivery fee.
    add2 = await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert add2.status_code == 200
    c2 = add2.json()
    assert c2["items"][0]["quantity"] == 2
    assert c2["subtotal"] == 686
    assert c2["delivery_fee"] == 0
    assert c2["version"] > c1["version"]

    # Adding dish from a different open restaurant (R002 -> D0026) conflicts unless replace=True.
    conflict = await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers,
        json={"dish_id": "D0026", "quantity": 1},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "RESTAURANT_CONFLICT"

    replaced = await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers,
        json={"dish_id": "D0026", "quantity": 2, "replace_restaurant_cart": True},
    )
    assert replaced.status_code == 200
    assert replaced.json()["restaurant"]["id"] == "R002"
    new_item_id = replaced.json()["items"][0]["id"]
    assert new_item_id != item_id

    # Closed restaurant R013 dish must be rejected.
    closed_dish = (
        await seeded_session.execute(select(DishModel).where(DishModel.restaurant_id == "R013"))
    ).scalars().first()
    assert closed_dish is not None
    closed_resp = await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers,
        json={"dish_id": closed_dish.id, "quantity": 1, "replace_restaurant_cart": True},
    )
    assert closed_resp.status_code == 409
    assert closed_resp.json()["error"]["code"] == "RESTAURANT_CLOSED"

    # Setting quantity to 0 removes item and clears active restaurant.
    zero_resp = await seeded_client.patch(
        f"/api/v1/carts/items/{new_item_id}",
        headers=headers,
        json={"quantity": 0},
    )
    assert zero_resp.status_code == 200
    assert zero_resp.json()["items"] == []
    assert zero_resp.json()["restaurant"] is None

    # Clear empty cart remains idempotent.
    clear_resp = await seeded_client.delete("/api/v1/carts", headers=headers)
    assert clear_resp.status_code == 200
    assert clear_resp.json()["total_amount"] == 0


async def test_order_creation_idempotency_snapshot_and_cancellation(
    seeded_client: AsyncClient,
    seeded_session: AsyncSession,
) -> None:
    """Verify atomic order placement, idempotency, price snapshots, and cancellation."""
    headers = await _eval_headers(seeded_client)

    # Empty cart checkout must fail with 409 EMPTY_CART.
    empty_order = await seeded_client.post("/api/v1/orders", headers=headers, json={})
    assert empty_order.status_code == 409
    assert empty_order.json()["error"]["code"] == "EMPTY_CART"

    await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers,
        json={"dish_id": "D0001", "quantity": 2},
    )

    # Duplicate submission with identical idempotency_key must create only ONE order.
    first = await seeded_client.post(
        "/api/v1/orders",
        headers={**headers, "Idempotency-Key": "checkout-abc-123"},
        json={"notes": "Ring doorbell"},
    )
    assert first.status_code == 201
    order_body = first.json()
    order_id = order_body["id"]
    assert order_body["status"] == "PLACED"
    assert order_body["subtotal"] == 686
    assert order_body["items"][0]["unit_price"] == 343

    replay = await seeded_client.post(
        "/api/v1/orders",
        headers={**headers, "Idempotency-Key": "checkout-abc-123"},
        json={"notes": "Ring doorbell"},
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == order_id

    # Cart is now empty after order creation.
    cart_after = await seeded_client.get("/api/v1/carts/current", headers=headers)
    assert cart_after.json()["items"] == []

    # Mutating catalog dish price must NOT alter existing order item price snapshot.
    d1 = await seeded_session.get(DishModel, "D0001")
    assert d1 is not None
    d1.price = 999
    await seeded_session.commit()

    fetched = await seeded_client.get(f"/api/v1/orders/{order_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["items"][0]["unit_price"] == 343
    assert fetched.json()["subtotal"] == 686

    # Order history shows exactly 1 order.
    history = await seeded_client.get("/api/v1/orders", headers=headers)
    assert history.status_code == 200
    assert history.json()["pagination"]["total"] == 1

    # Cancel while PLACED succeeds.
    cancel_resp = await seeded_client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=headers,
        json={"reason": "Changed my mind"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"
    assert cancel_resp.json()["can_cancel"] is False
    assert cancel_resp.json()["cancellation_reason"] == "Changed my mind"
