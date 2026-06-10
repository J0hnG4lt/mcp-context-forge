"""Pydantic v2 request/response models for the control-plane REST API.

Conventions:

- ``*Create`` models carry only client-supplied fields; server-derived fields
  (``id``, ``owner_email``, ``config_version``, timestamps) are never accepted
  from the client.
- ``*Update`` models are fully optional (PATCH semantics).
- ``*Read`` models are response shapes. Secrets (upstream auth config, token
  hashes) are **never** included in any read model.
- ``TokenCreateResult`` returns the freshly generated plaintext token exactly once.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Visibility = Literal["private", "team", "public"]
TransportType = Literal["http", "sse", "stdio"]
AuthType = Literal["none", "bearer", "oauth", "headers", "passthrough"]
TeamRole = Literal["team_admin", "developer", "viewer"]


# --------------------------------------------------------------------------- #
# Virtual servers
# --------------------------------------------------------------------------- #
class ServerCreate(BaseModel):
    """Payload to create a virtual server."""

    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    team_id: str | None = None
    visibility: Visibility = "private"
    enabled: bool = True
    config: dict[str, Any] = Field(default_factory=dict)
    oauth_config: dict[str, Any] | None = None


class ServerUpdate(BaseModel):
    """Partial update for a virtual server (PATCH semantics)."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    team_id: str | None = None
    visibility: Visibility | None = None
    enabled: bool | None = None
    config: dict[str, Any] | None = None
    oauth_config: dict[str, Any] | None = None


class ServerRead(BaseModel):
    """Virtual server response shape."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    description: str | None
    team_id: str | None
    owner_email: str
    visibility: Visibility
    enabled: bool
    config: dict[str, Any]
    oauth_config: dict[str, Any] | None
    config_version: int
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------- #
# Server <-> upstream links
# --------------------------------------------------------------------------- #
class ServerUpstreamCreate(BaseModel):
    """Attach an upstream to a virtual server, with optional tool curation."""

    upstream_id: str
    namespace: str | None = None
    tool_include_tags: list[str] | None = None
    tool_exclude_tags: list[str] | None = None


class ServerUpstreamRead(BaseModel):
    """Server/upstream link response shape."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    virtual_server_id: str
    upstream_id: str
    namespace: str | None
    tool_include_tags: list[str] | None
    tool_exclude_tags: list[str] | None


# --------------------------------------------------------------------------- #
# Upstream servers
# --------------------------------------------------------------------------- #
class UpstreamCreate(BaseModel):
    """Payload to register an upstream MCP server / gateway.

    ``auth_secret`` holds the raw credential material (e.g. ``{"token": "..."}``
    for bearer, ``{"headers": {...}}`` for headers, OAuth client config for oauth).
    It is encrypted into ``auth_config_encrypted`` server-side and never returned.
    """

    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    team_id: str | None = None
    visibility: Visibility = "private"
    enabled: bool = True
    transport: TransportType = "http"
    url: str | None = None
    auth_type: AuthType = "none"
    auth_secret: dict[str, Any] | None = None
    config: dict[str, Any] = Field(default_factory=dict)


class UpstreamUpdate(BaseModel):
    """Partial update for an upstream server (PATCH semantics)."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    team_id: str | None = None
    visibility: Visibility | None = None
    enabled: bool | None = None
    transport: TransportType | None = None
    url: str | None = None
    auth_type: AuthType | None = None
    auth_secret: dict[str, Any] | None = None
    config: dict[str, Any] | None = None


class UpstreamRead(BaseModel):
    """Upstream server response shape. Secrets are deliberately omitted.

    ``has_auth_config`` indicates whether encrypted credentials are present without
    revealing them.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    description: str | None
    team_id: str | None
    owner_email: str
    visibility: Visibility
    enabled: bool
    transport: TransportType
    url: str | None
    auth_type: AuthType
    has_auth_config: bool = False
    config: dict[str, Any]
    config_version: int
    created_at: datetime


# --------------------------------------------------------------------------- #
# Teams + memberships
# --------------------------------------------------------------------------- #
class TeamCreate(BaseModel):
    """Payload to create a team."""

    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255)


class TeamUpdate(BaseModel):
    """Partial update for a team."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: str | None = Field(default=None, min_length=1, max_length=255)


class TeamRead(BaseModel):
    """Team response shape."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    created_at: datetime


class MembershipCreate(BaseModel):
    """Add (or upsert) a user into a team with a role."""

    user_id: str
    role: TeamRole


class MembershipUpdate(BaseModel):
    """Change a member's role."""

    role: TeamRole


class MembershipRead(BaseModel):
    """Team membership response shape."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    team_id: str
    user_id: str
    role: TeamRole
    created_at: datetime


# --------------------------------------------------------------------------- #
# Personal access tokens
# --------------------------------------------------------------------------- #
class TokenCreate(BaseModel):
    """Payload to mint a personal access token for the current user.

    ``teams`` follows the Layer-1 narrowing convention: ``None`` follows DB
    membership, ``[]`` is public-only, ``[ids]`` restricts to those teams.
    """

    name: str = Field(..., min_length=1, max_length=255)
    teams: list[str] | None = None
    is_admin_token: bool = False
    expires_at: datetime | None = None


class TokenRead(BaseModel):
    """PAT metadata response shape. The token hash and plaintext are never shown."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    name: str
    teams: list[str] | None
    is_admin_token: bool
    expires_at: datetime | None
    revoked: bool
    created_at: datetime


class TokenCreateResult(TokenRead):
    """Returned once on creation, carrying the plaintext token (shown a single time)."""

    token: str
