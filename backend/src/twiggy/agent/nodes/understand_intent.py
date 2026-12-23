from __future__ import annotations

import re
from typing import Any

from twiggy.agent.state import GenieGraphState

_AFFIRMATIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^(?:yes|yeah|yep|yup|sure|ok|okay|haan|ha|ji|please)?"
        r"(?:\s*(?:yes|confirm|confirmed|go ahead|place it|place the order|"
        r"place order|order it|do it|kar do|please|proceed))+[.!?\s]*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(yes|yeah|yep|yup|sure|ok|okay|haan|ha|ji)[.!?\s]*$",
        re.IGNORECASE,
    ),
)

_HIGH_VALUE_EXPLICIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(above|over|exceeds?)\s*₹?\s*2000", re.IGNORECASE),
    re.compile(r"confirm\s+(high\s*value|₹?\s*2,?000)", re.IGNORECASE),
)

_HEDGING_OR_EDIT_RE = re.compile(
    r"\b(maybe|perhaps|not sure|hmm+|wait|hold on|let me think|actually|"
    r"instead|swap|change|cancel|no|nah|don't|do not|make it|add|remove)\b",
    re.IGNORECASE,
)

_ORDER_ACTION_RE = re.compile(
    r"\b(track|status|where is my order|cancel|cart|view cart|menu|remove|clear|empty|"
    r"restaurant|restaurants|biryani|dosa|pizza|pasta|paneer|chicken|prawn|"
    r"curry|rice|noodles|chaat|burger|wrap|salad|thali|soup|idli|vada|upma|"
    r"dessert|cake|brownie|ice cream|kheer|gulab|halwa|sweet|lunch|dinner|"
    r"breakfast|snack|spicy|mild|jain|veg|nonveg|non-veg|egg|under|below|"
    r"budget|within|minutes|mins|r\d{3}|d\d{4})\b",
    re.IGNORECASE,
)

_QUANTITY_EDIT_WITHOUT_TARGET_RE = re.compile(
    r"^(make it\s+\w+|double it|two of (those|that)|add one more)[.!?\s]*$",
    re.IGNORECASE,
)

_VAGUE_OPENERS_RE = re.compile(
    r"^(something nice|something good|anything|surprise me|i am hungry|"
    r"i'm hungry|hungry|order something|get me food|food please|what do you have)[.!?\s]*$",
    re.IGNORECASE,
)


def _is_explicit_affirmative(text: str) -> bool:
    stripped = text.strip()
    if not stripped or _HEDGING_OR_EDIT_RE.search(stripped):
        return False
    normalized = " ".join(re.sub(r"[,;.!?]+", " ", stripped).split())
    return bool(normalized) and any(p.match(normalized) for p in _AFFIRMATIVE_PATTERNS)


async def understand_intent(state: GenieGraphState) -> dict[str, Any]:
    """Classify turn intent, explicit order approval, and initial ambiguity."""
    text = state["user_message"].strip()
    pending_conf = state.get("pending_confirmation_id")
    pending_hv = bool(state.get("pending_requires_high_value", False))
    hv_prompt_shown = bool(state.get("high_value_prompt_shown", False))
    active_cart = state.get("active_cart")
    has_cart_items = bool(active_cart and active_cart.get("items"))

    is_affirmative = _is_explicit_affirmative(text)
    explicit_hv_text = any(p.search(text) for p in _HIGH_VALUE_EXPLICIT_PATTERNS)

    user_approved = False
    hv_approved = False
    if pending_conf and is_affirmative:
        user_approved = True
        if not pending_hv or hv_prompt_shown or explicit_hv_text:
            hv_approved = True

    # Any non-approval edit or new query clears prior unconsumed confirmation intent.
    clear_pending = bool(pending_conf and not is_affirmative and _HEDGING_OR_EDIT_RE.search(text))

    lowered = text.lower()
    is_edit_phrase = any(p in lowered for p in ("swap", "replace", "less spicy"))
    if any(w in lowered for w in ("track", "where is", "order status")):
        intent = "track_order"
    elif "cancel" in lowered and "order" in lowered:
        intent = "cancel_order"
    elif user_approved:
        intent = "confirm_order"
    elif _QUANTITY_EDIT_WITHOUT_TARGET_RE.match(text) or is_edit_phrase:
        intent = "cart_edit"
    elif _ORDER_ACTION_RE.search(text):
        intent = "discover_or_order"
    else:
        intent = "ambiguous"

    # Ambiguity check: ask one clarifying question only when truly missing context.
    qty_missing_target = (
        bool(_QUANTITY_EDIT_WITHOUT_TARGET_RE.match(text))
        and not has_cart_items
        and not state.get("last_restaurant_id")
    )
    vague_without_cart = bool(_VAGUE_OPENERS_RE.match(text)) and not has_cart_items
    short_ambiguous = (
        intent == "ambiguous"
        and not pending_conf
        and not has_cart_items
        and len(text.split()) <= 4
    )
    needs_clarification = qty_missing_target or vague_without_cart or short_ambiguous

    updates: dict[str, Any] = {
        "intent": intent,
        "user_explicitly_approved": user_approved,
        "high_value_explicitly_approved": hv_approved,
        "needs_clarification": needs_clarification,
        "clarification_question": None,
    }
    if clear_pending:
        updates["pending_confirmation_id"] = None
        updates["pending_requires_high_value"] = False
        updates["high_value_prompt_shown"] = False
        updates["pending_preview"] = None
    return updates
