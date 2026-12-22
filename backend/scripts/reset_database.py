from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import delete

from twiggy.config.settings import get_settings
from twiggy.infrastructure.database.connection import dispose_engine, get_session_factory
from twiggy.infrastructure.database.models import DishModel, RestaurantModel


async def _truncate_catalog() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        await session.execute(delete(DishModel))
        await session.execute(delete(RestaurantModel))
        await session.commit()
    await dispose_engine()


def main() -> int:
    """Guarded CLI helper to clear catalog tables in non-production environments."""
    parser = argparse.ArgumentParser(description="Clear Phase 1 catalog tables.")
    parser.add_argument(
        "--yes-clear-catalog",
        action="store_true",
        help="Required confirmation flag to delete all dishes and restaurants.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.app_env.lower() == "production":
        print("Refusing to reset database while APP_ENV=production.", file=sys.stderr)
        return 1
    if not args.yes_clear_catalog:
        print("Pass --yes-clear-catalog to confirm deleting catalog rows.", file=sys.stderr)
        return 1

    asyncio.run(_truncate_catalog())
    print("Cleared dishes and restaurants tables.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
