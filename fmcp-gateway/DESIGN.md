# FMCP Gateway — design

A FastMCP-core replacement for ContextForge, scoped to the features that are
load-bearing for us:

- **Two-layer RBAC + teams** (visibility scoping + role-based authorization).
- **Admin UI parity** (CRUD over servers/upstreams/teams/tokens).
- **Virtual MCP servers** and **upstream MCP servers** that are *created and used
  according to the caller's permissions*.

Explicitly **out of scope**: cross-gateway federation, A2A agents, and the full
observability/trace subsystem (a minimal audit log is included).

## Why FastMCP as the core

FastMCP 3.4 already ships the parts that were custom (and weaker) in ContextForge:

- `OIDCProxy`/`OAuthProxy` give **user-facing DCR** to clients like Claude Code
  while using a fixed pre-registered Okta client, and serve RFC 8414/9728
  discovery themselves.
- A `TokenVerifier` is **required**, so inbound JWTs are cryptographically
  validated against Okta's JWKS — closing the gap where ContextForge only did
  advisory, signature-less claim checks.
- `create_proxy()` / `ProxyClient` handle upstream proxying and bearer
  passthrough.

What FastMCP deliberately does **not** provide, and we therefore build:

1. Runtime, DB-driven virtual servers (FastMCP composition is code-defined).
2. Two-layer RBAC with teams (FastMCP only has scope checks).
3. An Admin UI.

## Three planes, one database

```
                Cloudflare Zero Trust (Bypass on dedicated WARP egress IP)
                                      │
     ┌─────────────────────────────────┼─────────────────────────────┐
     │                                 │                              │
 Admin UI (Refine/React)      Data plane (FastMCP)        Control plane (FastAPI)
     │   talks only to ──────────────────────────────────────▶ REST API
     │                                 │                              │
     └────────────────────► Postgres (system of record) ◀────────────┘
                                  ▲  NOTIFY 'fmcp_config'
                                  │
                           Background worker (health, token refresh, sync)
```

- **Data plane** (`fmcp_gateway/dataplane`): stateless FastMCP workers. A Starlette
  parent app dispatches `/servers/{id}/mcp` to a per-virtual-server FastMCP
  instance assembled on demand from the DB row and cached by `config_version`.
  Postgres `LISTEN/NOTIFY` invalidates the cache across replicas on any config
  change. Inbound auth = `MultiAuth(OIDCProxy(Okta), PATTokenVerifier)`. An RBAC
  `Middleware` enforces per-request tool visibility + execute permission and
  server access.
- **Control plane** (`fmcp_gateway/controlplane`): FastAPI REST API the UI uses.
  CRUD for servers/upstreams/teams/users/tokens. Every write bumps
  `config_version` and emits `NOTIFY`. Every endpoint enforces the same two-layer
  RBAC engine.
- **Auth engine** (`fmcp_gateway/auth`): the framework-independent, ported
  ContextForge logic — `normalize_token_teams`, `resolve_session_teams`,
  permission registry, `authorize()`, and visibility filters. This is the
  highest-value code and is shared by both planes.

## Two-layer model (ported faithfully)

- **Layer 1 — visibility (what you can SEE).** Token scoping yields the caller's
  team set. `Principal.teams is None` ⇒ admin bypass (see all). Otherwise a row
  is visible if `owner_email == caller` OR `visibility == 'public'` OR
  `team_id IN caller.teams`. PAT tokens use `normalize_token_teams`; OIDC sessions
  use `resolve_session_teams` (DB authority, JWT only narrows).
- **Layer 2 — authorization (what you can DO).** Independent of narrowing. Roles
  come from DB team memberships (`team_admin`/`developer`/`viewer`) plus the
  global `platform_admin`. `authorize(principal, permission, team_id)` checks the
  caller's role-in-team against the permission registry. Session narrowing does
  **not** restrict which roles are evaluated (matches ContextForge invariant).

## Permission-scoped servers — request path

1. Client hits `/servers/{id}/mcp`. FastMCP auth validates the token → identity.
2. RBAC middleware builds a `Principal` (DB user + memberships + token teams).
3. **Server access check**: `can_access(principal, server)` (Layer 1) → 403 if not.
4. **Tool listing** filtered to tools the principal may see; **tool calls**
   require `tools.execute` (Layer 2). Upstreams are themselves permission-scoped:
   a virtual server only mounts upstreams the owner/team is entitled to.

## Data model (see `db/models.py`)

`users, teams, team_memberships, virtual_servers, upstream_servers,
server_upstreams, pat_tokens, oauth_client_registrations, audit_log`.
JSONB for flexible `*_config` blobs; upstream credentials stored Fernet-encrypted
(`crypto.py`), never plaintext. Alembic for migrations; `config_version` columns +
a NOTIFY trigger drive live cache invalidation.

## Build phases

1. **Spine** (this commit): config, crypto, models, auth engine, data-plane
   dispatcher + RBAC middleware, verifier assembly.
2. **Control plane**: FastAPI CRUD + RBAC dependency + NOTIFY emission.
3. **UI**: Refine + shadcn/ui resources over the control-plane API.
4. **Ops**: background worker (Prefect or APScheduler) for health/sync/token
   refresh; Redis-backed distributed rate limit + shared DCR client storage.
5. **Hardening**: deny-path tests (unauth, wrong team, insufficient perm,
   disabled server), Alembic baseline, Cloudflare deploy manifests.

## Known integration risks

- FastMCP 3.x API names (`OIDCProxy`, `MultiAuth`, `create_proxy`, `Middleware`
  hooks) are pinned to `fastmcp>=3.4`; verify against installed version.
- `OAuthProxy.client_storage` must point at a shared backend (Redis/Postgres) for
  multi-replica DCR; the in-process default is single-node only.
- FastMCP's rate limiter is in-process; replace with a Redis token bucket.
