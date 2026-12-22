from __future__ import annotations

from enum import StrEnum


class VegType(StrEnum):
    """Dish vegetarian classification matching the official dataset."""

    VEG = "veg"
    EGG = "egg"
    NONVEG = "nonveg"


class DietaryPreference(StrEnum):
    """User dietary profile modes."""

    VEG = "veg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"

    @classmethod
    def normalize(cls, raw: str) -> DietaryPreference:
        """Normalize incoming diet strings such as 'non-veg' into canonical enum values."""
        cleaned = raw.strip().lower().replace("_", "").replace("-", "")
        mapping = {
            "veg": cls.VEG,
            "vegetarian": cls.VEG,
            "jain": cls.JAIN,
            "eggetarian": cls.EGGETARIAN,
            "egg": cls.EGGETARIAN,
            "nonveg": cls.NONVEG,
        }
        if cleaned not in mapping:
            raise ValueError(f"Unsupported dietary preference: {raw!r}")
        return mapping[cleaned]


class RestaurantSortBy(StrEnum):
    """Supported restaurant discovery sort keys."""

    RATING = "rating"
    ETA = "eta"
    PRICE_BAND = "price_band"


SUPPORTED_CITIES: tuple[str, ...] = (
    "Bengaluru",
    "Mumbai",
    "Delhi",
    "Hyderabad",
    "Chennai",
    "Pune",
)

CUISINE_VALUES: tuple[str, ...] = (
    "South Indian",
    "Chinese",
    "Biryani",
    "Street Food",
    "Healthy",
    "Desserts",
    "North Indian",
    "Seafood",
)

ALLERGEN_VALUES: tuple[str, ...] = (
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
)

# Mean coordinates computed from the official 120-restaurant dataset.
CITY_CENTROIDS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.96801, 77.58710),
    "Chennai": (13.06893, 80.27467),
    "Delhi": (28.62248, 77.21457),
    "Hyderabad": (17.38923, 78.48036),
    "Mumbai": (19.05897, 72.87822),
    "Pune": (18.51159, 73.87447),
}


def normalize_city(raw_city: str) -> str:
    """Validate and return canonical city casing across supported Twiggy cities."""
    cleaned = raw_city.strip().lower()
    for city in SUPPORTED_CITIES:
        if city.lower() == cleaned:
            return city
    raise ValueError(
        f"Unsupported city {raw_city!r}. Supported cities: {', '.join(SUPPORTED_CITIES)}."
    )


def normalize_allergen_list(raw_allergens: list[str] | tuple[str, ...]) -> list[str]:
    """Lowercase, trim, and deduplicate allergen names preserving order."""
    cleaned = [item.strip().lower() for item in raw_allergens if item and item.strip()]
    return list(dict.fromkeys(cleaned))
