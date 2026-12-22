from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession


async def upsert_by_id(
    session: AsyncSession,
    model: type[Any],
    records: Sequence[dict[str, Any]],
    update_columns: Sequence[str],
    *,
    chunk_size: int = 200,
) -> int:
    """Idempotently upsert records keyed by `id` across PostgreSQL and SQLite."""
    if not records:
        return 0

    dialect = session.bind.dialect.name if session.bind is not None else "postgresql"
    total = 0

    for start in range(0, len(records), chunk_size):
        batch = list(records[start : start + chunk_size])
        if dialect == "sqlite":
            sqlite_stmt = sqlite_insert(model).values(batch)
            sqlite_stmt = sqlite_stmt.on_conflict_do_update(
                index_elements=["id"],
                set_={col: getattr(sqlite_stmt.excluded, col) for col in update_columns},
            )
            await session.execute(sqlite_stmt)
        else:
            pg_stmt = pg_insert(model).values(batch)
            pg_stmt = pg_stmt.on_conflict_do_update(
                index_elements=["id"],
                set_={col: getattr(pg_stmt.excluded, col) for col in update_columns},
            )
            await session.execute(pg_stmt)
        total += len(batch)

    return total
