from __future__ import annotations

from mcp.server.auth.provider import AccessToken, TokenVerifier

from twiggy.application.services import AuthService
from twiggy.domain.exceptions import TwiggyDomainError
from twiggy.mcp.context import (
    get_mcp_jwt_verifier,
    get_mcp_session_factory,
    get_mcp_settings,
)


class TwiggyMCPTokenVerifier(TokenVerifier):
    """Official MCP SDK TokenVerifier bridging Bearer JWTs to Twiggy AuthService."""

    async def verify_token(self, token: str) -> AccessToken | None:
        """Validate bearer token and bind the resolved user ID into MCP AccessToken."""
        if not token or not token.strip():
            return None

        settings = get_mcp_settings()
        session_factory = get_mcp_session_factory()
        jwt_verifier = get_mcp_jwt_verifier()

        async with session_factory() as session:
            auth_service = AuthService(session, settings, token_verifier=jwt_verifier)
            try:
                user = await auth_service.authenticate_bearer_token(token)
            except TwiggyDomainError:
                return None

        return AccessToken(
            token=token,
            client_id=str(user.id),
            subject=str(user.id),
            scopes=["mcp:tools"],
            claims={
                "user_id": str(user.id),
                "diet": user.diet.value,
                "city": user.city,
                "is_eval_user": user.is_eval_user,
            },
        )
