"""RBAC middleware enforcing the two-layer model on the data-plane request path.

Each virtual server is built with its own ``RBACMiddleware`` instance carrying that
server's ownership metadata, so it can answer:

- **Server access (Layer 1):** may this principal use this virtual server at all?
- **Tool visibility (Layer 1):** which tools may they list? (tags / per-tool scope)
- **Tool execution (Layer 2):** do they hold ``tools.execute``?

The principal is built per request from the validated token + DB memberships and
cached on the FastMCP context state to avoid repeat lookups within a request.

Hook names target ``fastmcp>=3.4`` (``Middleware`` with ``on_list_tools`` /
``on_call_tool`` / ``on_message``); verify against the installed version.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..auth import authorize, can_access
from ..auth.identity import Principal
from ..auth.loader import build_principal_async
from ..db.base import async_session

try:  # pragma: no cover
    from fastmcp.exceptions import ToolError
    from fastmcp.server.middleware import Middleware, MiddlewareContext
except Exception:  # noqa: BLE001
    Middleware = object  # type: ignore
    MiddlewareContext = object  # type: ignore

    class ToolError(Exception):  # type: ignore
        ...


@dataclass
class ServerMeta:
    """Ownership/visibility snapshot of the virtual server this middleware guards."""

    id: str
    owner_email: str
    team_id: str | None
    visibility: str


class RBACMiddleware(Middleware):  # type: ignore[misc]
    def __init__(self, server: ServerMeta) -> None:
        self.server = server

    # --- principal resolution -------------------------------------------------
    async def _principal(self, context: "MiddlewareContext") -> Principal:
        state = getattr(context, "fastmcp_context", None)
        cached = getattr(state, "_fmcp_principal", None) if state else None
        if cached is not None:
            return cached

        token = getattr(context, "access_token", None) or getattr(state, "access_token", None)
        claims = dict(getattr(token, "claims", {}) or {})
        email = claims.get("email") or claims.get("sub") or ""
        token_type = claims.get("token_type", "session")

        async with async_session() as session:
            principal = await build_principal_async(session, email, claims, token_type)

        if state is not None:
            state._fmcp_principal = principal  # noqa: SLF001 - intentional per-request cache
        return principal

    def _check_server_access(self, principal: Principal) -> None:
        if not can_access(principal, self.server):  # type: ignore[arg-type]
            raise ToolError("forbidden: no access to this server")

    # --- hooks ----------------------------------------------------------------
    async def on_list_tools(self, context: "MiddlewareContext", call_next):  # type: ignore[override]
        principal = await self._principal(context)
        self._check_server_access(principal)
        tools = await call_next(context)
        if not authorize(principal, "tools.read", self.server.team_id):
            return []
        return tools

    async def on_call_tool(self, context: "MiddlewareContext", call_next):  # type: ignore[override]
        principal = await self._principal(context)
        self._check_server_access(principal)
        if not authorize(principal, "tools.execute", self.server.team_id):
            raise ToolError("forbidden: tools.execute required")
        return await call_next(context)

    async def on_message(self, context: "MiddlewareContext", call_next):  # type: ignore[override]
        # Coarse gate on every message so resources/prompts are covered too.
        principal = await self._principal(context)
        self._check_server_access(principal)
        return await call_next(context)
