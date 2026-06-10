"""Runtime registry: assemble & cache a FastMCP app per virtual server.

This is the layer that makes FastMCP behave like ContextForge's DB-driven runtime.
Apps are cached by ``(server_id, config_version)``; a Postgres ``NOTIFY`` on config
change invalidates the entry on every replica (see :mod:`app`).
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..config import get_settings
from ..crypto import decrypt
from ..db.base import async_session
from ..db.models import UpstreamServer, VirtualServer
from .middleware import RBACMiddleware, ServerMeta
from .verifiers import build_auth

try:  # pragma: no cover
    from fastmcp import FastMCP
    from fastmcp.client.auth import BearerAuth
    from fastmcp.server import create_proxy
    from fastmcp.server.providers.proxy import ProxyClient
except Exception:  # noqa: BLE001
    FastMCP = BearerAuth = create_proxy = ProxyClient = None  # type: ignore


def _upstream_client(upstream: UpstreamServer):
    """Build a proxy client for one upstream, honouring its auth_type.

    - bearer    : static token from encrypted config
    - headers   : static headers from encrypted config
    - oauth     : full OAuth client flow (cached tokens) handled by FastMCP
    - passthrough: forward the caller's inbound Authorization header upstream
    - none      : anonymous
    """
    cfg = {}
    if upstream.auth_config_encrypted:
        cfg = json.loads(decrypt(upstream.auth_config_encrypted))

    if upstream.auth_type == "passthrough":
        # ProxyClient forwards the inbound Authorization header to the upstream.
        return ProxyClient(upstream.url)
    if upstream.auth_type == "bearer":
        return ProxyClient(upstream.url, auth=BearerAuth(cfg["token"]))
    if upstream.auth_type == "headers":
        return ProxyClient(upstream.url, headers=cfg.get("headers", {}))
    if upstream.auth_type == "oauth":
        return ProxyClient(upstream.url, auth="oauth")
    return ProxyClient(upstream.url)


class VirtualServerRegistry:
    def __init__(self) -> None:
        # server_id -> (config_version, asgi_app)
        self._cache: dict[str, tuple[int, object]] = {}

    def invalidate(self, server_id: str) -> None:
        self._cache.pop(server_id, None)

    def invalidate_all(self) -> None:
        self._cache.clear()

    async def _load(self, server_id: str) -> tuple[VirtualServer, list[UpstreamServer]] | None:
        async with async_session() as session:
            server = (
                await session.execute(
                    select(VirtualServer)
                    .where(VirtualServer.id == server_id)
                    .options(selectinload(VirtualServer.upstream_links))
                )
            ).scalar_one_or_none()
            if server is None or not server.enabled:
                return None
            upstream_ids = [link.upstream_id for link in server.upstream_links]
            upstreams = []
            if upstream_ids:
                upstreams = list(
                    (
                        await session.execute(
                            select(UpstreamServer).where(
                                UpstreamServer.id.in_(upstream_ids), UpstreamServer.enabled.is_(True)
                            )
                        )
                    ).scalars()
                )
            return server, upstreams

    def _build(self, server: VirtualServer, upstreams: list[UpstreamServer]):
        settings = get_settings()
        mcp = FastMCP(name=server.name, auth=build_auth(settings))

        by_id = {u.id: u for u in upstreams}
        for link in server.upstream_links:
            upstream = by_id.get(link.upstream_id)
            if upstream is None:
                continue
            proxy = create_proxy(_upstream_client(upstream))
            mcp.mount(proxy, namespace=link.namespace or upstream.slug)

        mcp.add_middleware(
            RBACMiddleware(
                ServerMeta(
                    id=server.id,
                    owner_email=server.owner_email,
                    team_id=server.team_id,
                    visibility=server.visibility,
                )
            )
        )
        return mcp.http_app()

    async def get_app(self, server_id: str):
        loaded = await self._load(server_id)
        if loaded is None:
            return None
        server, upstreams = loaded

        cached = self._cache.get(server_id)
        if cached and cached[0] == server.config_version:
            return cached[1]

        app = self._build(server, upstreams)
        self._cache[server_id] = (server.config_version, app)
        return app


registry = VirtualServerRegistry()
