from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from twiggy.domain.enums.food import DietaryPreference
from twiggy.domain.enums.order import AuthProvider


class UserAddressResponse(BaseModel):
    """Saved delivery address owned by the authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    address_line: str
    city: str
    lat: float | None = None
    lng: float | None = None
    is_default: bool


class UserAddressCreateRequest(BaseModel):
    """Request payload for adding a delivery address."""

    label: str = Field(default="Home", min_length=1, max_length=64)
    address_line: str = Field(min_length=3, max_length=500)
    city: str = Field(min_length=2, max_length=80)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_default: bool = False

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> UserAddressCreateRequest:
        """Require lat and lng to be specified together when provided."""
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Both 'lat' and 'lng' must be provided together.")
        return self


class UserAddressUpdateRequest(BaseModel):
    """Partial update payload for an owned delivery address."""

    label: str | None = Field(default=None, min_length=1, max_length=64)
    address_line: str | None = Field(default=None, min_length=3, max_length=500)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_default: bool | None = None

    @model_validator(mode="after")
    def validate_coordinate_pair(self) -> UserAddressUpdateRequest:
        """Require lat and lng to be specified together when provided."""
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Both 'lat' and 'lng' must be provided together.")
        return self


class UserProfileResponse(BaseModel):
    """Full user profile including dietary settings and saved addresses."""

    id: UUID
    email: str
    full_name: str
    avatar_url: str | None = None
    auth_provider: AuthProvider
    is_eval_user: bool
    diet: DietaryPreference
    allergens: list[str]
    city: str
    default_budget: int | None = None
    addresses: list[UserAddressResponse] = Field(default_factory=list)


class UserProfileUpdateRequest(BaseModel):
    """Update dietary preferences, allergens, city, budget, or display name."""

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    diet: str | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=2, max_length=80)
    default_budget: int | None = Field(default=None, gt=0)
