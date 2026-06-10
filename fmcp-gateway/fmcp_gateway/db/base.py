"""SQLAlchemy engine and session factories (sync for control plane, async for data plane)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ..config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


_settings = get_settings()

# Sync engine: control-plane CRUD (mirrors ContextForge's sync-in-async approach).
sync_engine = create_engine(_settings.database_url, pool_pre_ping=True, future=True)
SyncSessionLocal = sessionmaker(bind=sync_engine, class_=Session, expire_on_commit=False)

# Async engine: data-plane request path + NOTIFY listener.
async_engine = create_async_engine(_settings.database_url_async, pool_pre_ping=True)
async_session = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)


def get_sync_session() -> Iterator[Session]:
    """FastAPI dependency yielding a sync session."""
    with SyncSessionLocal() as session:
        yield session


async def get_async_session() -> AsyncIterator[AsyncSession]:
    """Async dependency yielding an async session."""
    async with async_session() as session:
        yield session
