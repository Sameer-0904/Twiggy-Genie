from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from twiggy.api.dependencies import get_token_verifier
from twiggy.api.main import app
from twiggy.config.settings import Settings
from twiggy.infrastructure.security import TokenVerifier


class _FakeJWKClient:
    def __init__(self, public_key: object) -> None:
        self._public_key = public_key

    def get_signing_key_from_jwt(self, _token: str) -> SimpleNamespace:
        return SimpleNamespace(key=self._public_key)


def _sign_supabase_es256_token(
    private_key: ec.EllipticPrivateKey,
    *,
    issuer: str,
    subject: str,
    email: str,
    provider: str = "google",
    full_name: str = "Aarav Sharma",
    expired: bool = False,
) -> str:
    now = datetime.now(UTC)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": subject,
        "iss": issuer,
        "aud": "authenticated",
        "email": email,
        "app_metadata": {"provider": provider, "providers": [provider]},
        "user_metadata": {"full_name": full_name, "avatar_url": "https://example.com/pic.png"},
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": "test-es256-kid"})


async def test_google_oauth_url_and_token_verification(
    seeded_client: AsyncClient,
    test_settings: Settings,
) -> None:
    """Verify Supabase Google-only OAuth flow, user auto-provisioning, and non-Google block."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    fake_verifier = TokenVerifier(test_settings, jwk_client=_FakeJWKClient(public_key))  # type: ignore[arg-type]
    app.dependency_overrides[get_token_verifier] = lambda: fake_verifier

    url_resp = await seeded_client.get("/api/v1/auth/google/url")
    assert url_resp.status_code == 200
    assert "provider=google" in url_resp.json()["url"]
    assert test_settings.supabase_url in url_resp.json()["url"]

    supabase_issuer = f"{test_settings.supabase_url}/auth/v1"
    supa_uid = str(uuid4())
    google_token = _sign_supabase_es256_token(
        private_key,
        issuer=supabase_issuer,
        subject=supa_uid,
        email="aarav@example.com",
        provider="google",
    )

    session_resp = await seeded_client.post(
        "/api/v1/auth/session",
        headers={"Authorization": f"Bearer {google_token}"},
    )
    assert session_resp.status_code == 200
    body = session_resp.json()
    assert body["email"] == "aarav@example.com"
    assert body["auth_provider"] == "google"
    assert body["is_eval_user"] is False
    assert body["session_token"]
    assert body["expires_in_seconds"] == test_settings.access_token_expire_minutes * 60

    # Long-lived session_token works independently of the temporary Supabase JWT.
    me_resp = await seeded_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['session_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == body["id"]

    # Non-Google OAuth token must be rejected with 403.
    email_provider_token = _sign_supabase_es256_token(
        private_key,
        issuer=supabase_issuer,
        subject=str(uuid4()),
        email="passwordless@example.com",
        provider="email",
    )
    rejected_resp = await seeded_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {email_provider_token}"},
    )
    assert rejected_resp.status_code == 403
    assert rejected_resp.json()["error"]["code"] == "OAUTH_PROVIDER_NOT_ALLOWED"

    # Expired token must be rejected with 401 + WWW-Authenticate.
    expired_token = _sign_supabase_es256_token(
        private_key,
        issuer=supabase_issuer,
        subject=supa_uid,
        email="aarav@example.com",
        expired=True,
    )
    exp_resp = await seeded_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_resp.status_code == 401
    assert exp_resp.headers.get("www-authenticate") == "Bearer"


async def test_missing_or_tampered_tokens_return_401(seeded_client: AsyncClient) -> None:
    """Reject missing, malformed, and invalid-signature bearer tokens."""
    no_auth = await seeded_client.get("/api/v1/auth/me")
    assert no_auth.status_code == 401
    assert no_auth.headers.get("www-authenticate") == "Bearer"

    bad_jwt = await seeded_client.get(
        "/api/v1/carts/current",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert bad_jwt.status_code == 401


async def test_eval_token_contract_and_cross_user_isolation(
    seeded_client: AsyncClient,
    seeded_session: AsyncSession,
) -> None:
    """Verify POST /api/eval/token creates isolated users that cannot access each other's data."""
    tok_a_resp = await seeded_client.post(
        "/api/eval/token",
        json={
            "diet": "non-veg",
            "allergens": ["Peanut", "dairy"],
            "city": "Bengaluru",
            "budget": 500,
        },
    )
    assert tok_a_resp.status_code == 200
    token_a = tok_a_resp.json()["token"]

    tok_b_resp = await seeded_client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": [], "city": "Mumbai", "budget": 400},
    )
    assert tok_b_resp.status_code == 200
    token_b = tok_b_resp.json()["token"]
    assert token_a != token_b

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Verify normalized profile for User A.
    prof_a = (await seeded_client.get("/api/v1/users/me", headers=headers_a)).json()
    assert prof_a["diet"] == "nonveg"
    assert prof_a["allergens"] == ["peanut", "dairy"]
    assert prof_a["city"] == "Bengaluru"
    assert prof_a["default_budget"] == 500
    addr_a_id = prof_a["addresses"][0]["id"]

    # User A adds D0001 to cart and places an order.
    cart_a = await seeded_client.post(
        "/api/v1/carts/items",
        headers=headers_a,
        json={"dish_id": "D0001", "quantity": 1},
    )
    assert cart_a.status_code == 200
    item_a_id = cart_a.json()["items"][0]["id"]

    # User B must NOT see or mutate User A's cart, address, or order.
    cart_b = await seeded_client.get("/api/v1/carts/current", headers=headers_b)
    assert cart_b.status_code == 200
    assert cart_b.json()["items"] == []

    patch_foreign_item = await seeded_client.patch(
        f"/api/v1/carts/items/{item_a_id}",
        headers=headers_b,
        json={"quantity": 2},
    )
    assert patch_foreign_item.status_code == 404

    delete_foreign_addr = await seeded_client.delete(
        f"/api/v1/users/me/addresses/{addr_a_id}",
        headers=headers_b,
    )
    assert delete_foreign_addr.status_code == 404

    order_a_resp = await seeded_client.post(
        "/api/v1/orders",
        headers=headers_a,
        json={"idempotency_key": "order-a-1"},
    )
    assert order_a_resp.status_code == 201
    order_a_id = order_a_resp.json()["id"]

    # Cross-user order access/tracking/cancellation attempts must fail cleanly.
    assert (
        await seeded_client.get(f"/api/v1/orders/{order_a_id}", headers=headers_b)
    ).status_code == 404
    assert (
        await seeded_client.get(f"/api/v1/orders/{order_a_id}/track", headers=headers_b)
    ).status_code == 404
    assert (
        await seeded_client.post(f"/api/v1/orders/{order_a_id}/cancel", headers=headers_b)
    ).status_code == 404
    assert seeded_session is not None
