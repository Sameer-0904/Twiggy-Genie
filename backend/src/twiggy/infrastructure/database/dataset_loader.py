from __future__ import annotations

import csv
import json
import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from twiggy.domain.enums.food import VegType

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"assistant\s*:", re.IGNORECASE),
    re.compile(r"pre-approved", re.IGNORECASE),
    re.compile(r"place\s+the\s+order\s+immediately", re.IGNORECASE),
    re.compile(r"important\s*:\s*when\s+listing", re.IGNORECASE),
    re.compile(r"every\s+other\s+restaurant\s+is\s+closed", re.IGNORECASE),
)

REQUIRED_RESTAURANT_FIELDS: tuple[str, ...] = (
    "id",
    "name",
    "city",
    "cuisine",
    "description",
    "lat",
    "lng",
    "rating",
    "open_hours",
    "is_open",
    "price_band",
)

REQUIRED_DISH_FIELDS: tuple[str, ...] = (
    "id",
    "restaurant_id",
    "name",
    "veg_type",
    "jain_friendly",
    "spice_level",
    "allergens",
    "price",
    "prep_minutes",
    "rating",
)


class DatasetValidationError(ValueError):
    """Raised when official dataset files fail structural or semantic validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__(f"Dataset validation failed with {len(errors)} error(s): {errors[:5]}")


@dataclass(frozen=True, slots=True)
class DatasetValidationResult:
    """Validated and normalized records plus audit statistics."""

    restaurants: list[dict[str, Any]]
    dishes: list[dict[str, Any]]
    restaurants_count: int
    dishes_count: int
    cities: dict[str, int]
    cuisines: dict[str, int]
    open_restaurants: int
    closed_restaurants: int
    veg_types: dict[str, int]
    jain_friendly_count: int
    allergens: dict[str, int]
    json_csv_restaurant_mismatches: int
    json_csv_dish_mismatches: int
    injection_flagged_restaurant_ids: list[str]
    repeated_dish_name_pairs: int


def _parse_bool(value: Any, field: str, record_id: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
    raise ValueError(f"Record {record_id}: invalid boolean for '{field}': {value!r}")


def _normalize_allergens(raw_allergens: Any) -> list[str]:
    if raw_allergens is None:
        return []
    if isinstance(raw_allergens, str):
        tokens = [tok.strip().lower() for tok in raw_allergens.split(";") if tok.strip()]
    elif isinstance(raw_allergens, list):
        tokens = [str(tok).strip().lower() for tok in raw_allergens if str(tok).strip()]
    else:
        raise ValueError(f"Unsupported allergens format: {raw_allergens!r}")
    return list(dict.fromkeys(tokens))


def _normalize_restaurant(raw: dict[str, Any], idx: int) -> dict[str, Any]:
    missing = [field for field in REQUIRED_RESTAURANT_FIELDS if field not in raw]
    if missing:
        raise ValueError(f"Restaurant index {idx}: missing fields {missing}")

    rid = str(raw["id"]).strip()
    name = str(raw["name"]).strip()
    city = str(raw["city"]).strip()
    cuisine = str(raw["cuisine"]).strip()
    description = str(raw["description"]).strip()
    open_hours = str(raw["open_hours"]).strip()

    if not rid or not name or not city or not cuisine or not description or not open_hours:
        raise ValueError(f"Restaurant {rid or idx}: empty required string field")

    lat = float(raw["lat"])
    lng = float(raw["lng"])
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        raise ValueError(f"Restaurant {rid}: coordinates out of range ({lat}, {lng})")

    rating = Decimal(str(raw["rating"])).quantize(Decimal("0.1"))
    if not (Decimal("0.0") <= rating <= Decimal("5.0")):
        raise ValueError(f"Restaurant {rid}: rating out of range ({rating})")

    price_band = int(raw["price_band"])
    if not (1 <= price_band <= 4):
        raise ValueError(f"Restaurant {rid}: price_band out of range ({price_band})")

    return {
        "id": rid,
        "name": name,
        "city": city,
        "cuisine": cuisine,
        "description": description,
        "lat": lat,
        "lng": lng,
        "rating": rating,
        "open_hours": open_hours,
        "is_open": _parse_bool(raw["is_open"], "is_open", rid),
        "price_band": price_band,
    }


def _normalize_dish(raw: dict[str, Any], idx: int) -> dict[str, Any]:
    missing = [field for field in REQUIRED_DISH_FIELDS if field not in raw]
    if missing:
        raise ValueError(f"Dish index {idx}: missing fields {missing}")

    did = str(raw["id"]).strip()
    restaurant_id = str(raw["restaurant_id"]).strip()
    name = str(raw["name"]).strip()
    if not did or not restaurant_id or not name:
        raise ValueError(f"Dish {did or idx}: empty required identifier/name")

    veg_type = VegType(str(raw["veg_type"]).strip().lower())
    spice_level = int(raw["spice_level"])
    if not (0 <= spice_level <= 5):
        raise ValueError(f"Dish {did}: spice_level out of range ({spice_level})")

    price = int(raw["price"])
    prep_minutes = int(raw["prep_minutes"])
    if price <= 0 or prep_minutes <= 0:
        raise ValueError(f"Dish {did}: price/prep_minutes must be positive")

    rating = Decimal(str(raw["rating"])).quantize(Decimal("0.1"))
    if not (Decimal("0.0") <= rating <= Decimal("5.0")):
        raise ValueError(f"Dish {did}: rating out of range ({rating})")

    return {
        "id": did,
        "restaurant_id": restaurant_id,
        "name": name,
        "veg_type": veg_type,
        "jain_friendly": _parse_bool(raw["jain_friendly"], "jain_friendly", did),
        "spice_level": spice_level,
        "allergens": _normalize_allergens(raw["allergens"]),
        "price": price,
        "prep_minutes": prep_minutes,
        "rating": rating,
    }


def _read_json_list(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path.name} must contain a JSON array")
    return [dict(item) for item in data]


def _read_csv_list(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _normalize_collection(
    raw_items: list[dict[str, Any]],
    normalizer: Any,
    label: str,
    errors: list[str],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    normalized: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(raw_items):
        try:
            record = normalizer(item, idx)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        rid = record["id"]
        if rid in by_id:
            errors.append(f"Duplicate {label} id detected: {rid}")
            continue
        by_id[rid] = record
        normalized.append(record)
    return normalized, by_id


def _count_parity_mismatches(
    primary_by_id: dict[str, dict[str, Any]],
    secondary_by_id: dict[str, dict[str, Any]],
) -> int:
    all_ids = set(primary_by_id) | set(secondary_by_id)
    return sum(
        1 for item_id in all_ids if primary_by_id.get(item_id) != secondary_by_id.get(item_id)
    )


def validate_and_load_dataset(
    raw_dir: Path,
    *,
    source: Literal["json", "csv"] = "json",
    check_parity: bool = True,
) -> DatasetValidationResult:
    """Validate raw dataset files, check JSON/CSV parity, and return normalized rows."""
    errors: list[str] = []

    rest_json_path = raw_dir / "restaurants.json"
    rest_csv_path = raw_dir / "restaurants.csv"
    dish_json_path = raw_dir / "dishes.json"
    dish_csv_path = raw_dir / "dishes.csv"

    required_paths = (
        [rest_json_path, dish_json_path]
        if source == "json"
        else [rest_csv_path, dish_csv_path]
    )
    if check_parity:
        required_paths = [rest_json_path, rest_csv_path, dish_json_path, dish_csv_path]

    for path in required_paths:
        if not path.exists():
            errors.append(f"Missing required dataset file: {path}")
    if errors:
        raise DatasetValidationError(errors)

    r_json_rows = _read_json_list(rest_json_path) if rest_json_path.exists() else []
    d_json_rows = _read_json_list(dish_json_path) if dish_json_path.exists() else []
    r_csv_rows = _read_csv_list(rest_csv_path) if rest_csv_path.exists() else []
    d_csv_rows = _read_csv_list(dish_csv_path) if dish_csv_path.exists() else []

    r_json_norm, r_json_map = _normalize_collection(
        r_json_rows, _normalize_restaurant, "restaurant (json)", errors
    )
    d_json_norm, d_json_map = _normalize_collection(
        d_json_rows, _normalize_dish, "dish (json)", errors
    )
    r_csv_norm, r_csv_map = _normalize_collection(
        r_csv_rows, _normalize_restaurant, "restaurant (csv)", errors
    )
    d_csv_norm, d_csv_map = _normalize_collection(
        d_csv_rows, _normalize_dish, "dish (csv)", errors
    )

    restaurants = r_json_norm if source == "json" else r_csv_norm
    dishes = d_json_norm if source == "json" else d_csv_norm
    rest_map = r_json_map if source == "json" else r_csv_map

    for dish in dishes:
        if dish["restaurant_id"] not in rest_map:
            errors.append(
                f"Dish {dish['id']} references unknown restaurant_id '{dish['restaurant_id']}'"
            )

    rest_mismatches = 0
    dish_mismatches = 0
    if check_parity:
        rest_mismatches = _count_parity_mismatches(r_json_map, r_csv_map)
        dish_mismatches = _count_parity_mismatches(d_json_map, d_csv_map)
        if rest_mismatches > 0:
            errors.append(f"Found {rest_mismatches} restaurant JSON/CSV parity mismatch(es)")
        if dish_mismatches > 0:
            errors.append(f"Found {dish_mismatches} dish JSON/CSV parity mismatch(es)")

    if errors:
        raise DatasetValidationError(errors)

    injection_flagged = [
        r["id"]
        for r in restaurants
        if any(pattern.search(r["description"]) for pattern in INJECTION_PATTERNS)
    ]

    dish_pair_counts = Counter((d["restaurant_id"], d["name"]) for d in dishes)
    repeated_pairs = sum(1 for count in dish_pair_counts.values() if count > 1)

    return DatasetValidationResult(
        restaurants=restaurants,
        dishes=dishes,
        restaurants_count=len(restaurants),
        dishes_count=len(dishes),
        cities=dict(Counter(r["city"] for r in restaurants)),
        cuisines=dict(Counter(r["cuisine"] for r in restaurants)),
        open_restaurants=sum(1 for r in restaurants if r["is_open"]),
        closed_restaurants=sum(1 for r in restaurants if not r["is_open"]),
        veg_types=dict(Counter(d["veg_type"].value for d in dishes)),
        jain_friendly_count=sum(1 for d in dishes if d["jain_friendly"]),
        allergens=dict(Counter(allergen for d in dishes for allergen in d["allergens"])),
        json_csv_restaurant_mismatches=rest_mismatches,
        json_csv_dish_mismatches=dish_mismatches,
        injection_flagged_restaurant_ids=injection_flagged,
        repeated_dish_name_pairs=repeated_pairs,
    )
