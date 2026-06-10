"""Create tables and install the NOTIFY triggers for local development.

For real deployments use Alembic; this is a fast path to a working DB.

    python -m scripts.bootstrap_db
"""

from __future__ import annotations

import pathlib

from sqlalchemy import text

from fmcp_gateway.db.base import Base, sync_engine
from fmcp_gateway.db import models  # noqa: F401  (register models on Base)

SQL_DIR = pathlib.Path(__file__).resolve().parent.parent / "sql"


def main() -> None:
    Base.metadata.create_all(sync_engine)
    trigger_sql = (SQL_DIR / "notify_trigger.sql").read_text()
    with sync_engine.begin() as conn:
        conn.execute(text(trigger_sql))
    print("Tables created and NOTIFY triggers installed.")


if __name__ == "__main__":
    main()
