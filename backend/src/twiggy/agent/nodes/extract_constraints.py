from __future__ import annotations

import re
from typing import Any

from twiggy.agent.state import GenieGraphState
from twiggy.domain.enums.food import CUISINE_VALUES, SUPPORTED_CITIES
from twiggy.guardrails.allergens import canonicalize_allergen

_BUDGET_RE = re.compile(
    r"(?:(?:under|below|within|max|<=?)\s*₹?\s*(\d{2,5}))|"
    r"(?:₹?\s*(\d{2,5})\s*(?:ke\s+andar|se\s+kam|tak|mein|me)\b)",
    re.IGNORECASE,
)
_ETA_RE = re.compile(
    r"(?:(?:in|within|under)\s*(\d{1,3})\s*(?:min|mins|minutes)\b)|"
    r"(?:(\d{1,3})\s*(?:min|mins|minutes|minute)\s*(?:me|mein|ke\s+andar)\b)",
    re.IGNORECASE,
)
_NON_JAIN_RE = re.compile(
    r"\b(?:non[-\s]?jain|not\s+jain|regular\s+menu|all\s+dishes)\b",
    re.IGNORECASE,
)
_JAIN_RE = re.compile(r"\bjain\b", re.IGNORECASE)
_NON_VEG_RE = re.compile(r"\bnon[-\s]?veg\b", re.IGNORECASE)
_VEG_RE = re.compile(
    r"\b(?:veg|vegetarian|pure\s+veg|shudh\s+shakahari|shakahari)\b",
    re.IGNORECASE,
)

_ALLERGEN_WORDS = (
    r"peanuts?|groundnuts?|moongfali|mungfali|singdana|"
    r"tree[\s_-]?nuts?|cashews?|kaju|almonds?|badam|walnuts?|akhrot|pistachios?|pista|hazelnuts?|"
    r"dairy|milk|doodh|dudh|lactose|cheese|butter|makkhan|cream|malai|curd|dahi|"
    r"gluten|wheat|gehun|atta|maida|"
    r"soy|soya|soybeans?|eggs?|anda|ande|shellfish|prawns?|shrimp|crab|lobster|sesame|til|mustard|fish"
)
_EXCLUDED_ALLERGEN_RE = re.compile(
    rf"\b(?:no|without|avoid|bina|free\s+of|allergic\s+to|allergy\s+to)\s+({_ALLERGEN_WORDS})\b",
    re.IGNORECASE,
)
_HINGLISH_NEG_ALLERGEN_RE = re.compile(
    rf"\b({_ALLERGEN_WORDS})\s+(?:nahi|mat|na|free)\b",
    re.IGNORECASE,
)
_HYPHEN_FREE_ALLERGEN_RE = re.compile(
    rf"\b({_ALLERGEN_WORDS})[-\s]+free\b",
    re.IGNORECASE,
)
_EGGLESS_RE = re.compile(r"\b(?:eggless|bina\s+ande?)\b", re.IGNORECASE)
_HINGLISH_MARKERS_RE = re.compile(
    r"(?:[\u0900-\u097F])|"
    r"\b(?:kuch|chahiye|dikhao|dikha|batao|bata|karo|kardo|kar\s+do|karke|karna|"
    r"ke\s+andar|ke\s+upar|se\s+kam|se\s+zyada|bina|"
    r"teekha|tikha|meetha|mitha|khana|khaana|bhook|bhukh|masaledar|chatpata|halka|"
    r"haan|haa|haanji|hanji|nahi|nahin|pakka|bilkul|shayad|theek\s+hai|thik\s+hai|"
    r"chalo|ruko|abhi|jaldi|mangao|mangwao|bhejo|bhej\s+do|dalo|daalo|hatao|badlo|"
    r"badal\s+do|la\s+do|le\s+aao|laga\s+do|kahan|kaha|pohcha|pahuche|radd|"
    r"mujhe|mujhko|aap|aapko|mera|meri|mere|bhai|bhaiya|alag|chhodo|"
    r"accha|achha|kya|kaise|kaunsa|kaunsi|kitna|kitne|kitni|"
    r"mein|hain|hoon|hun|aur|sirf|thoda|zyada|jyada)\b",
    re.IGNORECASE,
)
_TOPIC_RESET_RE = re.compile(
    r"\b(?:something\s+else|something\s+different|never\s*mind|forget\s+that|"
    r"kuch\s+aur|alag\s+dikhao|chhodo|iske\s+badle)\b",
    re.IGNORECASE,
)


async def extract_constraints(state: GenieGraphState) -> dict[str, Any]:
    """Extract turn-level price, ETA, city, cuisine, diet, allergen, spice, and language cues."""
    text = state["user_message"]
    constraints = dict(state.get("extracted_constraints") or {})

    if _TOPIC_RESET_RE.search(text):
        for stale_key in (
            "cuisine",
            "max_total",
            "max_eta_minutes",
            "spice_preference",
            "min_spice",
            "max_spice",
        ):
            constraints.pop(stale_key, None)

    # Always match language strictly to the CURRENT turn rather than keeping prior chat language.
    if _HINGLISH_MARKERS_RE.search(text):
        constraints["language_hint"] = "hinglish"
    else:
        constraints["language_hint"] = "english"

    budget_match = _BUDGET_RE.search(text)
    if budget_match:
        raw_budget = budget_match.group(1) or budget_match.group(2)
        if raw_budget:
            constraints["max_total"] = int(raw_budget)

    eta_match = _ETA_RE.search(text)
    if eta_match:
        raw_eta = eta_match.group(1) or eta_match.group(2)
        if raw_eta:
            constraints["max_eta_minutes"] = int(raw_eta)

    lowered = text.lower()
    for city in SUPPORTED_CITIES:
        if city.lower() in lowered:
            constraints["city"] = city
            break

    matched_cuisine = False
    for cuisine in CUISINE_VALUES:
        if cuisine.lower() in lowered:
            constraints["cuisine"] = cuisine
            matched_cuisine = True
            break

    if "cuisine" in constraints and not matched_cuisine:
        mentions_recent = any(
            str(d.get("name") or "").lower() in lowered
            for d in (state.get("recent_catalog_dishes") or [])
            if d.get("name")
        )
        names_specific_item = bool(
            re.search(
                r"\b(?:add|order|kardo|kar\s+do|karke|bhejo|bhej\s+do|mangao|chahiye)\b",
                lowered,
            )
            and not re.search(
                r"\b(?:something|anything|kuch|options?|dish(?:es)?|more|another|that|it|this)\b",
                lowered,
            )
        )
        if not mentions_recent and names_specific_item:
            constraints.pop("cuisine", None)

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

    turn_allergens = [
        canonicalize_allergen(m.group(1)) for m in _EXCLUDED_ALLERGEN_RE.finditer(text)
    ]
    turn_allergens.extend(
        canonicalize_allergen(m.group(1)) for m in _HINGLISH_NEG_ALLERGEN_RE.finditer(text)
    )
    turn_allergens.extend(
        canonicalize_allergen(m.group(1)) for m in _HYPHEN_FREE_ALLERGEN_RE.finditer(text)
    )
    if _EGGLESS_RE.search(text):
        turn_allergens.append("egg")
    if turn_allergens:
        merged_allergens = list(
            dict.fromkeys([*(constraints.get("excluded_allergens") or []), *turn_allergens])
        )
        constraints["excluded_allergens"] = merged_allergens

    if (
        "less spicy" in lowered
        or "mild" in lowered
        or "not spicy" in lowered
        or "kam teekha" in lowered
        or "kam tikha" in lowered
        or "zyada teekha nahi" in lowered
        or "halka" in lowered
    ):
        constraints["spice_preference"] = "mild"
        constraints["max_spice"] = 2
        constraints.pop("min_spice", None)
    elif any(w in lowered for w in ("spicy", "teekha", "tikha", "masaledar", "chatpata")):
        constraints["spice_preference"] = "spicy"
        constraints["min_spice"] = 3
        constraints.pop("max_spice", None)
    elif any(
        w in lowered
        for w in ("dessert", "desserts", "sweet", "mithai", "brownie", "rasmalai", "gulab")
    ):
        constraints.pop("min_spice", None)
        constraints.pop("spice_preference", None)

    return {"extracted_constraints": constraints}
