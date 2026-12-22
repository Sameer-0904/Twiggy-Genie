from __future__ import annotations

from twiggy.domain.enums.food import VegType


def is_jain_compatible(veg_type: VegType, jain_friendly: bool) -> bool:
    """Ensure Jain compatibility requires both vegetarian classification and jain_friendly."""
    return veg_type == VegType.VEG and bool(jain_friendly)
