"""ORM models — the system of record shared by control and data planes.

Visibility is enum-like: 'private' (owner only), 'team' (members of team_id),
'public' (any authenticated principal). Team roles are 'team_admin' | 'developer'
| 'viewer'. Global super-user is the user-level ``is_platform_admin`` flag.

Every config-bearing table carries ``config_version`` so the data plane can cache
assembled FastMCP instances and invalidate them precisely on change.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    full_name: Mapped[str | None] = mapped_column(String, nullable=True)
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    memberships: Mapped[list["TeamMembership"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String, nullable=False)
    slug: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    memberships: Mapped[list["TeamMembership"]] = relationship(back_populates="team", cascade="all, delete-orphan")


class TeamMembership(Base):
    __tablename__ = "team_memberships"
    __table_args__ = (UniqueConstraint("team_id", "user_id", name="uq_team_user"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String, nullable=False)  # team_admin | developer | viewer
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    team: Mapped[Team] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="memberships")


class VirtualServer(Base):
    """A composed MCP endpoint exposed at /servers/{id}/mcp."""

    __tablename__ = "virtual_servers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String, nullable=False)
    slug: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    team_id: Mapped[str | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    visibility: Mapped[str] = mapped_column(String, default="private", nullable=False)  # private|team|public

    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)  # middleware, tags, transforms
    oauth_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    config_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    upstream_links: Mapped[list["ServerUpstream"]] = relationship(
        back_populates="virtual_server", cascade="all, delete-orphan"
    )


class UpstreamServer(Base):
    """A registered MCP server / gateway the gateway can proxy to."""

    __tablename__ = "upstream_servers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String, nullable=False)
    slug: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    team_id: Mapped[str | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_email: Mapped[str] = mapped_column(String, nullable=False, index=True)
    visibility: Mapped[str] = mapped_column(String, default="private", nullable=False)

    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    transport: Mapped[str] = mapped_column(String, default="http", nullable=False)  # http|sse|stdio
    url: Mapped[str | None] = mapped_column(String, nullable=True)

    # none | bearer | oauth | headers | passthrough (forward caller's bearer upstream)
    auth_type: Mapped[str] = mapped_column(String, default="none", nullable=False)
    auth_config_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)

    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    config_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ServerUpstream(Base):
    """Link a virtual server to an upstream, with optional tool curation."""

    __tablename__ = "server_upstreams"
    __table_args__ = (UniqueConstraint("virtual_server_id", "upstream_id", name="uq_server_upstream"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    virtual_server_id: Mapped[str] = mapped_column(ForeignKey("virtual_servers.id", ondelete="CASCADE"), index=True)
    upstream_id: Mapped[str] = mapped_column(ForeignKey("upstream_servers.id", ondelete="CASCADE"), index=True)
    namespace: Mapped[str | None] = mapped_column(String, nullable=True)
    tool_include_tags: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    tool_exclude_tags: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    virtual_server: Mapped[VirtualServer] = relationship(back_populates="upstream_links")
    upstream: Mapped[UpstreamServer] = relationship()


class PATToken(Base):
    """Personal access token for machine clients (hashed at rest)."""

    __tablename__ = "pat_tokens"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    token_hash: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    # Layer-1 narrowing: null = follow membership; [] = public-only; [ids] = those teams.
    teams: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    is_admin_token: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class OAuthClientRegistration(Base):
    """DCR client registrations (shared backing store for OAuthProxy across replicas)."""

    __tablename__ = "oauth_client_registrations"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    server_id: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    issuer: Mapped[str] = mapped_column(String, nullable=False)
    client_id: Mapped[str] = mapped_column(String, nullable=False)
    client_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    redirect_uris: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    actor_email: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String, nullable=False)
    resource_type: Mapped[str | None] = mapped_column(String, nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String, nullable=True)
    team_id: Mapped[str | None] = mapped_column(String, nullable=True)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, server_default=func.now())
