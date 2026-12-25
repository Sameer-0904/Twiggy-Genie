from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.agent.nodes.clarify_request import clarify_request
from twiggy.agent.nodes.extract_constraints import extract_constraints
from twiggy.agent.nodes.understand_intent import understand_intent
from twiggy.application.services.contextual_service import (
    build_past_order_memory_summary,
    resolve_meal_window,
)
from twiggy.domain.enums.food import DietaryPreference, VegType
from twiggy.domain.enums.order import OrderStatus
from twiggy.infrastructure.database.models import (
    DishModel,
    OrderItemModel,
    OrderModel,
    RestaurantModel,
    UserModel,
)


@pytest.mark.asyncio
async def test_hinglish_constraints_approval_and_hedging_guardrails() -> None:
    base_state: dict[str, object] = {
        "messages": [],
        "user_profile": {"city": "Bengaluru", "diet": "veg", "allergens": []},
        "user_message": "kuch teekha aur jain ₹300 ke andar chahiye 25 min me bina moongfali",
        "extracted_constraints": {},
        "pending_confirmation_id": None,
        "pending_requires_high_value": False,
        "high_value_prompt_shown": False,
        "active_cart": None,
    }
    intent_res = await understand_intent(base_state)  # type: ignore[arg-type]
    assert intent_res["intent"] == "discover_or_order"
    assert intent_res["needs_clarification"] is False

    ext_res = await extract_constraints(base_state)  # type: ignore[arg-type]
    constraints = ext_res["extracted_constraints"]
    assert constraints["language_hint"] == "hinglish"
    assert constraints["max_total"] == 300
    assert constraints["max_eta_minutes"] == 25
    assert constraints["jain_only"] is True
    assert constraints["spice_preference"] == "spicy"
    assert "peanut" in constraints["excluded_allergens"]

    vague_state = {
        **base_state,
        "user_message": "kuch accha batao",
        "extracted_constraints": {},
    }
    vague_intent = await understand_intent(vague_state)  # type: ignore[arg-type]
    assert vague_intent["needs_clarification"] is True
    clarify_out = await clarify_request(
        {
            **vague_state,
            "intent": "ambiguous",
            "extracted_constraints": {"language_hint": "hinglish"},
        },  # type: ignore[arg-type]
        {"configurable": {}},
    )
    assert "khane" in clarify_out["final_response"].lower()

    # Specific Hinglish dish request ("Dabeli add kardo") even <=4 words must NOT be blocked
    # by clarification on Turn 1 or Turn 2+.
    dabeli_state = {
        **base_state,
        "user_message": "Dabeli add kardo",
        "extracted_constraints": {"cuisine": "Chinese", "language_hint": "hinglish"},
    }
    dabeli_intent = await understand_intent(dabeli_state)  # type: ignore[arg-type]
    assert dabeli_intent["intent"] == "discover_or_order"
    assert dabeli_intent["needs_clarification"] is False

    dabeli_constraints = await extract_constraints(dabeli_state)  # type: ignore[arg-type]
    assert dabeli_constraints["extracted_constraints"].get("language_hint") == "hinglish"
    assert "cuisine" not in dabeli_constraints["extracted_constraints"]

    # Regional/unlisted short dish names must flow to Gemini/MCP rather than looping clarify.
    regional_intent = await understand_intent(
        {**base_state, "user_message": "Litti Chokha"}  # type: ignore[arg-type]
    )
    assert regional_intent["needs_clarification"] is False

    greeting_intent = await understand_intent(
        {**base_state, "user_message": "hi"}  # type: ignore[arg-type]
    )
    assert greeting_intent["needs_clarification"] is True

    # Language hint must follow the CURRENT turn strictly (English after Hinglish resets cleanly).
    eng_after_hinglish = await extract_constraints(
        {
            **base_state,
            "user_message": "Show me spicy veg food near me under ₹300",
            "extracted_constraints": {"language_hint": "hinglish"},
        }  # type: ignore[arg-type]
    )
    assert eng_after_hinglish["extracted_constraints"]["language_hint"] == "english"

    hinglish_turn = await extract_constraints(
        {
            **base_state,
            "user_message": "bhai kuch spicy paneer dikhao",
            "extracted_constraints": {"language_hint": "english"},
        }  # type: ignore[arg-type]
    )
    assert hinglish_turn["extracted_constraints"]["language_hint"] == "hinglish"

    confirm_state = {
        **base_state,
        "pending_confirmation_id": "CNF-TEST-1234",
        "user_message": "haan order kar do",
    }
    ok_confirm = await understand_intent(confirm_state)  # type: ignore[arg-type]
    assert ok_confirm["user_explicitly_approved"] is True

    hedge_state = {
        **base_state,
        "pending_confirmation_id": "CNF-TEST-1234",
        "user_message": "haan agar 5 min me aaye shayad",
    }
    blocked_confirm = await understand_intent(hedge_state)  # type: ignore[arg-type]
    assert blocked_confirm["user_explicitly_approved"] is False


@pytest.mark.asyncio
async def test_meal_windows_and_g2_past_order_memory_respects_allergens(
    seeded_session: AsyncSession,
) -> None:
    db_session = seeded_session
    assert resolve_meal_window(8)[0] == "Breakfast"
    assert resolve_meal_window(13)[0] == "Lunch"
    assert resolve_meal_window(16)[0] == "Evening Chai & Snacks"
    assert resolve_meal_window(20)[0] == "Dinner"
    assert resolve_meal_window(1)[0] == "Late Night"

    user = UserModel(
        id=uuid4(),
        email=f"g2-test-{uuid4().hex[:6]}@example.com",
        full_name="Sameer",
        auth_provider="eval",
        diet=DietaryPreference.VEG,
        allergens=[],
        city="Bengaluru",
        default_budget=600,
    )
    db_session.add(user)
    await db_session.flush()

    safe_dish = (
        await db_session.execute(
            select(DishModel)
            .join(RestaurantModel, DishModel.restaurant_id == RestaurantModel.id)
            .where(
                RestaurantModel.is_open.is_(True),
                DishModel.veg_type == VegType.VEG,
            )
            .limit(1)
        )
    ).scalar_one()

    order = OrderModel(
        id=f"ORD-G2-{uuid4().hex[:8].upper()}",
        user_id=user.id,
        restaurant_id=safe_dish.restaurant_id,
        status=OrderStatus.DELIVERED,
        delivery_address="Indiranagar",
        delivery_city="Bengaluru",
        subtotal=safe_dish.price,
        delivery_fee=0,
        taxes=10,
        total_amount=safe_dish.price + 10,
        estimated_eta_minutes=30,
        placed_at=datetime.now(UTC),
    )
    db_session.add(order)
    await db_session.flush()
    db_session.add(
        OrderItemModel(
            order_id=order.id,
            dish_id=safe_dish.id,
            dish_name_snapshot=safe_dish.name,
            veg_type_snapshot=safe_dish.veg_type,
            unit_price_snapshot=safe_dish.price,
            quantity=2,
            line_total=safe_dish.price * 2,
        )
    )
    await db_session.commit()

    summary, usuals = await build_past_order_memory_summary(db_session, user)
    assert usuals
    assert usuals[0].dish_id == safe_dish.id
    assert safe_dish.name in summary

    # Tightening user's diet to strict Jain excludes non-Jain past items safely.
    if not safe_dish.jain_friendly:
        user.diet = DietaryPreference.JAIN
        await db_session.commit()
        summary_after, usuals_after = await build_past_order_memory_summary(db_session, user)
        assert usuals_after == []
        assert summary_after == ""


@pytest.mark.asyncio
async def test_group_cart_and_contextual_apis_enforce_owner_and_host_safety(
    seeded_session: AsyncSession,
    mcp_app: FastAPI,
) -> None:
    db_session = seeded_session
    open_rest = (
        await db_session.execute(
            select(RestaurantModel).where(RestaurantModel.is_open.is_(True)).limit(1)
        )
    ).scalar_one()
    other_rest = (
        await db_session.execute(
            select(RestaurantModel)
            .where(RestaurantModel.is_open.is_(True), RestaurantModel.id != open_rest.id)
            .limit(1)
        )
    ).scalar_one()

    veg_dishes = list(
        (
            await db_session.execute(
                select(DishModel)
                .where(DishModel.restaurant_id == open_rest.id, DishModel.veg_type == VegType.VEG)
                .limit(2)
            )
        ).scalars().all()
    )
    assert len(veg_dishes) >= 2
    veg_dish = veg_dishes[0]
    veg_dish_2 = veg_dishes[1]
    nonveg_dish = (
        await db_session.execute(
            select(DishModel).where(DishModel.veg_type == VegType.NONVEG).limit(1)
        )
    ).scalar_one()
    other_dish = (
        await db_session.execute(
            select(DishModel)
            .where(DishModel.restaurant_id == other_rest.id, DishModel.veg_type == VegType.VEG)
            .limit(1)
        )
    ).scalar_one()

    transport = ASGITransport(app=mcp_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        tok_host = (
            await client.post(
                "/api/eval/token",
                json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1200},
            )
        ).json()["token"]
        tok_other = (
            await client.post(
                "/api/eval/token",
                json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1200},
            )
        ).json()["token"]

        ctx_resp = await client.get(
            "/api/v1/recommendations/contextual?client_hour=20&include_weather=false",
            headers={"Authorization": f"Bearer {tok_host}"},
        )
        assert ctx_resp.status_code == 200
        ctx_body = ctx_resp.json()
        assert ctx_body["meal_window"] == "Dinner"
        assert ctx_body["weather"] is None
        assert len(ctx_body["time_prompts"]) >= 1

        # Seed host's existing cart item before creating Group Link (no restaurant_id required).
        seed_resp = await client.post(
            "/api/v1/carts/items",
            json={"dish_id": veg_dish_2.id, "quantity": 1},
            headers={"Authorization": f"Bearer {tok_host}"},
        )
        assert seed_resp.status_code == 200

        create_resp = await client.post(
            "/api/v1/group-carts",
            json={"title": "Friday Dinner"},
            headers={"Authorization": f"Bearer {tok_host}"},
        )
        assert create_resp.status_code == 201
        created_group = create_resp.json()
        share_code = created_group["share_code"]
        # Host's pre-existing dish must already be seeded in the shared group basket.
        assert created_group["restaurant"]["id"] == open_rest.id
        assert created_group["item_count"] == 1
        assert created_group["items"][0]["dish_id"] == veg_dish_2.id

        # Friend adds a host-safe veg dish without logging in.
        friend_add = await client.post(
            f"/api/v1/group-carts/{share_code}/items",
            json={"dish_id": veg_dish.id, "participant_name": "Aarav", "quantity": 2},
        )
        assert friend_add.status_code == 200
        assert friend_add.json()["item_count"] == 3
        assert friend_add.json()["participant_count"] == 2

        # Friend cannot sneak non-veg into veg host's shared order.
        if nonveg_dish.restaurant_id == open_rest.id:
            bad_diet = await client.post(
                f"/api/v1/group-carts/{share_code}/items",
                json={"dish_id": nonveg_dish.id, "participant_name": "Riya", "quantity": 1},
            )
            assert bad_diet.status_code == 409

        # Friend cannot mix a second restaurant into the locked group cart.
        bad_rest = await client.post(
            f"/api/v1/group-carts/{share_code}/items",
            json={"dish_id": other_dish.id, "participant_name": "Riya", "quantity": 1},
        )
        assert bad_rest.status_code == 409

        # Non-owner cannot lock & sync the group cart into their own checkout cart.
        unauth_sync = await client.post(
            f"/api/v1/group-carts/{share_code}/sync-to-cart",
            headers={"Authorization": f"Bearer {tok_other}"},
        )
        assert unauth_sync.status_code == 403

        # Second friend adds a dish sharing veg_dish_2 with the host + repeats veg_dish.
        friend_2_add_same = await client.post(
            f"/api/v1/group-carts/{share_code}/items",
            json={"dish_id": veg_dish.id, "participant_name": "Priya", "quantity": 1},
            headers={"Authorization": f"Bearer {tok_other}"},
        )
        assert friend_2_add_same.status_code == 200
        assert friend_2_add_same.json()["item_count"] == 4
        assert friend_2_add_same.json()["participant_count"] == 3

        # Authenticated host loads ALL shared group items (host + friends) + contributors.
        host_sync = await client.post(
            f"/api/v1/group-carts/{share_code}/sync-to-cart",
            headers={"Authorization": f"Bearer {tok_host}"},
        )
        assert host_sync.status_code == 200
        synced_body = host_sync.json()
        assert synced_body["item_count"] == 4
        synced_by_dish = {entry["dish_id"]: entry for entry in synced_body["items"]}
        assert set(synced_by_dish) == {veg_dish.id, veg_dish_2.id}
        assert synced_by_dish[veg_dish.id]["quantity"] == 3
        assert synced_by_dish[veg_dish.id]["contributors"] == ["Aarav (2×)", "Priya (1×)"]
        assert synced_by_dish[veg_dish_2.id]["quantity"] == 1
        assert len(synced_by_dish[veg_dish_2.id]["contributors"]) == 1

        # GET /carts/current preserves contributor badges across reloads until cart is cleared.
        refetched_cart = await client.get(
            "/api/v1/carts/current",
            headers={"Authorization": f"Bearer {tok_host}"},
        )
        assert refetched_cart.status_code == 200
        assert refetched_cart.json()["items"][0]["contributors"]

        view_after = await client.get(f"/api/v1/group-carts/{share_code}")
        assert view_after.status_code == 200
        assert view_after.json()["status"] == "LOCKED"

        # Clearing cart archives the locked group session cleanly.
        assert (
            await client.delete("/api/v1/carts", headers={"Authorization": f"Bearer {tok_host}"})
        ).status_code == 200
        view_closed = await client.get(f"/api/v1/group-carts/{share_code}")
        assert view_closed.json()["status"] == "CLOSED"
