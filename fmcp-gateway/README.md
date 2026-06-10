# FMCP Gateway

A FastMCP-core MCP gateway with two-layer RBAC, teams, a runtime DB-driven
virtual-server registry, and an Admin UI — the parts of ContextForge we rely on,
rebuilt on FastMCP so inbound auth (user-facing DCR + Okta + validated tokens)
comes for free.

See [`DESIGN.md`](./DESIGN.md) for the architecture and rationale.

## Layout

```
fmcp_gateway/
  config.py            env settings
  crypto.py            Fernet encryption + token hashing
  db/                  SQLAlchemy models + engine/session
  auth/                two-layer RBAC engine (ported ContextForge semantics)
    identity.py        normalize_token_teams / resolve_session_teams / Principal
    permissions.py     permission registry + role mapping
    rbac.py            authorize() (Layer 2) + visibility (Layer 1)
    loader.py          build Principal from token claims + DB memberships
  dataplane/           FastMCP virtual-server dispatch
    verifiers.py       Okta OIDCProxy + PAT verifier (MultiAuth)
    registry.py        assemble & cache a FastMCP app per virtual server
    middleware.py      RBAC enforcement on list/call
    app.py             Starlette parent + NOTIFY cache invalidation
  controlplane/        FastAPI CRUD API for the UI
ui/                    Refine + Ant Design admin UI
sql/notify_trigger.sql live-invalidation triggers
scripts/bootstrap_db.py dev DB bootstrap
tests/                 deny-path RBAC tests
```

## Quick start (dev)

```bash
cp .env.example .env            # fill in AUTH_ENCRYPTION_KEY + Okta values
make install
make db-up
make bootstrap                  # create tables + NOTIFY triggers
make controlplane               # :8001  (UI API)
make dataplane                  # :8000  (MCP endpoints)
make ui                         # :5173  (Admin UI)
make test                       # RBAC deny-path tests (no DB needed)
```

Generate the encryption key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## How a client connects

```bash
claude mcp add --transport http myserver https://mcp.example.com/servers/<slug>/mcp
```

Claude Code discovers Okta via the server's RFC 9728 metadata, performs
user-facing DCR against the `OIDCProxy`, logs in, and presents a validated token.
The RBAC middleware then enforces: server access (Layer 1) → tool visibility
(Layer 1) → `tools.execute` (Layer 2).

## Status

Phase 1 foundation: spine + RBAC engine + dynamic dispatch + control-plane +
UI scaffold. Not production-hardened — see `DESIGN.md` "Build phases" for what
remains (Alembic baseline, Redis rate limit + shared DCR storage, background
worker, Cloudflare manifests). FastMCP API names target `fastmcp>=3.4`.
