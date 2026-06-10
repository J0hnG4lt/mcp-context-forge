"""Build a :class:`Principal` from an authenticated identity + the DB.

This is the join point between token claims (Layer 1 input) and DB memberships
(Layer 2 input). It is deliberately sync and async friendly: pass either a sync
``Session`` or an async result of the membership query.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from ..db.models import TeamMembership, User
from .identity import Principal, normalize_token_teams, resolve_session_teams


def _team_roles(rows: list[TeamMembership]) -> dict[str, str]:
    return {m.team_id: m.role for m in rows}


def build_principal_sync(session: Session, email: str, claims: dict, token_type: str) -> Principal:
    """Resolve a principal using a sync session (control plane)."""
    user = session.execute(select(User).where(User.email == email)).scalar_one_or_none()
    is_admin = bool(user and user.is_platform_admin)
    memberships: list[TeamMembership] = []
    if user:
        memberships = list(
            session.execute(select(TeamMembership).where(TeamMembership.user_id == user.id)).scalars()
        )
    db_team_ids = [m.team_id for m in memberships]

    if token_type == "pat":
        teams = normalize_token_teams(claims, is_admin)
    else:
        teams = resolve_session_teams(claims.get("teams"), is_admin, db_team_ids)

    return Principal(
        email=email,
        is_admin=is_admin,
        teams=teams,
        team_roles=_team_roles(memberships),
        token_type=token_type,
        raw=claims,
    )


async def build_principal_async(session: AsyncSession, email: str, claims: dict, token_type: str) -> Principal:
    """Resolve a principal using an async session (data plane request path)."""
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    is_admin = bool(user and user.is_platform_admin)
    memberships: list[TeamMembership] = []
    if user:
        result = await session.execute(select(TeamMembership).where(TeamMembership.user_id == user.id))
        memberships = list(result.scalars())
    db_team_ids = [m.team_id for m in memberships]

    if token_type == "pat":
        teams = normalize_token_teams(claims, is_admin)
    else:
        teams = resolve_session_teams(claims.get("teams"), is_admin, db_team_ids)

    return Principal(
        email=email,
        is_admin=is_admin,
        teams=teams,
        team_roles=_team_roles(memberships),
        token_type=token_type,
        raw=claims,
    )
