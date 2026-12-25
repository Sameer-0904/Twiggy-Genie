from __future__ import annotations

import re
from collections.abc import Sequence

from twiggy.domain.exceptions import ConflictError

ALLERGEN_SYNONYMS: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "peanut_oil": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "groundnut_oil": "peanut",
    "moongfali": "peanut",
    "mungfali": "peanut",
    "singdana": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "kaju": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "badam": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "akhrot": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "pista": "tree_nut",
    "hazelnut": "tree_nut",
    "hazelnuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "doodh": "dairy",
    "dudh": "dairy",
    "lactose": "dairy",
    "casein": "dairy",
    "whey": "dairy",
    "cheese": "dairy",
    "paneer": "dairy",
    "ghee": "dairy",
    "butter": "dairy",
    "makkhan": "dairy",
    "cream": "dairy",
    "malai": "dairy",
    "curd": "dairy",
    "dahi": "dairy",
    "yogurt": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "gehun": "gluten",
    "atta": "gluten",
    "maida": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "tofu": "soy",
    "egg": "egg",
    "eggs": "egg",
    "anda": "egg",
    "ande": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "crustacean": "shellfish",
    "sesame": "sesame",
    "til": "sesame",
    "mustard": "mustard",
    "fish": "fish",
    "anchovy": "fish",
}

UNCERTAIN_ALLERGEN_MARKERS: tuple[str, ...] = (
    "unknown",
    "unverified",
    "unspecified",
    "not_specified",
    "uncertain",
    "unconfirmed",
    "missing",
    "pending",
    "tbd",
    "n/a",
    "?",
)


def canonicalize_allergen(raw: str) -> str:
    """Normalize allergen strings, multi-word phrases, and synonyms to canonical keys."""
    cleaned = raw.strip().lower().replace("-", "_")
    direct = ALLERGEN_SYNONYMS.get(cleaned, ALLERGEN_SYNONYMS.get(cleaned.replace("_", " ")))
    if direct is not None:
        return direct

    for part in re.split(r"[\s,/()_]+", cleaned):
        if not part:
            continue
        matched = ALLERGEN_SYNONYMS.get(part)
        if matched is not None:
            return matched

    return cleaned


def _is_uncertain_token(token: str) -> bool:
    normalized = token.strip().lower()
    return (
        normalized in UNCERTAIN_ALLERGEN_MARKERS
        or normalized.startswith("may_contain")
        or normalized.startswith("may contain")
        or normalized.startswith("traces")
        or normalized.startswith("contains_traces")
        or normalized.startswith("possible")
    )


def validate_allergen_safety(
    user_allergens: Sequence[str],
    dish_allergens: Sequence[str] | None,
) -> list[str]:
    """Check dish allergens conservatively against user's declared allergies."""
    canonical_user = {canonicalize_allergen(a) for a in user_allergens if a and a.strip()}
    if not canonical_user:
        return []

    if dish_allergens is None:
        return ["Dish allergen information is missing; blocked conservatively."]

    violations: list[str] = []
    canonical_dish: set[str] = set()
    for token in dish_allergens:
        cleaned = str(token).strip().lower()
        if not cleaned:
            continue
        if _is_uncertain_token(cleaned):
            violations.append(
                f"Dish allergen metadata '{cleaned}' is uncertain; blocked conservatively."
            )
            continue
        canonical_dish.add(canonicalize_allergen(cleaned))

    matched = sorted(canonical_user & canonical_dish)
    if matched:
        violations.append(f"Contains declared allergen(s): {', '.join(matched)}.")

    return violations


def ensure_allergen_safe(
    *,
    user_allergens: Sequence[str],
    dish_allergens: Sequence[str] | None,
    dish_name: str,
) -> None:
    """Raise ConflictError deterministically if a dish contains or may contain user allergens."""
    reasons = validate_allergen_safety(user_allergens, dish_allergens)
    if not reasons:
        return
    raise ConflictError(
        f"Cannot add '{dish_name}': {reasons[0]}",
        code="ALLERGEN_VIOLATION",
        details={
            "user_allergens": [canonicalize_allergen(a) for a in user_allergens if a.strip()],
            "dish_allergens": list(dish_allergens) if dish_allergens is not None else None,
        },
    )
