"""Control-plane REST API (FastAPI) consumed by the Admin UI.

CRUD over virtual servers, upstream servers, teams/memberships and personal access
tokens. Every endpoint enforces the same two-layer RBAC engine used by the data
plane, and every write bumps ``config_version`` and emits a Postgres ``NOTIFY`` so
data-plane replicas invalidate their cache without a redeploy.
"""

from __future__ import annotations

from .app import app, create_app

__all__ = ["app", "create_app"]
