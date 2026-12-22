from __future__ import annotations

from httpx import AsyncClient


async def test_list_restaurants_pagination_and_city_filter(seeded_client: AsyncClient) -> None:
    """Verify paginated restaurant listing and city/open filters."""
    all_resp = await seeded_client.get("/api/v1/restaurants", params={"page_size": 10})
    assert all_resp.status_code == 200
    all_body = all_resp.json()
    assert all_body["pagination"]["total"] == 120
    assert all_body["pagination"]["total_pages"] == 12
    assert len(all_body["items"]) == 10

    blr_resp = await seeded_client.get(
        "/api/v1/restaurants",
        params={"city": "Bengaluru", "open_only": True, "page_size": 50},
    )
    assert blr_resp.status_code == 200
    blr_body = blr_resp.json()
    assert blr_body["pagination"]["total"] > 0
    assert all(item["city"] == "Bengaluru" for item in blr_body["items"])
    assert all(item["is_open"] is True for item in blr_body["items"])


async def test_list_restaurants_diet_budget_and_eta_filters(seeded_client: AsyncClient) -> None:
    """Verify veg/jain availability, dish price budget, ETA filtering, and sorting."""
    resp = await seeded_client.get(
        "/api/v1/restaurants",
        params={
            "city": "Bengaluru",
            "veg_only": True,
            "jain_only": True,
            "max_dish_price": 300,
            "max_eta_minutes": 35,
            "open_only": True,
            "sort_by": "eta",
        },
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) > 0
    etas = [item["estimated_min_eta_minutes"] for item in items]
    assert all(eta is not None and eta <= 35 for eta in etas)
    assert etas == sorted(etas)
    assert all(item["veg_dish_count"] > 0 and item["jain_dish_count"] > 0 for item in items)


async def test_get_restaurant_detail_and_not_found(seeded_client: AsyncClient) -> None:
    """Verify single restaurant retrieval and uniform 404 error response."""
    ok_resp = await seeded_client.get("/api/v1/restaurants/R001")
    assert ok_resp.status_code == 200
    detail = ok_resp.json()
    assert detail["id"] == "R001"
    assert detail["name"] == "Chaat Hub 1"
    assert detail["dish_count"] == 25
    assert detail["city_centroid_fallback_used"] is True

    missing_resp = await seeded_client.get("/api/v1/restaurants/R999")
    assert missing_resp.status_code == 404
    err = missing_resp.json()["error"]
    assert err["code"] == "RESTAURANT_NOT_FOUND"


async def test_get_restaurant_menu_filters(seeded_client: AsyncClient) -> None:
    """Verify menu filtering for veg, Jain, spice level, allergens, budget, and ETA."""
    menu_resp = await seeded_client.get(
        "/api/v1/restaurants/R001/menu",
        params={
            "veg_type": "veg",
            "max_spice": 3,
            "exclude_allergens": "peanut,tree_nut",
            "max_price": 400,
        },
    )
    assert menu_resp.status_code == 200
    body = menu_resp.json()
    assert body["restaurant"]["id"] == "R001"
    assert body["total_items"] == len(body["items"])
    assert body["total_items"] > 0
    for dish in body["items"]:
        assert dish["veg_type"] == "veg"
        assert dish["spice_level"] <= 3
        assert dish["price"] <= 400
        assert "peanut" not in dish["allergens"]
        assert "tree_nut" not in dish["allergens"]
        assert dish["estimated_eta_minutes"] is not None

    jain_resp = await seeded_client.get(
        "/api/v1/restaurants/R001/menu",
        params={"jain_only": True},
    )
    assert jain_resp.status_code == 200
    for dish in jain_resp.json()["items"]:
        assert dish["jain_friendly"] is True
        assert dish["veg_type"] == "veg"


async def test_invalid_query_parameters_return_422(seeded_client: AsyncClient) -> None:
    """Verify invalid filter combinations return structured 422 error responses."""
    half_coords = await seeded_client.get("/api/v1/restaurants", params={"lat": 12.97})
    assert half_coords.status_code == 422
    assert half_coords.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_spice = await seeded_client.get(
        "/api/v1/restaurants/R001/menu",
        params={"min_spice": 4, "max_spice": 1},
    )
    assert bad_spice.status_code == 422
    assert bad_spice.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_page = await seeded_client.get("/api/v1/restaurants", params={"page": 0})
    assert bad_page.status_code == 422
    assert bad_page.json()["error"]["code"] == "VALIDATION_ERROR"
