"""Virtual server CRUD and server<->upstream link management.

Authorization model:

- **LIST** is filtered by :func:`visible_clause` (Layer 1) — callers only see rows
  they are allowed to see; no row leaks via a 403.
- **READ** loads the row then gates on :func:`can_access`.
- **CREATE** requires ``servers.create`` in the target team (``team_id`` from the
  body) and stamps ``owner_email`` from the authenticated principal — never the
  client.
- **UPDATE/DELETE** require BOTH :func:`can_access` (you can see it) and the
  matching action permission. Updates bump ``config_version`` and emit a Postgres
  ``NOTIFY`` for the affected server so data-plane replicas invalidate precisely.
- **ATTACH/DETACH** upstream requires the caller to ``can_access`` *both* the
  virtual server and the upstream being linked.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...auth import Principal, authorize, can_access, visible_clause
from ...db.base import get_sync_session
from ...db.models import ServerUpstream, UpstreamServer, VirtualServer
from ..deps import get_principal
from ..notify import notify_config_change
from ..schemas import ServerCreate, ServerRead, ServerUpdate, ServerUpstreamCreate, ServerUpstreamRead

router = APIRouter(prefix="/servers", tags=["servers"])


def _get_server_or_404(session: Session, server_id: str) -> VirtualServer:
    """Load a virtual server by id or raise 404."""
    server = session.get(VirtualServer, server_id)
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="server not found")
    return server


def _require_access(principal: Principal, server: VirtualServer) -> None:
    """Raise 404 when the principal may not even see the row (avoid leaking existence)."""
    if not can_access(principal, server):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="server not found")


@router.get("", response_model=list[ServerRead])
def list_servers(
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> list[VirtualServer]:
    """List virtual servers visible to the caller (Layer-1 filtered)."""
    rows = session.execute(select(VirtualServer).where(visible_clause(principal, VirtualServer))).scalars().all()
    return list(rows)


@router.get("/{server_id}", response_model=ServerRead)
def get_server(
    server_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> VirtualServer:
    """Fetch a single virtual server (404 if not visible)."""
    server = _get_server_or_404(session, server_id)
    _require_access(principal, server)
    return server


@router.post("", response_model=ServerRead, status_code=status.HTTP_201_CREATED)
def create_server(
    payload: ServerCreate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> VirtualServer:
    """Create a virtual server owned by the caller in the target team."""
    if not authorize(principal, "servers.create", payload.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: servers.create")

    server = VirtualServer(
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        team_id=payload.team_id,
        owner_email=principal.email,
        visibility=payload.visibility,
        enabled=payload.enabled,
        config=payload.config,
        oauth_config=payload.oauth_config,
        config_version=1,
    )
    session.add(server)
    session.flush()
    notify_config_change(session, server.id)
    session.commit()
    session.refresh(server)
    return server


@router.patch("/{server_id}", response_model=ServerRead)
def update_server(
    server_id: str,
    payload: ServerUpdate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> VirtualServer:
    """Patch a virtual server; bumps ``config_version`` and notifies the data plane."""
    server = _get_server_or_404(session, server_id)
    _require_access(principal, server)
    if not authorize(principal, "servers.update", server.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: servers.update")

    fields = payload.model_dump(exclude_unset=True)
    for key, value in fields.items():
        setattr(server, key, value)
    server.config_version += 1

    session.flush()
    notify_config_change(session, server.id)
    session.commit()
    session.refresh(server)
    return server


@router.delete("/{server_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_server(
    server_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> None:
    """Delete a virtual server and notify the data plane to drop its cache entry."""
    server = _get_server_or_404(session, server_id)
    _require_access(principal, server)
    if not authorize(principal, "servers.delete", server.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: servers.delete")

    session.delete(server)
    notify_config_change(session, server_id)
    session.commit()


# --------------------------------------------------------------------------- #
# Server <-> upstream links
# --------------------------------------------------------------------------- #
@router.get("/{server_id}/upstreams", response_model=list[ServerUpstreamRead])
def list_server_upstreams(
    server_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> list[ServerUpstream]:
    """List upstreams attached to a virtual server (caller must see the server)."""
    server = _get_server_or_404(session, server_id)
    _require_access(principal, server)
    rows = session.execute(select(ServerUpstream).where(ServerUpstream.virtual_server_id == server_id)).scalars().all()
    return list(rows)


@router.post("/{server_id}/upstreams", response_model=ServerUpstreamRead, status_code=status.HTTP_201_CREATED)
def attach_upstream(
    server_id: str,
    payload: ServerUpstreamCreate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> ServerUpstream:
    """Attach an upstream to a virtual server.

    The caller must be able to access (Layer 1) and update (Layer 2) the virtual
    server, and must be able to access the upstream being linked.
    """
    server = _get_server_or_404(session, server_id)
    _require_access(principal, server)
    if not authorize(principal, "servers.update", server.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: servers.update")

    upstream = session.get(UpstreamServer, payload.upstream_id)
    if upstream is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="upstream not found")
    if not can_access(principal, upstream):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="upstream not found")

    link = ServerUpstream(
        virtual_server_id=server_id,
        upstream_id=payload.upstream_id,
        namespace=payload.namespace,
        tool_include_tags=payload.tool_include_tags,
        tool_exclude_tags=payload.tool_exclude_tags,
    )
    session.add(link)
    server.config_version += 1

    session.flush()
    notify_config_change(session, server_id)
    session.commit()
    session.refresh(link)
    return link


@router.delete("/{server_id}/upstreams/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def detach_upstream(
    server_id: str,
    link_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> None:
    """Detach an upstream from a virtual server and notify the data plane."""
    server = _get_server_or_404(session, server_id)
    _require_access(principal, server)
    if not authorize(principal, "servers.update", server.team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: servers.update")

    link = session.get(ServerUpstream, link_id)
    if link is None or link.virtual_server_id != server_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="link not found")

    session.delete(link)
    server.config_version += 1

    session.flush()
    notify_config_change(session, server_id)
    session.commit()
