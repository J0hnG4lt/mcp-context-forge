"""Data-plane parent app: dispatch /servers/{id}/mcp to the right FastMCP instance.

A thin Starlette router resolves the virtual server by slug/id and forwards the
request into the cached FastMCP ASGI sub-app. A background task LISTENs on the
Postgres NOTIFY channel and invalidates the registry cache when the control plane
mutates config, so all replicas converge without redeploys.
"""

from __future__ import annotations

import asyncio
import contextlib

from sqlalchemy import select
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..config import get_settings
from ..db.base import async_session
from ..db.models import VirtualServer
from .registry import registry


async def _resolve_id(slug_or_id: str) -> str | None:
    async with async_session() as session:
        row = (
            await session.execute(
                select(VirtualServer.id).where(
                    (VirtualServer.slug == slug_or_id) | (VirtualServer.id == slug_or_id)
                )
            )
        ).scalar_one_or_none()
        return row


async def dispatch_mcp(request: Request) -> Response:
    server_id = await _resolve_id(request.path_params["server"])
    if server_id is None:
        return JSONResponse({"error": "not_found"}, status_code=404)
    app = await registry.get_app(server_id)
    if app is None:
        return JSONResponse({"error": "server_disabled_or_missing"}, status_code=404)
    # Hand off to the FastMCP sub-app's ASGI interface.
    await app(request.scope, request.receive, request._send)  # type: ignore[attr-defined]
    return Response()


async def protected_resource_metadata(request: Request) -> Response:
    """RFC 9728 metadata for the virtual server (served by the mounted FastMCP app)."""
    server_id = await _resolve_id(request.path_params["server"])
    if server_id is None:
        return JSONResponse({"error": "not_found"}, status_code=404)
    app = await registry.get_app(server_id)
    if app is None:
        return JSONResponse({"error": "not_found"}, status_code=404)
    await app(request.scope, request.receive, request._send)  # type: ignore[attr-defined]
    return Response()


async def _notify_listener() -> None:
    """LISTEN for config changes and invalidate the registry cache.

    Uses a raw asyncpg connection because SQLAlchemy's async engine does not
    expose LISTEN/NOTIFY directly. Payload is the changed virtual-server id, or
    ``*`` to flush everything.
    """
    import asyncpg

    settings = get_settings()
    dsn = settings.database_url_async.replace("+asyncpg", "")
    conn = await asyncpg.connect(dsn)

    def _on_notify(_conn, _pid, _channel, payload: str) -> None:
        if payload == "*":
            registry.invalidate_all()
        else:
            registry.invalidate(payload)

    await conn.add_listener(settings.config_notify_channel, _on_notify)
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await conn.close()


@contextlib.asynccontextmanager
async def lifespan(_app: Starlette):
    task = asyncio.create_task(_notify_listener())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> Starlette:
    return Starlette(
        routes=[
            Route(
                "/.well-known/oauth-protected-resource/servers/{server}/mcp",
                protected_resource_metadata,
            ),
            Route("/servers/{server}/mcp/{path:path}", dispatch_mcp, methods=["GET", "POST"]),
            Route("/servers/{server}/mcp", dispatch_mcp, methods=["GET", "POST"]),
            Route("/healthz", lambda r: JSONResponse({"status": "ok"})),
        ],
        lifespan=lifespan,
    )


app = create_app()
