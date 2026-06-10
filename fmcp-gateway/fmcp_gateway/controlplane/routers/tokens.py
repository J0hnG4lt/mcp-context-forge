"""Personal access token management for the current user.

Tokens are personal: a principal may only create, list and revoke their *own*
PATs, identified via the authenticated email. The action permissions
(``tokens.create``/``tokens.read``/``tokens.revoke``) are evaluated team-agnostically
(``team_id=None``) — holding the permission in *any* team (or being a platform
admin) is sufficient to manage one's own tokens.

On creation a cryptographically random secret is generated with
``secrets.token_urlsafe(32)``; only its :func:`fmcp_gateway.crypto.hash_token` digest
is persisted. The plaintext is returned exactly once in
:class:`fmcp_gateway.controlplane.schemas.TokenCreateResult` and is irrecoverable
thereafter.
"""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...auth import Principal, authorize
from ...crypto import hash_token
from ...db.base import get_sync_session
from ...db.models import PATToken, User
from ..deps import get_principal
from ..schemas import TokenCreate, TokenCreateResult, TokenRead

router = APIRouter(prefix="/tokens", tags=["tokens"])


def _current_user(session: Session, principal: Principal) -> User:
    """Resolve the authenticated principal to its ``User`` row or raise 404."""
    user = session.execute(select(User).where(User.email == principal.email)).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    return user


def _require_perm(principal: Principal, permission: str) -> None:
    """403 unless the principal holds ``permission`` in any team (or is admin)."""
    if not authorize(principal, permission, None):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"permission denied: {permission}")


@router.get("", response_model=list[TokenRead])
def list_tokens(
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> list[PATToken]:
    """List the current user's personal access tokens (metadata only)."""
    _require_perm(principal, "tokens.read")
    user = _current_user(session, principal)
    rows = session.execute(select(PATToken).where(PATToken.user_id == user.id)).scalars().all()
    return list(rows)


@router.post("", response_model=TokenCreateResult, status_code=status.HTTP_201_CREATED)
def create_token(
    payload: TokenCreate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> TokenCreateResult:
    """Mint a PAT for the current user, returning the plaintext exactly once."""
    _require_perm(principal, "tokens.create")
    user = _current_user(session, principal)

    # Minting an admin-scoped token requires the caller to actually be a platform admin.
    if payload.is_admin_token and not principal.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="cannot mint an admin token")

    plaintext = secrets.token_urlsafe(32)
    token = PATToken(
        user_id=user.id,
        name=payload.name,
        token_hash=hash_token(plaintext),
        teams=payload.teams,
        is_admin_token=payload.is_admin_token,
        expires_at=payload.expires_at,
        revoked=False,
    )
    session.add(token)
    session.commit()
    session.refresh(token)

    return TokenCreateResult(
        id=token.id,
        user_id=token.user_id,
        name=token.name,
        teams=token.teams,
        is_admin_token=token.is_admin_token,
        expires_at=token.expires_at,
        revoked=token.revoked,
        created_at=token.created_at,
        token=plaintext,
    )


@router.delete("/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_token(
    token_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> None:
    """Revoke one of the current user's tokens (soft delete via ``revoked`` flag)."""
    _require_perm(principal, "tokens.revoke")
    user = _current_user(session, principal)

    token = session.get(PATToken, token_id)
    if token is None or token.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="token not found")

    token.revoked = True
    session.commit()
