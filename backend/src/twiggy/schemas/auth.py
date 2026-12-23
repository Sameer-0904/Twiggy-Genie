from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from twiggy.domain.enums.food import DietaryPreference
from twiggy.domain.enums.order import AuthProvider


class EvalTokenRequest(BaseModel):
    """Automated evaluation contract payload for creating an isolated user token."""

    diet: str = Field(default="veg", description="veg, jain, eggetarian, or nonveg")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru")
    budget: int | None = Field(default=None, gt=0)


class EvalTokenResponse(BaseModel):
    """Bearer token response required by POST /api/eval/token."""

    token: str


class GoogleOAuthUrlResponse(BaseModel):
    """Supabase Google OAuth authorization redirect URL."""

    url: str
    provider: str = "google"


class AuthenticatedUserResponse(BaseModel):
    """Authenticated user identity and dietary profile summary."""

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
    session_token: str | None = None
    expires_in_seconds: int | None = None
