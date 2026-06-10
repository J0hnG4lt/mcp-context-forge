"""Permission registry and built-in role -> permission mapping.

Mirrors ContextForge's built-in roles. ``platform_admin`` is handled as a wildcard
in :mod:`rbac` (global super-user via ``User.is_platform_admin``) and is not listed
here because it is not a team-scoped role.
"""

from __future__ import annotations

# Canonical permission strings (action-level, Layer 2).
PERMISSIONS: frozenset[str] = frozenset(
    {
        # Virtual servers
        "servers.create",
        "servers.read",
        "servers.update",
        "servers.delete",
        # Upstream MCP servers / gateways
        "upstreams.create",
        "upstreams.read",
        "upstreams.update",
        "upstreams.delete",
        # Tools at the data plane
        "tools.read",
        "tools.execute",
        # Teams
        "teams.read",
        "teams.update",
        "teams.delete",
        "teams.manage_members",
        # Tokens
        "tokens.create",
        "tokens.read",
        "tokens.revoke",
        # Users
        "users.read",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "team_admin": frozenset(
        {
            "servers.create",
            "servers.read",
            "servers.update",
            "servers.delete",
            "upstreams.create",
            "upstreams.read",
            "upstreams.update",
            "upstreams.delete",
            "tools.read",
            "tools.execute",
            "teams.read",
            "teams.update",
            "teams.manage_members",
            "tokens.create",
            "tokens.read",
            "tokens.revoke",
            "users.read",
        }
    ),
    "developer": frozenset(
        {
            "servers.create",
            "servers.read",
            "servers.update",
            "upstreams.create",
            "upstreams.read",
            "upstreams.update",
            "tools.read",
            "tools.execute",
            "teams.read",
            "tokens.create",
            "tokens.read",
        }
    ),
    "viewer": frozenset(
        {
            "servers.read",
            "upstreams.read",
            "tools.read",
            "tools.execute",
            "teams.read",
        }
    ),
}


def role_permissions(role: str) -> frozenset[str]:
    """Return the permission set for a team role (empty for unknown roles)."""
    return ROLE_PERMISSIONS.get(role, frozenset())
