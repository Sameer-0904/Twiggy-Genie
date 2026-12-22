from __future__ import annotations

from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.infrastructure.database.dataset_loader import validate_and_load_dataset
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository

RAW_DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "raw"


async def test_idempotent_upsert_is_duplicate_safe(db_session: AsyncSession) -> None:
    """Running dataset ingestion multiple times must preserve exact counts without duplicates."""
    report = validate_and_load_dataset(RAW_DATA_DIR, source="json", check_parity=True)
    rest_repo = RestaurantRepository(db_session)
    dish_repo = DishRepository(db_session)

    await rest_repo.upsert_many(report.restaurants)
    await dish_repo.upsert_many(report.dishes)
    await db_session.commit()

    assert await rest_repo.count() == 120
    assert await dish_repo.count() == 3000

    # Re-run ingestion with a modified rating on R001 to verify update-in-place without duplicates.
    updated_restaurants = [dict(r) for r in report.restaurants]
    updated_restaurants[0]["name"] = "Chaat Hub 1 Updated"

    await rest_repo.upsert_many(updated_restaurants)
    await dish_repo.upsert_many(report.dishes)
    await db_session.commit()

    assert await rest_repo.count() == 120
    assert await dish_repo.count() == 3000

    row = await rest_repo.get_by_id_with_stats("R001")
    assert row is not None
    assert row.restaurant.name == "Chaat Hub 1 Updated"
    assert row.dish_count == 25


async def test_repeated_dish_names_in_same_restaurant_preserved(
    seeded_session: AsyncSession,
) -> None:
    """Verify dishes with duplicate names in one restaurant (e.g. D0003/D0004) are all stored."""
    dish_repo = DishRepository(seeded_session)
    dishes = await dish_repo.list_for_restaurant("R001", query="Rava Upma")
    exact_matches = [dish for dish in dishes if dish.name == "Rava Upma"]
    assert len(exact_matches) == 2
    assert {dish.id for dish in exact_matches} == {"D0003", "D0004"}
