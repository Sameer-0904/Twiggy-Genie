from __future__ import annotations

import time
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from twiggy.application.services.delivery_service import DeliveryService
from twiggy.domain.policies.delivery import resolve_city_centroid
from twiggy.guardrails.allergens import validate_allergen_safety
from twiggy.guardrails.dietary import validate_diet_compatibility
from twiggy.infrastructure.database.models import DishModel, RestaurantModel, UserModel
from twiggy.infrastructure.database.repositories import OrderRepository, UserRepository
from twiggy.schemas.dish import DishItem
from twiggy.schemas.recommendations import (
    ContextualRecommendationsResponse,
    UsualFavoriteItem,
    WeatherSnapshot,
)

_IST_ZONE = timezone(timedelta(hours=5, minutes=30))
_WEATHER_CACHE_TTL_SECONDS = 900.0
_weather_cache: dict[str, tuple[float, WeatherSnapshot]] = {}

_WMO_CODES: dict[int, tuple[str, bool]] = {
    0: ("Clear", False),
    1: ("Mainly clear", False),
    2: ("Partly cloudy", False),
    3: ("Overcast", False),
    45: ("Misty", False),
    48: ("Foggy", False),
    51: ("Light drizzle", True),
    53: ("Drizzle", True),
    55: ("Heavy drizzle", True),
    61: ("Light rain", True),
    63: ("Rain", True),
    65: ("Heavy rain", True),
    80: ("Rain showers", True),
    81: ("Moderate showers", True),
    82: ("Heavy showers", True),
    95: ("Thunderstorm", True),
}


def resolve_meal_window(local_hour: int) -> tuple[str, str, list[str], list[str]]:
    """Map actual local hour (0..23) to meal window, greeting, cuisines, and prompts."""
    if 5 <= local_hour <= 10:
        return (
            "Breakfast",
            "Good Morning",
            ["South Indian", "Healthy", "Street Food"],
            [
                "Light South Indian breakfast under ₹250",
                "Crisp dosa & filter snacks arriving fast",
            ],
        )
    if 11 <= local_hour <= 14:
        return (
            "Lunch",
            "Lunchtime Picks",
            ["Biryani", "North Indian", "Healthy"],
            [
                "Filling lunch bowl or biryani under ₹350",
                "Quick 30-min midday meal near me",
            ],
        )
    if 15 <= local_hour <= 17:
        return (
            "Evening Chai & Snacks",
            "Evening Cravings",
            ["Street Food", "Desserts", "Chinese"],
            [
                "Spicy evening chaat or snacks under ₹200",
                "Something sweet with evening chai",
            ],
        )
    if 18 <= local_hour <= 22:
        return (
            "Dinner",
            "Evening Feast",
            ["North Indian", "Biryani", "Chinese", "Seafood"],
            [
                "Spicy dinner picks under ₹400",
                "Top-rated comfort dinner near me",
            ],
        )
    return (
        "Late Night",
        "Late-Night Cravings",
        ["Biryani", "Chinese", "Desserts"],
        [
            "Warm late-night biryani or noodles",
            "Late-night dessert craving under ₹300",
        ],
    )


async def fetch_live_city_weather(city: str) -> WeatherSnapshot | None:
    """Fetch real current weather from Open-Meteo; return None honestly if unreachable."""
    clean_city = city.strip()
    cached = _weather_cache.get(clean_city.lower())
    now_mono = time.monotonic()
    if cached is not None and (now_mono - cached[0]) < _WEATHER_CACHE_TTL_SECONDS:
        return cached[1]

    coords = resolve_city_centroid(clean_city)
    if coords is None:
        return None

    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={coords[0]:.4f}&longitude={coords[1]:.4f}"
        f"&current=temperature_2m,precipitation,weather_code"
    )
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(url)
        if resp.status_code != 200:
            return None
        current = (resp.json() or {}).get("current")
        if not isinstance(current, dict) or current.get("temperature_2m") is None:
            return None
        temp = float(current["temperature_2m"])
        precip = float(current.get("precipitation") or 0.0)
        code = int(current.get("weather_code") or 0)
        condition, code_rain = _WMO_CODES.get(code, ("Mild", precip > 0.1))
        snapshot = WeatherSnapshot(
            city=clean_city,
            temperature_c=round(temp, 1),
            condition=condition,
            is_rainy=bool(code_rain or precip > 0.1),
        )
        _weather_cache[clean_city.lower()] = (now_mono, snapshot)
        return snapshot
    except Exception:
        return None


async def build_past_order_memory_summary(
    session: AsyncSession,
    user: UserModel,
    *,
    limit_orders: int = 12,
) -> tuple[str, list[UsualFavoriteItem]]:
    """Build compact G2 preference memory strictly filtered against active diet & allergens."""
    orders, _ = await OrderRepository(session).list_for_user(user.id, offset=0, limit=limit_orders)
    non_cancelled = [o for o in orders if str(o.status.value) != "CANCELLED"]
    if not non_cancelled:
        return "", []

    dish_counts: Counter[str] = Counter()
    rest_names: dict[str, tuple[str, str]] = {}
    for ord_row in non_cancelled:
        rest_names[ord_row.restaurant_id] = (ord_row.restaurant_id, ord_row.restaurant.name)
        for item in ord_row.items:
            dish_counts[item.dish_id] += item.quantity

    top_dish_ids = [did for did, _ in dish_counts.most_common(12)]
    if not top_dish_ids:
        return "", []

    stmt = (
        select(DishModel)
        .options(selectinload(DishModel.restaurant))
        .where(DishModel.id.in_(top_dish_ids))
    )
    rows = list((await session.execute(stmt)).scalars().all())
    by_id = {d.id: d for d in rows}

    usuals: list[UsualFavoriteItem] = []
    for did in top_dish_ids:
        dish = by_id.get(did)
        if dish is None or dish.restaurant is None or not dish.restaurant.is_open:
            continue
        if validate_diet_compatibility(user.diet, dish.veg_type, dish.jain_friendly):
            continue
        if validate_allergen_safety(list(user.allergens or []), dish.allergens):
            continue
        usuals.append(
            UsualFavoriteItem(
                dish_id=dish.id,
                dish_name=dish.name,
                restaurant_id=dish.restaurant.id,
                restaurant_name=dish.restaurant.name,
                cuisine=dish.restaurant.cuisine,
                order_count=dish_counts[did],
                price=dish.price,
                veg_type=dish.veg_type.value,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
            )
        )
        if len(usuals) >= 4:
            break

    if not usuals:
        return "", []

    parts = [
        f"{u.dish_name} ({u.dish_id}, ₹{u.price}, {u.order_count}x "
        f"from {u.restaurant_name} [{u.restaurant_id}])"
        for u in usuals[:3]
    ]
    return "; ".join(parts), usuals


class ContextualService:
    """Provides G2 past-order favorites plus time-of-day and weather-aware safe recommendations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_contextual_recommendations(
        self,
        user: UserModel,
        *,
        client_hour: int | None = None,
        include_weather: bool = True,
        limit: int = 8,
    ) -> ContextualRecommendationsResponse:
        """Compute time-window, optional real Open-Meteo weather, usuals, and safe dish picks."""
        if client_hour is not None and 0 <= client_hour <= 23:
            local_hour = client_hour
        else:
            local_hour = datetime.now(UTC).astimezone(_IST_ZONE).hour

        meal_window, greeting, preferred_cuisines, time_prompts = resolve_meal_window(local_hour)
        weather: WeatherSnapshot | None = (
            await fetch_live_city_weather(user.city) if include_weather else None
        )

        context_label = f"{meal_window} in {user.city}"
        if weather is not None:
            context_label = (
                f"{meal_window} · {weather.temperature_c:.0f}°C {weather.condition} in {user.city}"
            )
            if weather.is_rainy:
                preferred_cuisines = ["Street Food", "Biryani", "North Indian", "Chinese"]
                time_prompts = [
                    f"Warm rainy-day comfort food in {user.city}",
                    *time_prompts[:1],
                ]
            elif weather.temperature_c >= 31.0:
                preferred_cuisines = ["Healthy", "Desserts", "South Indian"]
                time_prompts = [
                    f"Refreshing light picks or desserts for warm {user.city}",
                    *time_prompts[:1],
                ]

        _, usuals = await build_past_order_memory_summary(self._session, user)
        if usuals:
            first_usual = usuals[0]
            time_prompts = [
                f"Order my usual {first_usual.dish_name} from {first_usual.restaurant_name}",
                *time_prompts,
            ][:4]

        default_addr = await UserRepository(self._session).get_default_address(user.id)
        stmt = (
            select(DishModel)
            .join(RestaurantModel, DishModel.restaurant_id == RestaurantModel.id)
            .options(selectinload(DishModel.restaurant))
            .where(
                RestaurantModel.is_open.is_(True),
                RestaurantModel.city == user.city,
                RestaurantModel.cuisine.in_(preferred_cuisines),
            )
            .order_by(DishModel.rating.desc(), DishModel.price.asc())
            .limit(48)
        )
        candidates = list((await self._session.execute(stmt)).scalars().all())

        safe_dishes: list[DishItem] = []
        seen_names: set[str] = set()
        budget_cap = user.default_budget
        for dish in candidates:
            if budget_cap is not None and dish.price > budget_cap:
                continue
            if validate_diet_compatibility(user.diet, dish.veg_type, dish.jain_friendly):
                continue
            if validate_allergen_safety(list(user.allergens or []), dish.allergens):
                continue
            name_key = f"{dish.restaurant_id}:{dish.name.lower()}"
            if name_key in seen_names:
                continue
            seen_names.add(name_key)

            est = DeliveryService.estimate_for_restaurant(
                restaurant_lat=dish.restaurant.lat,
                restaurant_lng=dish.restaurant.lng,
                restaurant_city=dish.restaurant.city,
                user_lat=default_addr.lat if default_addr else None,
                user_lng=default_addr.lng if default_addr else None,
            )
            eta = DeliveryService.dish_eta_minutes(dish.prep_minutes, est.travel_minutes)
            safe_dishes.append(
                DishItem(
                    id=dish.id,
                    restaurant_id=dish.restaurant_id,
                    name=dish.name,
                    veg_type=dish.veg_type,
                    jain_friendly=dish.jain_friendly,
                    spice_level=dish.spice_level,
                    allergens=list(dish.allergens or []),
                    price=dish.price,
                    prep_minutes=dish.prep_minutes,
                    rating=dish.rating,
                    estimated_eta_minutes=eta,
                    restaurant_name=dish.restaurant.name,
                    cuisine=dish.restaurant.cuisine,
                )
            )
            if len(safe_dishes) >= limit:
                break

        return ContextualRecommendationsResponse(
            meal_window=meal_window,
            greeting=greeting,
            context_label=context_label,
            weather=weather,
            time_prompts=time_prompts[:4],
            usual_favorites=usuals,
            contextual_dishes=safe_dishes,
        )


def build_genie_contextual_hint(city: str, *, usuals_count: int = 0) -> str:
    """Fast local dining-window hint injected into Genie prompt (0 blocking network calls)."""
    local_hour = datetime.now(UTC).astimezone(_IST_ZONE).hour
    meal_window, _, cuisines, _ = resolve_meal_window(local_hour)
    hint = f"Local dining window in {city}: {meal_window} (cuisines: {', '.join(cuisines)})."
    if usuals_count > 0:
        hint += (
            " User also has verified repeat favorites from past orders "
            "if they ask for 'my usual'."
        )
    return hint
