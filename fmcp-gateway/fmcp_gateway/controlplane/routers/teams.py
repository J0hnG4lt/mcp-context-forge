"""Team CRUD and membership management.

Visibility: a principal sees teams they belong to; platform admins see all. Team
mutation (rename) requires ``teams.update`` within that team; deletion is restricted
to platform admins (no team role grants ``teams.delete``). Creating a team has no
pre-existing team context, so it is likewise a platform-admin operation.

Membership management requires ``teams.manage_members`` within the target team.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...auth import Principal, authorize
from ...db.base import get_sync_session
from ...db.models import Team, TeamMembership, User
from ..deps import get_principal
from ..schemas import MembershipCreate, MembershipRead, MembershipUpdate, TeamCreate, TeamRead, TeamUpdate

router = APIRouter(prefix="/teams", tags=["teams"])


def _visible_team_ids(principal: Principal) -> set[str]:
    """Team ids the principal may see (membership-derived)."""
    ids = set(principal.team_roles.keys())
    if principal.teams:
        ids |= set(principal.teams)
    return ids


def _get_team_or_404(session: Session, team_id: str) -> Team:
    """Load a team by id or raise 404."""
    team = session.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="team not found")
    return team


def _require_visible(principal: Principal, team_id: str) -> None:
    """Raise 404 when the principal cannot see the team (avoid leaking existence)."""
    if principal.admin_bypass:
        return
    if team_id not in _visible_team_ids(principal):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="team not found")


@router.get("", response_model=list[TeamRead])
def list_teams(
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> list[Team]:
    """List teams visible to the caller (all teams for platform admins)."""
    stmt = select(Team)
    if not principal.admin_bypass:
        visible = _visible_team_ids(principal)
        if not visible:
            return []
        stmt = stmt.where(Team.id.in_(visible))
    return list(session.execute(stmt).scalars().all())


@router.get("/{team_id}", response_model=TeamRead)
def get_team(
    team_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> Team:
    """Fetch a single team (404 if not visible)."""
    team = _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    return team


@router.post("", response_model=TeamRead, status_code=status.HTTP_201_CREATED)
def create_team(
    payload: TeamCreate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> Team:
    """Create a team (platform admins only — no pre-existing team scope)."""
    if not principal.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: teams.create")

    team = Team(name=payload.name, slug=payload.slug)
    session.add(team)
    session.commit()
    session.refresh(team)
    return team


@router.patch("/{team_id}", response_model=TeamRead)
def update_team(
    team_id: str,
    payload: TeamUpdate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> Team:
    """Rename a team (requires ``teams.update`` within the team)."""
    team = _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    if not authorize(principal, "teams.update", team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: teams.update")

    fields = payload.model_dump(exclude_unset=True)
    for key, value in fields.items():
        setattr(team, key, value)
    session.commit()
    session.refresh(team)
    return team


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(
    team_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> None:
    """Delete a team (requires ``teams.delete`` — effectively platform admin)."""
    team = _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    if not authorize(principal, "teams.delete", team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: teams.delete")

    session.delete(team)
    session.commit()


# --------------------------------------------------------------------------- #
# Memberships
# --------------------------------------------------------------------------- #
@router.get("/{team_id}/members", response_model=list[MembershipRead])
def list_members(
    team_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> list[TeamMembership]:
    """List members of a team (caller must be able to see the team)."""
    _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    rows = session.execute(select(TeamMembership).where(TeamMembership.team_id == team_id)).scalars().all()
    return list(rows)


@router.post("/{team_id}/members", response_model=MembershipRead, status_code=status.HTTP_201_CREATED)
def add_member(
    team_id: str,
    payload: MembershipCreate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> TeamMembership:
    """Add (or upsert) a member with a role (requires ``teams.manage_members``)."""
    _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    if not authorize(principal, "teams.manage_members", team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: teams.manage_members")

    user = session.get(User, payload.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")

    membership = session.execute(
        select(TeamMembership).where(
            TeamMembership.team_id == team_id,
            TeamMembership.user_id == payload.user_id,
        )
    ).scalar_one_or_none()
    if membership is None:
        membership = TeamMembership(team_id=team_id, user_id=payload.user_id, role=payload.role)
        session.add(membership)
    else:
        membership.role = payload.role

    session.commit()
    session.refresh(membership)
    return membership


@router.patch("/{team_id}/members/{user_id}", response_model=MembershipRead)
def update_member(
    team_id: str,
    user_id: str,
    payload: MembershipUpdate,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> TeamMembership:
    """Change a member's role (requires ``teams.manage_members``)."""
    _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    if not authorize(principal, "teams.manage_members", team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: teams.manage_members")

    membership = session.execute(
        select(TeamMembership).where(
            TeamMembership.team_id == team_id,
            TeamMembership.user_id == user_id,
        )
    ).scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="membership not found")

    membership.role = payload.role
    session.commit()
    session.refresh(membership)
    return membership


@router.delete("/{team_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    team_id: str,
    user_id: str,
    principal: Principal = Depends(get_principal),
    session: Session = Depends(get_sync_session),
) -> None:
    """Remove a member from a team (requires ``teams.manage_members``)."""
    _get_team_or_404(session, team_id)
    _require_visible(principal, team_id)
    if not authorize(principal, "teams.manage_members", team_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="permission denied: teams.manage_members")

    membership = session.execute(
        select(TeamMembership).where(
            TeamMembership.team_id == team_id,
            TeamMembership.user_id == user_id,
        )
    ).scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="membership not found")

    session.delete(membership)
    session.commit()
