"""Emit Postgres ``NOTIFY`` so data-plane replicas invalidate their config cache.

The data plane LISTENs on ``settings.config_notify_channel`` (see
:mod:`fmcp_gateway.dataplane.app`). The payload is the changed virtual-server id,
or ``*`` to flush everything (used when a change affects many servers, e.g. an
upstream edit shared by multiple virtual servers).

We issue the NOTIFY on the session's raw psycopg connection so it shares the
control-plane transaction: the notification is delivered only when the surrounding
write commits, keeping cache invalidation consistent with the data it advertises.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import get_settings


def _quote_ident(identifier: str) -> str:
    """Safely quote a SQL identifier (the NOTIFY channel) with double quotes."""
    return '"' + identifier.replace('"', '""') + '"'


def notify_config_change(session: Session, server_id: str | None) -> None:
    """Issue ``NOTIFY <channel>, '<server_id or *>'`` on the session's connection.

    ``server_id`` of ``None`` is broadcast as ``*`` (flush all). The channel name
    comes from configuration and is quoted as an identifier; the payload is passed
    as a bound parameter to avoid injection.
    """
    settings = get_settings()
    channel = _quote_ident(settings.config_notify_channel)
    payload = server_id if server_id is not None else "*"
    # NOTIFY does not accept a bind for the channel (it is an identifier), but the
    # payload must be parameterised. ``pg_notify`` accepts both as values.
    session.execute(
        text("SELECT pg_notify(:channel, :payload)"),
        {"channel": settings.config_notify_channel, "payload": payload},
    )
    # ``channel`` is computed for documentation/parity with the literal-NOTIFY form;
    # ``pg_notify`` is preferred because it parameterises the payload cleanly.
    _ = channel
