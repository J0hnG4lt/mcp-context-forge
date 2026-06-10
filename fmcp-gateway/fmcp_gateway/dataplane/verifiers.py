"""Inbound auth assembly for the data plane.

Two credential types are accepted, composed via FastMCP's ``MultiAuth``:

1. **Humans / interactive clients** (Claude Code): ``OIDCProxy`` against Okta.
   This presents user-facing DCR, runs auth-code + PKCE with our pre-registered
   Okta client, serves RFC 8414/9728 discovery, and (critically) validates the
   resulting tokens against Okta's JWKS.
2. **Machine clients**: a ``PATTokenVerifier`` that checks opaque bearer tokens
   against the ``pat_tokens`` table.

API names target ``fastmcp>=3.4``; verify against the installed version.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from ..config import Settings
from ..crypto import hash_token
from ..db.base import async_session
from ..db.models import PATToken, User

try:  # pragma: no cover - import shape depends on installed fastmcp
    from fastmcp.server.auth import MultiAuth
    from fastmcp.server.auth.oidc_proxy import OIDCProxy
    from fastmcp.server.auth.providers.jwt import JWTVerifier
    from fastmcp.server.auth.token_verifier import AccessToken, TokenVerifier
except Exception:  # noqa: BLE001 - allow scaffolding without fastmcp installed
    MultiAuth = OIDCProxy = JWTVerifier = AccessToken = TokenVerifier = object  # type: ignore


class PATTokenVerifier(TokenVerifier):  # type: ignore[misc]
    """Validate opaque PAT bearer tokens against the database.

    The returned access token carries ``teams`` and ``is_admin`` so the RBAC
    middleware can build a Principal via ``normalize_token_teams`` (PAT path).
    """

    async def verify_token(self, token: str):  # type: ignore[override]
        token_hash = hash_token(token)
        async with async_session() as session:
            row = (
                await session.execute(select(PATToken).where(PATToken.token_hash == token_hash))
            ).scalar_one_or_none()
            if row is None or row.revoked:
                return None
            if row.expires_at and row.expires_at < datetime.now(timezone.utc):
                return None
            user = (await session.execute(select(User).where(User.id == row.user_id))).scalar_one_or_none()
            if user is None or not user.is_active:
                return None

        claims = {
            "sub": user.email,
            "email": user.email,
            "token_type": "pat",
            # Present iff the PAT explicitly scopes teams; absence => public-only.
            **({"teams": row.teams} if row.teams is not None else {}),
            "is_admin": row.is_admin_token and user.is_platform_admin,
        }
        return AccessToken(token=token, client_id=user.email, scopes=[], claims=claims)  # type: ignore[call-arg]


def build_okta_oidc_proxy(settings: Settings):
    """Construct the Okta OIDCProxy for interactive DCR clients."""
    return OIDCProxy(
        config_url=settings.okta_oidc_config_url,
        client_id=settings.okta_client_id,
        client_secret=settings.okta_client_secret or None,
        audience=settings.okta_audience,
        base_url=settings.dataplane_public_url,
        required_scopes=settings.okta_required_scopes,
        token_verifier=JWTVerifier(
            jwks_uri=settings.okta_oidc_config_url.replace(
                "/.well-known/openid-configuration", "/v1/keys"
            ),
            issuer=settings.session_jwt_issuer or None,
            audience=settings.okta_audience,
            ssrf_safe=True,
        ),
    )


def build_auth(settings: Settings):
    """Compose Okta OIDC (humans) + PAT verifier (machines)."""
    return MultiAuth(
        auth_server=build_okta_oidc_proxy(settings),
        token_verifiers=[PATTokenVerifier()],
    )
