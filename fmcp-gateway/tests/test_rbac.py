"""Pure-logic deny-path tests for the two-layer authorization engine.

These need no database — they pin the ported ContextForge semantics so a refactor
can't silently loosen them.
"""

from __future__ import annotations

from dataclasses import dataclass

from fmcp_gateway.auth import authorize, can_access, visible_clause
from fmcp_gateway.auth.identity import Principal, normalize_token_teams, resolve_session_teams


@dataclass
class Row:
    owner_email: str
    team_id: str | None
    visibility: str


# --- normalize_token_teams (API/PAT) -------------------------------------------------
def test_pat_missing_teams_is_public_only_even_for_admin():
    assert normalize_token_teams({}, is_admin=True) == []
    assert normalize_token_teams({}, is_admin=False) == []


def test_pat_null_teams_admin_bypass_only_for_admin():
    assert normalize_token_teams({"teams": None}, is_admin=True) is None
    assert normalize_token_teams({"teams": None}, is_admin=False) == []


def test_pat_explicit_teams_passthrough():
    assert normalize_token_teams({"teams": ["t1"]}, is_admin=False) == ["t1"]


# --- resolve_session_teams (session) -------------------------------------------------
def test_session_db_admin_bypasses_regardless_of_claim():
    assert resolve_session_teams(["t1"], db_is_admin=True, db_team_ids=["t2"]) is None


def test_session_missing_claim_uses_db_membership():
    assert resolve_session_teams(None, db_is_admin=False, db_team_ids=["t1", "t2"]) == ["t1", "t2"]


def test_session_claim_narrows_to_intersection():
    assert resolve_session_teams(["t1", "t9"], db_is_admin=False, db_team_ids=["t1", "t2"]) == ["t1"]


def test_session_revoked_claim_fails_closed():
    assert resolve_session_teams(["t9"], db_is_admin=False, db_team_ids=["t1"]) == []


# --- authorize (Layer 2) -------------------------------------------------------------
def test_platform_admin_can_do_anything():
    p = Principal(email="a@x", is_admin=True, teams=None)
    assert authorize(p, "servers.delete", team_id="t1")


def test_viewer_cannot_delete_servers():
    p = Principal(email="v@x", teams=["t1"], team_roles={"t1": "viewer"})
    assert authorize(p, "servers.read", "t1")
    assert not authorize(p, "servers.delete", "t1")


def test_developer_in_other_team_denied():
    p = Principal(email="d@x", teams=["t1"], team_roles={"t1": "developer"})
    assert not authorize(p, "servers.update", team_id="t2")


def test_no_membership_denied():
    p = Principal(email="n@x", teams=[], team_roles={})
    assert not authorize(p, "tools.execute", "t1")


# --- can_access / visible_clause (Layer 1) -------------------------------------------
def test_public_row_visible_to_anyone():
    p = Principal(email="x@x", teams=[], team_roles={})
    assert can_access(p, Row("other@x", "t9", "public"))


def test_team_row_requires_membership_scope():
    p = Principal(email="x@x", teams=["t1"], team_roles={"t1": "viewer"})
    assert can_access(p, Row("other@x", "t1", "team"))
    assert not can_access(p, Row("other@x", "t2", "team"))


def test_owner_sees_own_private_row():
    p = Principal(email="me@x", teams=[], team_roles={})
    assert can_access(p, Row("me@x", None, "private"))
    assert not can_access(p, Row("someone@x", None, "private"))


def test_admin_bypass_visible_clause_is_true():
    p = Principal(email="a@x", is_admin=True, teams=None)
    assert visible_clause(p, Row) is True
