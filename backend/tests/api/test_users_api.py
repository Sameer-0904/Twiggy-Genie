from __future__ import annotations

from httpx import AsyncClient


async def test_user_profile_and_address_lifecycle(seeded_client: AsyncClient) -> None:
    """Verify profile preference updates and delivery address management."""
    token_resp = await seeded_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": 450},
    )
    headers = {"Authorization": f"Bearer {token_resp.json()['token']}"}

    update_resp = await seeded_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={
            "full_name": "Priya Verma",
            "diet": "eggetarian",
            "allergens": ["Peanut", "PEANUT", "soy"],
            "city": "pune",
            "default_budget": 750,
        },
    )
    assert update_resp.status_code == 200
    profile = update_resp.json()
    assert profile["full_name"] == "Priya Verma"
    assert profile["diet"] == "eggetarian"
    assert profile["allergens"] == ["peanut", "soy"]
    assert profile["city"] == "Pune"
    assert profile["default_budget"] == 750
    first_addr_id = profile["addresses"][0]["id"]

    # Add a second address marked as default -> previous default must be unset.
    create_addr = await seeded_client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "label": "Office",
            "address_line": "Baner Road, Suite 402",
            "city": "Pune",
            "lat": 18.559,
            "lng": 73.786,
            "is_default": True,
        },
    )
    assert create_addr.status_code == 201
    office_id = create_addr.json()["id"]
    assert create_addr.json()["is_default"] is True

    addresses = (await seeded_client.get("/api/v1/users/me/addresses", headers=headers)).json()
    defaults = [a["id"] for a in addresses if a["is_default"]]
    assert defaults == [office_id]

    # Deleting current default promotes the remaining address cleanly.
    del_resp = await seeded_client.delete(
        f"/api/v1/users/me/addresses/{office_id}",
        headers=headers,
    )
    assert del_resp.status_code == 204
    remaining = (await seeded_client.get("/api/v1/users/me/addresses", headers=headers)).json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == first_addr_id
    assert remaining[0]["is_default"] is True


async def test_eval_token_rejects_invalid_city_or_diet(seeded_client: AsyncClient) -> None:
    """Validate /api/eval/token rejects unsupported cities and diets with 422."""
    bad_city = await seeded_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Atlantis", "budget": 500},
    )
    assert bad_city.status_code == 422

    bad_diet = await seeded_client.post(
        "/api/eval/token",
        json={"diet": "carnivore", "allergens": [], "city": "Bengaluru"},
    )
    assert bad_diet.status_code == 422
