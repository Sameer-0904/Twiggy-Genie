# Data Directory — Twiggy Genie

## Overview

This directory holds the official dataset provided for the **Twiggy Genie** platform (`data/raw/`) and any deterministic processed artifacts (`data/processed/`).

> [!IMPORTANT]
> Original files inside `data/raw/` must remain **read-only and unmodified**. Preserve all supplied restaurant IDs (`R001`–`R120`) and dish IDs (`D0001`–`D3000`).

## Supplied Raw Files (`data/raw/`)

Inspected contents currently in `data/raw/`:
- `restaurants.json` / `restaurants.csv` — 120 restaurants across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune (`id`, `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band`).
- `dishes.json` / `dishes.csv` — 3,000 dishes, 25 per restaurant (`id`, `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`). Note: CSV `allergens` are semicolon-separated (`;`).
- `intents.json` — 40 sample evaluation intents with user `profile`, natural-language `text`, and `expect` assertions.
- `README.md` — Official dataset specification and rules.

## Planned Validation & Ingestion Workflow (Phase 1)

Dataset ingestion scripts are intentionally deferred until **Phase 1** (once database models and Alembic migrations are in place):
1. **Validate (`backend/scripts/validate_dataset.py`):** Verify JSON/CSV parity, required fields, unique IDs (`R001`–`R120`, `D0001`–`D3000`), valid enums (`veg`, `egg`, `nonveg`), coordinate ranges, and non-negative prices/prep times.
2. **Seed (`backend/scripts/seed_database.py`):** Idempotently load restaurants and dishes into PostgreSQL without mutating IDs or `data/raw/` files, preserving untrusted `description` text as raw catalog data (sanitized at query/render/prompt boundaries).
3. **Reset (`backend/scripts/reset_database.py`):** Clean local reset helper for reproducible testing.
