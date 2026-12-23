from __future__ import annotations

import re
from typing import Any

from twiggy.agent.state import GenieGraphState
from twiggy.domain.enums.food import CUISINE_VALUES, SUPPORTED_CITIES

_BUDGET_RE = re.compile(r"(?:under|below|within|max|<=?)\s*₹?\s*(\d{2,5})", re.IGNORECASE)
_ETA_RE = re.compile(r"(?:in|within|under)\s*(\d{1,3})\s*(?:min|mins|minutes)\b", re.IGNORECASE)
_NON_JAIN_RE = re.compile(
    r"\b(?:non[-\s]?jain|not\s+jain|regular\s+menu|all\s+dishes)\b",
    re.IGNORECASE,
)
_JAIN_RE = re.compile(r"\bjain\b", re.IGNORECASE)
_NON_VEG_RE = re.compile(r"\bnon[-\s]?veg\b", re.IGNORECASE)
_VEG_RE = re.compile(r"\b(?:veg|vegetarian|pure\s+veg)\b", re.IGNORECASE)


async def extract_constraints(state: GenieGraphState) -> dict[str, Any]:
    """Extract turn-level price, ETA, city, cuisine, diet, and spice cues into state."""
    text = state["user_message"]
    constraints = dict(state.get("extracted_constraints") or {})

    budget_match = _BUDGET_RE.search(text)
    if budget_match:
        constraints["max_total"] = int(budget_match.group(1))

    eta_match = _ETA_RE.search(text)
    if eta_match:
        constraints["max_eta_minutes"] = int(eta_match.group(1))

    lowered = text.lower()
    for city in SUPPORTED_CITIES:
        if city.lower() in lowered:
            constraints["city"] = city
            break

    for cuisine in CUISINE_VALUES:
        if cuisine.lower() in lowered:
            constraints["cuisine"] = cuisine
            break

    if _NON_JAIN_RE.search(text):
        constraints.pop("jain_only", None)
    elif _JAIN_RE.search(text):
        constraints["jain_only"] = True
        constraints["veg_only"] = True

    if _NON_VEG_RE.search(text):
        constraints.pop("veg_only", None)
        constraints.pop("jain_only", None)
    elif _VEG_RE.search(text):
        constraints["veg_only"] = True

    if "less spicy" in lowered or "mild" in lowered or "not spicy" in lowered:
        constraints["spice_preference"] = "mild"
        constraints["max_spice"] = 2
        constraints.pop("min_spice", None)
    elif "spicy" in lowered:
        constraints["spice_preference"] = "spicy"
        constraints["min_spice"] = 3
        constraints.pop("max_spice", None)

    return {"extracted_constraints": constraints}
