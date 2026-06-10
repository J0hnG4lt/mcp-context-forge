"""Identity resolution — the ported ContextForge token-scoping semantics.

``Principal`` is the authenticated caller as both planes see it:

- ``teams``   : Layer-1 visibility scope. ``None`` means ADMIN BYPASS (see all).
                ``[]`` means public-only. A list narrows to those team ids.
- ``team_roles``: Layer-2 authorization input — DB-derived role per team. This is
                *independent* of ``teams`` narrowing (a session token may narrow
                visibility without changing which roles are evaluated).
- ``is_admin``: global platform admin.

Two entry points mirror ContextForge exactly:

- ``normalize_token_teams`` for API / legacy / PAT tokens (JWT/claim is authority).
- ``resolve_session_teams`` for session tokens (DB is authority, claim narrows).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Principal:
    email: str
    is_admin: bool = False
    teams: list[str] | None = None  # None = admin bypass; [] = public-only
    team_roles: dict[str, str] = field(default_factory=dict)  # team_id -> role
    token_type: str = "session"  # 'pat' | 'session'
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def admin_bypass(self) -> bool:
        return self.is_admin and self.teams is None


def normalize_token_teams(claims: dict[str, Any], is_admin: bool) -> list[str] | None:
    """API/legacy/PAT tokens: the ``teams`` claim is the sole authority.

    | teams state    | is_admin=True | is_admin=False |
    |----------------|---------------|----------------|
    | key MISSING    | []            | []             |
    | teams: null    | None (bypass) | []             |
    | teams: []      | []            | []             |
    | teams: [t1]    | [t1]          | [t1]           |
    """
    if "teams" not in claims:
        return []
    value = claims["teams"]
    if value is None:
        return None if is_admin else []
    if isinstance(value, list):
        return list(value)
    # Defensive: unexpected type -> fail closed to public-only.
    return []


def resolve_session_teams(
    claim_teams: Any,
    db_is_admin: bool,
    db_team_ids: list[str],
) -> list[str] | None:
    """Session tokens: DB membership is authority; the JWT ``teams`` claim only narrows.

    | claim teams       | db admin | result                  |
    |-------------------|----------|-------------------------|
    | any               | yes      | None (admin bypass)     |
    | missing/null/[]   | no       | db_team_ids             |
    | [t1]              | no       | intersection(claim, db) |
    | [revoked]         | no       | [] (fail-closed)        |
    """
    if db_is_admin:
        return None
    if claim_teams is None or claim_teams == [] or not isinstance(claim_teams, list):
        return list(db_team_ids)
    db_set = set(db_team_ids)
    return [t for t in claim_teams if t in db_set]
