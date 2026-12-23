from __future__ import annotations

from urllib.parse import quote
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.config.settings import Settings
from twiggy.domain.enums.food import (
    DietaryPreference,
    normalize_allergen_list,
    normalize_city,
)
from twiggy.domain.enums.order import AuthProvider
from twiggy.domain.exceptions import AuthenticationError, DomainValidationError
from twiggy.domain.policies.delivery import resolve_city_centroid
from twiggy.infrastructure.database.models import UserAddressModel, UserModel
from twiggy.infrastructure.database.repositories import UserRepository
from twiggy.infrastructure.security import (
    TokenVerifier,
    VerifiedTokenClaims,
    issue_twiggy_access_token,
)
from twiggy.schemas.auth import AuthenticatedUserResponse


class AuthService:
    """Authentication via Supabase Google OAuth and isolated evaluation token issuance."""

    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        *,
        token_verifier: TokenVerifier | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._user_repo = UserRepository(session)
        self._verifier = token_verifier or TokenVerifier(settings)

    def build_google_oauth_url(self, *, redirect_to: str | None = None) -> str:
        """Construct the Supabase Google OAuth authorization redirect URL."""
        supabase_base = self._settings.supabase_url.strip().rstrip("/")
        if not supabase_base:
            raise DomainValidationError(
                "SUPABASE_URL is not configured for Google OAuth sign-in."
            )
        target_redirect = (redirect_to or self._settings.oauth_default_redirect_url).strip()
        encoded_redirect = quote(target_redirect, safe="")
        return f"{supabase_base}/auth/v1/authorize?provider=google&redirect_to={encoded_redirect}"

    async def authenticate_bearer_token(self, token: str) -> UserModel:
        """Verify a bearer token and resolve or provision the authenticated UserModel."""
        claims = self._verifier.verify(token)
        if claims.is_supabase:
            return await self._resolve_google_user(claims)
        return await self._resolve_internal_user(claims)

    async def _resolve_internal_user(self, claims: VerifiedTokenClaims) -> UserModel:
        try:
            user_id = UUID(claims.subject)
        except ValueError as exc:
            raise AuthenticationError("Invalid user identifier in token.") from exc

        user = await self._user_repo.get_by_id(user_id)
        if user is None:
            raise AuthenticationError("User account associated with token does not exist.")
        return user

    async def _resolve_google_user(self, claims: VerifiedTokenClaims) -> UserModel:
        try:
            supabase_uid = UUID(claims.subject)
        except ValueError as exc:
            raise AuthenticationError("Invalid Supabase user subject UUID.") from exc

        existing = await self._user_repo.get_by_supabase_uid(supabase_uid)
        if existing is not None:
            changed = False
            if claims.email and existing.email != claims.email:
                existing.email = claims.email
                changed = True
            if claims.full_name and existing.full_name != claims.full_name:
                existing.full_name = claims.full_name
                changed = True
            if claims.avatar_url != existing.avatar_url:
                existing.avatar_url = claims.avatar_url
                changed = True
            if changed:
                await self._session.commit()
                await self._session.refresh(existing)
            return existing

        email = claims.email
        assert email is not None
        user = UserModel(
            id=uuid4(),
            supabase_uid=supabase_uid,
            email=email,
            full_name=claims.full_name,
            avatar_url=claims.avatar_url,
            auth_provider=AuthProvider.GOOGLE,
            is_eval_user=False,
            diet=DietaryPreference.VEG,
            allergens=[],
            city="Bengaluru",
            default_budget=None,
        )
        try:
            self._user_repo.add_user(user)
            await self._session.commit()
            await self._session.refresh(user)
            return user
        except IntegrityError:
            await self._session.rollback()
            winner = await self._user_repo.get_by_supabase_uid(supabase_uid)
            if winner is None:
                raise AuthenticationError("Could not provision Google OAuth user.") from None
            return winner

    async def create_eval_user_and_token(
        self,
        *,
        diet_raw: str,
        allergens: list[str],
        city_raw: str,
        budget: int | None,
    ) -> tuple[UserModel, str]:
        """Create a fresh isolated evaluation user with profile and return a signed JWT."""
        try:
            diet = DietaryPreference.normalize(diet_raw)
            canonical_city = normalize_city(city_raw)
        except ValueError as exc:
            raise DomainValidationError(str(exc)) from exc

        cleaned_allergens = normalize_allergen_list(allergens)
        user_id = uuid4()
        user = UserModel(
            id=user_id,
            supabase_uid=None,
            email=f"eval-{user_id}@eval.twiggy.local",
            full_name="Eval User",
            avatar_url=None,
            auth_provider=AuthProvider.EVAL,
            is_eval_user=True,
            diet=diet,
            allergens=cleaned_allergens,
            city=canonical_city,
            default_budget=budget,
        )
        centroid = resolve_city_centroid(canonical_city)
        address = UserAddressModel(
            id=uuid4(),
            user_id=user_id,
            label="Eval Default",
            address_line=f"{canonical_city} Central",
            city=canonical_city,
            lat=centroid[0] if centroid else None,
            lng=centroid[1] if centroid else None,
            is_default=True,
        )
        self._user_repo.add_user(user)
        self._user_repo.add_address(address)
        await self._session.commit()
        await self._session.refresh(user)

        token = issue_twiggy_access_token(
            user.id,
            is_eval=True,
            expires_minutes=self._settings.eval_token_expire_minutes,
            settings=self._settings,
        )
        return user, token

    def issue_session_token(self, user: UserModel) -> tuple[str, int]:
        """Issue a multi-day Twiggy bearer JWT for web and MCP sessions."""
        ttl_minutes = max(1, int(self._settings.access_token_expire_minutes))
        token = issue_twiggy_access_token(
            user.id,
            is_eval=user.is_eval_user,
            expires_minutes=ttl_minutes,
            settings=self._settings,
        )
        return token, ttl_minutes * 60

    @staticmethod
    def to_auth_response(
        user: UserModel,
        *,
        session_token: str | None = None,
        expires_in_seconds: int | None = None,
    ) -> AuthenticatedUserResponse:
        """Convert UserModel to AuthenticatedUserResponse DTO."""
        return AuthenticatedUserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            avatar_url=user.avatar_url,
            auth_provider=user.auth_provider,
            is_eval_user=user.is_eval_user,
            diet=user.diet,
            allergens=list(user.allergens or []),
            city=user.city,
            default_budget=user.default_budget,
            session_token=session_token,
            expires_in_seconds=expires_in_seconds,
        )
