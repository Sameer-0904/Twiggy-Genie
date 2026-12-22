from __future__ import annotations

from dataclasses import dataclass, field

from twiggy.application.services.delivery_service import DeliveryService
from twiggy.application.services.restaurant_service import RestaurantService
from twiggy.domain.enums.food import VegType
from twiggy.domain.exceptions.commerce import DomainValidationError
from twiggy.infrastructure.database.repositories import DishRepository, RestaurantRepository
from twiggy.schemas.dish import DishItem, RestaurantMenuResponse


@dataclass(frozen=True, slots=True)
class MenuFilterParams:
    """Validated query filters for retrieving a restaurant's menu."""

    veg_type: VegType | None = None
    jain_only: bool = False
    min_spice: int | None = None
    max_spice: int | None = None
    exclude_allergens: tuple[str, ...] = field(default_factory=tuple)
    max_price: int | None = None
    query: str | None = None
    max_eta_minutes: int | None = None
    lat: float | None = None
    lng: float | None = None


class MenuService:
    """Application use cases for filtered restaurant menu retrieval."""

    def __init__(
        self,
        restaurant_repo: RestaurantRepository,
        dish_repo: DishRepository,
    ) -> None:
        self._restaurant_service = RestaurantService(restaurant_repo)
        self._dish_repo = dish_repo

    async def get_restaurant_menu(
        self,
        restaurant_id: str,
        params: MenuFilterParams,
    ) -> RestaurantMenuResponse:
        """Fetch a restaurant's menu filtered by diet, spice, allergens, price, and ETA."""
        if (
            params.min_spice is not None
            and params.max_spice is not None
            and params.min_spice > params.max_spice
        ):
            raise DomainValidationError("'min_spice' cannot be greater than 'max_spice'.")

        restaurant = await self._restaurant_service.get_restaurant(
            restaurant_id,
            lat=params.lat,
            lng=params.lng,
        )

        # Conservative safety: Jain meals must always be strictly vegetarian.
        effective_veg_type = VegType.VEG if params.jain_only else params.veg_type
        if params.jain_only and params.veg_type is not None and params.veg_type != VegType.VEG:
            return RestaurantMenuResponse(restaurant=restaurant, items=[], total_items=0)

        dishes = await self._dish_repo.list_for_restaurant(
            restaurant_id,
            veg_type=effective_veg_type,
            jain_only=params.jain_only,
            min_spice=params.min_spice,
            max_spice=params.max_spice,
            max_price=params.max_price,
            query=params.query,
        )

        excluded = {item.strip().lower() for item in params.exclude_allergens if item.strip()}
        travel_minutes = restaurant.estimated_travel_minutes

        items: list[DishItem] = []
        for dish in dishes:
            dish_allergens = {str(a).strip().lower() for a in (dish.allergens or [])}
            if excluded and (dish_allergens & excluded):
                continue

            eta = DeliveryService.dish_eta_minutes(dish.prep_minutes, travel_minutes)
            if params.max_eta_minutes is not None and (eta is None or eta > params.max_eta_minutes):
                continue

            items.append(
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
                    rating=float(dish.rating),
                    estimated_eta_minutes=eta,
                )
            )

        return RestaurantMenuResponse(
            restaurant=restaurant,
            items=items,
            total_items=len(items),
        )
