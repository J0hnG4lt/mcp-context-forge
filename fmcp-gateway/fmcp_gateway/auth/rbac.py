"""Layer 2 (authorize) + Layer 1 (visibility) decision functions.

Both planes call these. ``authorize`` answers "may this principal do X (in team
T)?"; ``can_access`` / ``visible_clause`` answer "may this principal SEE this row?".
"""

from __future__ import annotations

from typing import Protocol

from sqlalchemy import ColumnElement, or_

from .identity import Principal
from .permissions import role_permissions


class _OwnedRow(Protocol):
    owner_email: str
    team_id: str | None
    visibility: str


def authorize(principal: Principal, permission: str, team_id: str | None = None) -> bool:
    """Return True if the principal holds ``permission`` (optionally within ``team_id``).

    Platform admins pass everything. Otherwise the principal must hold a team role
    that grants the permission. When ``team_id`` is given, only that team's role is
    consulted; when it is ``None`` (e.g. "can create in *some* team"), any held role
    that grants the permission suffices.
    """
    if principal.is_admin:
        return True

    if team_id is not None:
        role = principal.team_roles.get(team_id)
        return bool(role) and permission in role_permissions(role)

    return any(permission in role_permissions(role) for role in principal.team_roles.values())


def can_access(principal: Principal, row: _OwnedRow) -> bool:
    """Layer-1 visibility for a single owned row (server or upstream)."""
    if principal.admin_bypass:
        return True
    if row.visibility == "public":
        return True
    if row.owner_email == principal.email:
        return True
    teams = principal.teams or []
    return row.team_id is not None and row.team_id in teams


def visible_clause(principal: Principal, model: type) -> ColumnElement[bool] | bool:
    """SQLAlchemy filter expressing Layer-1 visibility for list queries.

    Returns ``True`` (no filter) for admin bypass so it can be dropped into a
    ``where(...)`` unconditionally.
    """
    if principal.admin_bypass:
        return True
    clauses = [model.visibility == "public", model.owner_email == principal.email]
    teams = principal.teams or []
    if teams:
        clauses.append(model.team_id.in_(teams))
    return or_(*clauses)
