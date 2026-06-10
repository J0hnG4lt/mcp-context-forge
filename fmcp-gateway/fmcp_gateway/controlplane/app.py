"""Control-plane FastAPI application factory.

Assembles the resource routers under ``/api``, configures CORS for the Admin UI
origin and exposes a liveness probe at ``/healthz``. The module-level ``app`` is the
ASGI entrypoint (e.g. ``uvicorn fmcp_gateway.controlplane.app:app``).
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..config import get_settings
from .routers import servers, teams, tokens, upstreams


def _cors_origins() -> list[str]:
    """Allowed UI origins: the configured public URL plus the local Vite dev server."""
    settings = get_settings()
    origins = {
        settings.controlplane_public_url.rstrip("/"),
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
    return sorted(o for o in origins if o)


def create_app() -> FastAPI:
    """Build and configure the control-plane FastAPI application."""
    app = FastAPI(
        title="FMCP Gateway — Control Plane",
        description="REST API backing the Admin UI: servers, upstreams, teams and tokens.",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(servers.router, prefix="/api")
    app.include_router(upstreams.router, prefix="/api")
    app.include_router(teams.router, prefix="/api")
    app.include_router(tokens.router, prefix="/api")

    @app.get("/healthz", tags=["meta"])
    def healthz() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok"}

    return app


app = create_app()
