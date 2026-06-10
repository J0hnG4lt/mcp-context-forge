"""Upstream MCP server CRUD with credential encryption at rest.

Mirrors the virtual-server authorization model (Layer-1 ``visible_clause`` on list,
``can_access`` + action permission on read/update/delete). The distinguishing
concern is credentials: when ``auth_type`` is ``bearer``/``headers``/``oauth`` the
supplied ``auth_secret`` JSON is Fernet-encrypted into ``auth_config_encrypted`` via
:func:`fmcp_gateway.crypto.encrypt` and is *never* returned in any response.

Because an upstream can be shared by several virtual servers, writes broadcast a
wildcard ``NOTIFY`` (``*``) so the data plane flushes every dependent server.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...auth import Principal, authorize, can_access, visible_clause
from ...crypto import encrypt
from ...db.base import get_sync_session
from ...db.models import UpstreamServer
from ..deps import get_principal
from ..notify import notify_config_change
from ..schemas import UpstreamCreate, UpstreamRead, UpstreamUpdate

router = APIRouter(prefix="/upstreams", tags=["upstreams"])

# Auth types whose ``auth_secret`` must be encrypted at rest.
_SECRET_AUTH_TYPES = frozenset({"bearer", "headers", "oauth"})


def _encrypt_secret(secret: dict | None) -> str | None:
    """Serialise and encrypt an auth secret dict, or return ``None`` when empty."""
    if not secret:
        return None
    return encrypt(json.dumps(secret, separators=(",", ":"), sort_keys=True))


def _to_read(upstream: UpstreamServer) -> UpstreamRead:
    """Project an ORM row to its read model, exposing only presence of secrets."""
    return UpstreamRead(
        id=upstream.id,
        name=upstream.name,
        slug=upstream.slug,
        description=upstream.description,
        team_id=upstream.team_id,
        owner_email=upstream.owner_email,
        visibility=upstream.visibility,
        enabled=upstream.enabled,
        transport=upstream.transport,
        url=upstream.url,
        auth_type=upstream.auth_type,
        has_auth_config=upstream.auth_config_encrypted is not None,
        config=upstream.config,
        config_version=upstream.config_version,
        created_at=upstream.created_at,
    )


def _get_upstream_or_404(session: Session, upstream_id: str) -> UpstreamServer:
    """Load an upstream by id or raise 404."""
    upstream = session.get(UpstreamServer, upstream_id)
    if upstream is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="upstream not found")
    return upstream


def _require_access(principal: Principal, upstream: UpstreamServer) -> None:
    """Raise 404 when the principal may not see the row (avoid leaking existence)."""
    if not can_access(principal, upstream):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="upstream not found")


@router.get("", response_model=list[UpstreamRead])
def list_upstreams(
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> list[UpstreamRead]:
    """List upstream servers visible to the caller (Layer-1 filtered)."""
    rows = session.execute(select(UpstreamServer).where(visible_clause(principal, UpstreamServer))).scalars().all()
    return [_to_read(row) for row in rows]


@router.get("/{upstream_id}", response_model=UpstreamRead)
def get_upstream(
    upstream_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> UpstreamRead:
    """Fetch a single upstream (404 if not visible)."""
    upstream = _get_upstream_or_404(session, upstream_id)
    _require_access(principal, upstream)
    return _to_read(upstream)


@router.post("", response_model=UpstreamRead, status_code=status.HTTP_201_CREATED)
def create_upstream(
    payload: UpstreamCreate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> UpstreamRead:
    """Register an upstream owned by the caller, encrypting any auth secret."""
    if not authorize(principal, "upstreams.create", payload.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: upstreams.create")

    auth_config_encrypted = None
    if payload.auth_type in _SECRET_AUTH_TYPES:
        auth_config_encrypted = _encrypt_secret(payload.auth_secret)

    upstream = UpstreamServer(
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        team_id=payload.team_id,
        owner_email=principal.email,
        visibility=payload.visibility,
        enabled=payload.enabled,
        transport=payload.transport,
        url=payload.url,
        auth_type=payload.auth_type,
        auth_config_encrypted=auth_config_encrypted,
        config=payload.config,
        config_version=1,
    )
    session.add(upstream)
    session.flush()
    # Upstreams may be shared by many virtual servers -> flush everything.
    notify_config_change(session, None)
    session.commit()
    session.refresh(upstream)
    return _to_read(upstream)


@router.patch("/{upstream_id}", response_model=UpstreamRead)
def update_upstream(
    upstream_id: str,
    payload: UpstreamUpdate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> UpstreamRead:
    """Patch an upstream; re-encrypts secrets and broadcasts a wildcard NOTIFY."""
    upstream = _get_upstream_or_404(session, upstream_id)
    _require_access(principal, upstream)
    if not authorize(principal, "upstreams.update", upstream.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: upstreams.update")

    fields = payload.model_dump(exclude_unset=True)
    # ``auth_secret`` is virtual: it never maps to a column directly.
    secret_supplied = "auth_secret" in fields
    secret = fields.pop("auth_secret", None)

    for key, value in fields.items():
        setattr(upstream, key, value)

    # Recompute encrypted credentials when either the auth_type or secret changed.
    effective_auth_type = upstream.auth_type
    if effective_auth_type in _SECRET_AUTH_TYPES:
        if secret_supplied:
            upstream.auth_config_encrypted = _encrypt_secret(secret)
    else:
        # Auth type no longer requires a secret -> clear any stored credential.
        upstream.auth_config_encrypted = None

    upstream.config_version += 1
    session.flush()
    notify_config_change(session, None)
    session.commit()
    session.refresh(upstream)
    return _to_read(upstream)


@router.delete("/{upstream_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upstream(
    upstream_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> None:
    """Delete an upstream and broadcast a wildcard NOTIFY to flush dependents."""
    upstream = _get_upstream_or_404(session, upstream_id)
    _require_access(principal, upstream)
    if not authorize(principal, "upstreams.delete", upstream.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: upstreams.delete")

    session.delete(upstream)
    notify_config_change(session, None)
    session.commit()
