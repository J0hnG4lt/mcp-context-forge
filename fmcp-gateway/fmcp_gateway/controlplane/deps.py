"""FastAPI dependencies for the control plane: identity + RBAC gating.

Two token shapes are accepted on the ``Authorization: Bearer`` header:

- **Okta session JWTs** (three dot-separated segments): validated with
  python-jose against the issuer's JWKS (``session_jwt_issuer`` + ``/v1/keys``),
  audience ``session_jwt_audience``. ``token_type='session'`` — DB membership is
  the authority, the JWT ``teams`` claim only narrows.
- **Personal access tokens** (anything else): hashed and looked up against
  ``PATToken`` joined to ``User``. ``token_type='pat'`` — the stored ``teams``
  list is the sole authority for visibility.

Both resolve to a :class:`Principal` via :func:`build_principal_sync`. RBAC is then
enforced by :func:`require`, a dependency factory that 403s when the principal
lacks a permission (optionally within a team derived from the request body/path).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
from fastapi import Body, Depends, HTTPException, Path, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from jose.exceptions import JWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import Principal, authorize
from ..auth.loader import build_principal_sync
from ..config import get_settings
from ..crypto import hash_token
from ..db.base import get_sync_session
from ..db.models import PATToken, User

_bearer = HTTPBearer(auto_error=False)

# Small in-process JWKS cache keyed by JWKS URI. Okta key rotation is infrequent;
# a long-lived process should refresh on validation failure (handled by callers
# re-authenticating). Kept intentionally simple for the control plane.
_jwks_cache: dict[str, dict[str, Any]] = {}


def _looks_like_jwt(token: str) -> bool:
    """A compact JWS has exactly three dot-separated, non-empty segments."""
    parts = token.split(".")
    return len(parts) == 3 and all(parts)


def _jwks_uri() -> str:
    """Derive the Okta JWKS endpoint from the configured issuer."""
    issuer = get_settings().session_jwt_issuer.rstrip("/")
    if not issuer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="session token verification is not configured",
        )
    return f"{issuer}/v1/keys"


def _fetch_jwks(uri: str) -> dict[str, Any]:
    """Fetch (and cache) the JWKS document for ``uri``."""
    cached = _jwks_cache.get(uri)
    if cached is not None:
        return cached
    try:
        resp = httpx.get(uri, timeout=10.0)
        resp.raise_for_status()
    except httpx.HTTPError as exc:  # pragma: no cover - network failure path
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="unable to fetch token signing keys",
        ) from exc
    jwks = resp.json()
    _jwks_cache[uri] = jwks
    return jwks


def _validate_session_jwt(token: str) -> dict[str, Any]:
    """Validate an Okta session JWT and return its claims."""
    settings = get_settings()
    jwks = _fetch_jwks(_jwks_uri())
    try:
        claims = jwt.decode(
            token,
            jwks,
            algorithms=["RS256"],
            audience=settings.session_jwt_audience,
            issuer=settings.session_jwt_issuer or None,
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid session token",
        ) from exc
    return claims


def _resolve_pat(session: Session, token: str) -> tuple[str, dict[str, Any]]:
    """Resolve a PAT to (email, claims) or raise 401.

    Claims mirror the PAT shape the auth engine expects: ``teams`` (Layer-1
    narrowing) and ``is_admin`` flow into ``normalize_token_teams``.
    """
    token_hash = hash_token(token)
    pat = session.execute(
        select(PATToken).where(PATToken.token_hash == token_hash)
    ).scalar_one_or_none()
    if pat is None or pat.revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")

    from datetime import datetime, timezone

    if pat.expires_at is not None and pat.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="token expired")

    user = session.execute(select(User).where(User.id == pat.user_id)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")

    claims: dict[str, Any] = {
        "sub": user.email,
        "email": user.email,
        "is_admin": pat.is_admin_token,
        "token_type": "pat",
    }
    # Only include the ``teams`` key when the PAT explicitly narrows; a missing key
    # means public-only per ``normalize_token_teams``, whereas ``None`` (admin) is
    # an explicit value we must preserve.
    if pat.teams is not None or pat.is_admin_token:
        claims["teams"] = pat.teams
    return user.email, claims


def get_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: Session = Depends(get_sync_session),
) -> Principal:
    """Extract and validate the bearer token, returning the resolved principal."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    if _looks_like_jwt(token):
        claims = _validate_session_jwt(token)
        email = claims.get("email") or claims.get("sub")
        if not email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="session token has no subject",
            )
        token_type = "session"
    else:
        email, claims = _resolve_pat(session, token)
        token_type = "pat"

    principal = build_principal_sync(session, email, claims, token_type)
    # Stash for downstream dependencies (e.g. ``require``) without re-resolving.
    request.state.principal = principal
    return principal


def _extract_team_id(request: Request, body: Any, path_team_id: str | None) -> str | None:
    """Best-effort team_id resolution for permission checks.

    Order of precedence: explicit path parameter, then a ``team_id`` field in the
    JSON body. ``None`` means "any team" — :func:`authorize` then accepts the
    permission if *any* held role grants it.
    """
    if path_team_id:
        return path_team_id
    if isinstance(body, dict):
        team_id = body.get("team_id")
        if isinstance(team_id, str):
            return team_id
    return None


def require(permission: str) -> Callable[..., Principal]:
    """Dependency factory: 403 unless the principal holds ``permission``.

    The team scope is derived from a ``team_id`` path parameter when present, else
    from a ``team_id`` field in the JSON request body. Returns the principal so
    routes can depend on it directly.
    """

    def _checker(
        request: Request,
        principal: Principal = Depends(get_principal),
        path_team_id: str | None = Path(default=None, alias="team_id"),
        body: Any = Body(default=None),
    ) -> Principal:
        team_id = _extract_team_id(request, body, path_team_id)
        if not authorize(principal, permission, team_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"permission denied: {permission}",
            )
        return principal

    return _checker
