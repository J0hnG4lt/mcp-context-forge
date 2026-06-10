"""Two-layer authorization engine (visibility scoping + role-based permissions).

This package is framework-independent and is shared by the data plane (FastMCP
middleware) and the control plane (FastAPI dependencies).
"""

from .identity import Principal, normalize_token_teams, resolve_session_teams
from .permissions import PERMISSIONS, ROLE_PERMISSIONS, role_permissions
from .rbac import authorize, can_access, visible_clause

__all__ = [
    "Principal",
    "normalize_token_teams",
    "resolve_session_teams",
    "PERMISSIONS",
    "ROLE_PERMISSIONS",
    "role_permissions",
    "authorize",
    "can_access",
    "visible_clause",
]
