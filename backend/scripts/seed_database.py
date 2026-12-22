from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from twiggy.infrastructure.database.connection import dispose_engine, get_session_factory
from twiggy.infrastructure.database.dataset_loader import (
    DatasetValidationError,
    validate_and_load_dataset,
)
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository

DEFAULT_RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


async def seed_from_raw(raw_dir: Path, source: str = "json") -> dict[str, object]:
    """Validate raw dataset files and idempotently upsert them into PostgreSQL."""
    report = validate_and_load_dataset(
        raw_dir,
        source="json" if source == "json" else "csv",
        check_parity=True,
    )

    session_factory = get_session_factory()
    async with session_factory() as session:
        rest_repo = RestaurantRepository(session)
        dish_repo = DishRepository(session)

        before_rest = await rest_repo.count()
        before_dishes = await dish_repo.count()

        upserted_rest = await rest_repo.upsert_many(report.restaurants)
        upserted_dishes = await dish_repo.upsert_many(report.dishes)
        await session.commit()

        after_rest = await rest_repo.count()
        after_dishes = await dish_repo.count()

    await dispose_engine()
    return {
        "status": "ok",
        "source": source,
        "upserted_restaurants": upserted_rest,
        "upserted_dishes": upserted_dishes,
        "db_counts_before": {"restaurants": before_rest, "dishes": before_dishes},
        "db_counts_after": {"restaurants": after_rest, "dishes": after_dishes},
        "cities": report.cities,
        "cuisines": report.cuisines,
        "open_restaurants": report.open_restaurants,
        "closed_restaurants": report.closed_restaurants,
        "injection_flagged_restaurant_ids": report.injection_flagged_restaurant_ids,
    }


def main() -> int:
    """CLI entrypoint for idempotent dataset seeding."""
    parser = argparse.ArgumentParser(description="Idempotently seed restaurants and dishes.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--source", choices=["json", "csv"], default="json")
    args = parser.parse_args()

    try:
        summary = asyncio.run(seed_from_raw(args.raw_dir, source=args.source))
    except DatasetValidationError as exc:
        print(json.dumps({"status": "error", "errors": exc.errors}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
