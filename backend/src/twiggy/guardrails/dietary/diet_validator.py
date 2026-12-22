from __future__ import annotations

from twiggy.domain.enums.food import DietaryPreference, VegType
from twiggy.domain.exceptions import ConflictError
from twiggy.guardrails.dietary.jain_validator import is_jain_compatible


def validate_diet_compatibility(
    diet: DietaryPreference,
    veg_type: VegType,
    jain_friendly: bool,
) -> list[str]:
    """Return human-readable diet violations (empty list means safe)."""
    if diet == DietaryPreference.NONVEG:
        return []
    if diet == DietaryPreference.EGGETARIAN:
        if veg_type not in (VegType.VEG, VegType.EGG):
            return [f"Dish veg_type '{veg_type.value}' violates eggetarian diet."]
        return []
    if diet == DietaryPreference.VEG:
        if veg_type != VegType.VEG:
            return [f"Dish veg_type '{veg_type.value}' violates vegetarian diet."]
        return []
    if diet == DietaryPreference.JAIN:
        if not is_jain_compatible(veg_type, jain_friendly):
            return [
                f"Dish (veg_type='{veg_type.value}', jain_friendly={jain_friendly}) "
                "is not Jain-friendly."
            ]
        return []
    return [f"Unsupported dietary preference '{diet}'."]


def ensure_diet_compatible(
    *,
    diet: DietaryPreference,
    veg_type: VegType,
    jain_friendly: bool,
    dish_name: str,
) -> None:
    """Raise ConflictError deterministically if a dish breaks the user's diet."""
    reasons = validate_diet_compatibility(diet, veg_type, jain_friendly)
    if not reasons:
        return
    code = "JAIN_VIOLATION" if diet == DietaryPreference.JAIN else "DIET_VIOLATION"
    raise ConflictError(
        f"Cannot add '{dish_name}': {reasons[0]}",
        code=code,
        details={"diet": diet.value, "veg_type": veg_type.value, "jain_friendly": jain_friendly},
    )
