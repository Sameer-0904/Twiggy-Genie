from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
from jwt import PyJWKClient, PyJWTError

from twiggy.config.settings import Settings
from twiggy.domain.exceptions import AuthenticationError, AuthorizationError

TWIGGY_ISSUER = "twiggy-genie"
TWIGGY_AUDIENCE = "twiggy-api"


@dataclass(frozen=True, slots=True)
class VerifiedTokenClaims:
    """Normalized claims extracted from a verified Bearer JWT."""

    issuer: str
    subject: str
    is_supabase: bool
    email: str | None = None
    full_name: str = ""
    avatar_url: str | None = None
    provider: str = "eval"
    is_eval: bool = False


def issue_twiggy_access_token(
    user_id: UUID,
    *,
    is_eval: bool,
    expires_minutes: int,
    settings: Settings,
) -> str:
    """Sign a Twiggy JWT bearer token for automated eval or internal session usage."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iss": TWIGGY_ISSUER,
        "aud": TWIGGY_AUDIENCE,
        "is_eval": is_eval,
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


class TokenVerifier:
    """Issuer-pinned JWT verifier supporting Twiggy eval JWTs and Supabase Google OAuth JWTs."""

    def __init__(
        self,
        settings: Settings,
        *,
        jwk_client: PyJWKClient | None = None,
    ) -> None:
        self._settings = settings
        self._jwk_client = jwk_client

    def _supabase_issuer(self) -> str | None:
        base = self._settings.supabase_url.strip().rstrip("/")
        if not base:
            return None
        return f"{base}/auth/v1"

    def _get_jwk_client(self, issuer: str) -> PyJWKClient:
        if self._jwk_client is None:
            self._jwk_client = PyJWKClient(
                f"{issuer}/.well-known/jwks.json",
                cache_keys=True,
            )
        return self._jwk_client

    def verify(self, token: str) -> VerifiedTokenClaims:
        """Validate bearer token signature, issuer, audience, expiration, and OAuth provider."""
        if not token or not token.strip():
            raise AuthenticationError("Missing authentication token.")

        try:
            header = jwt.get_unverified_header(token)
            unverified = jwt.decode(
                token,
                options={
                    "verify_signature": False,
                    "verify_exp": False,
                    "verify_aud": False,
                    "verify_iss": False,
                },
            )
        except PyJWTError as exc:
            raise AuthenticationError("Malformed authentication token.") from exc

        issuer = str(unverified.get("iss") or "").strip()
        alg = str(header.get("alg") or "").strip()

        if issuer == TWIGGY_ISSUER:
            return self._verify_twiggy_token(token, alg)

        supabase_issuer = self._supabase_issuer()
        if supabase_issuer and issuer == supabase_issuer:
            return self._verify_supabase_token(token, alg, supabase_issuer)

        raise AuthenticationError("Untrusted authentication token issuer.")

    def _verify_twiggy_token(self, token: str, alg: str) -> VerifiedTokenClaims:
        if alg != self._settings.jwt_algorithm:
            raise AuthenticationError("Unsupported token signing algorithm.")
        try:
            claims = jwt.decode(
                token,
                self._settings.jwt_secret_key,
                algorithms=[self._settings.jwt_algorithm],
                audience=TWIGGY_AUDIENCE,
                issuer=TWIGGY_ISSUER,
            )
        except PyJWTError as exc:
            raise AuthenticationError("Invalid or expired authentication token.") from exc

        subject = str(claims.get("sub") or "").strip()
        if not subject:
            raise AuthenticationError("Token is missing subject claim.")

        return VerifiedTokenClaims(
            issuer=TWIGGY_ISSUER,
            subject=subject,
            is_supabase=False,
            provider="eval",
            is_eval=bool(claims.get("is_eval", False)),
        )

    def _verify_supabase_token(
        self,
        token: str,
        alg: str,
        supabase_issuer: str,
    ) -> VerifiedTokenClaims:
        try:
            if alg in ("ES256", "RS256"):
                signing_key = self._get_jwk_client(supabase_issuer).get_signing_key_from_jwt(
                    token
                )
                claims = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    audience="authenticated",
                    issuer=supabase_issuer,
                )
            elif alg == "HS256":
                secret = self._settings.supabase_jwt_secret.strip()
                if not secret:
                    raise AuthenticationError(
                        "Supabase HS256 token received but SUPABASE_JWT_SECRET is not configured."
                    )
                claims = jwt.decode(
                    token,
                    secret,
                    algorithms=["HS256"],
                    audience="authenticated",
                    issuer=supabase_issuer,
                )
            else:
                raise AuthenticationError("Unsupported Supabase token algorithm.")
        except AuthenticationError:
            raise
        except PyJWTError as exc:
            raise AuthenticationError("Invalid or expired Supabase token.") from exc

        app_meta = claims.get("app_metadata") or {}
        provider = str(app_meta.get("provider") or "").strip().lower()
        if provider != "google":
            raise AuthorizationError(
                "Only Supabase Google OAuth authentication is permitted.",
                code="OAUTH_PROVIDER_NOT_ALLOWED",
            )

        subject = str(claims.get("sub") or "").strip()
        email = str(claims.get("email") or "").strip().lower()
        if not subject or not email:
            raise AuthenticationError("Supabase token is missing required user claims.")

        user_meta = claims.get("user_metadata") or {}
        full_name = str(
            user_meta.get("full_name") or user_meta.get("name") or ""
        ).strip()
        avatar_url_raw = user_meta.get("avatar_url") or user_meta.get("picture")
        avatar_url = str(avatar_url_raw).strip() if avatar_url_raw else None

        return VerifiedTokenClaims(
            issuer=supabase_issuer,
            subject=subject,
            is_supabase=True,
            email=email,
            full_name=full_name,
            avatar_url=avatar_url,
            provider="google",
            is_eval=False,
        )
