"""Control-plane API routers, mounted under ``/api`` by :func:`create_app`.

Each module owns one resource family and enforces the shared two-layer RBAC engine:

- ``servers``   : virtual server CRUD + upstream attach/detach.
- ``upstreams`` : upstream MCP server CRUD (with credential encryption at rest).
- ``teams``     : team CRUD + membership management.
- ``tokens``    : personal access tokens for the current user.
"""

from __future__ import annotations

from . import servers, teams, tokens, upstreams

__all__ = ["servers", "upstreams", "teams", "tokens"]
