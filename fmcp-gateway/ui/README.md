# FastMCP Gateway — Admin UI

A [Refine](https://refine.dev/) + Vite + React + TypeScript single-page admin
console for the **FastMCP-core MCP gateway**. It talks **only** to the
control-plane REST API (base path `/api`, served separately) and authenticates
operators with **Okta OIDC** (Authorization Code + PKCE).

It is a pure frontend: it stores no secrets, performs no server-side logic, and
never proxies MCP traffic itself. All authorization is ultimately enforced by
the gateway; the UI only reads token claims to gate menus and pages.

## Features

- **Virtual servers** — create/list/edit/show federated MCP servers and attach
  upstreams.
- **Upstream servers** — register `http` / `sse` / `stdio` MCP backends with
  per-upstream auth (`none` / `bearer` / `oauth` / `headers` / `passthrough`)
  and write-only secret inputs.
- **Teams** — manage team membership and per-member roles
  (`team_admin` / `developer` / `viewer`).
- **API tokens** — mint tokens (plaintext shown exactly once in a modal),
  list, and revoke.

## Requirements

- Node.js >= 18
- A running control-plane API reachable at `VITE_API_URL`
- An Okta org with an OIDC SPA application (Authorization Code + PKCE)

## Getting started

```bash
cp .env.example .env   # then fill in the Okta values
npm install
npm run dev            # http://localhost:5173
```

Build and preview a production bundle:

```bash
npm run build
npm run preview
```

## Environment variables

All variables are read at build time by Vite and must be prefixed with `VITE_`.

| Variable               | Required | Description                                                                 |
| ---------------------- | -------- | --------------------------------------------------------------------------- |
| `VITE_API_URL`         | yes      | Base URL of the control-plane REST API, e.g. `http://localhost:8001/api`.   |
| `VITE_OKTA_ISSUER`     | yes      | Okta issuer / authority, e.g. `https://dev-123456.okta.com/oauth2/default`. |
| `VITE_OKTA_CLIENT_ID`  | yes      | Client ID of the Okta SPA application.                                      |

### Okta application setup

Configure the Okta SPA app with:

- **Grant type:** Authorization Code (PKCE)
- **Sign-in redirect URI:** `http://localhost:5173/callback` (and your
  production origin + `/callback`)
- **Sign-out redirect URI:** `http://localhost:5173` (and your production origin)
- **Scopes:** `openid profile email gateway.admin`

The UI expects `roles` and `teams` claims on the access token (or id token) so
that `authProvider.getPermissions()` can surface RBAC context.

## How it fits together

```
Browser (this SPA)  ──Bearer access token──▶  Control-plane REST API (/api)
        │
        └── Okta OIDC (PKCE) for login / token issuance
```

- `src/oidc.ts` — shared `oidc-client-ts` `UserManager` (token storage, PKCE).
- `src/authProvider.ts` — Refine auth provider: `login` / `logout` / `check` /
  `getIdentity` / `getPermissions`.
- `src/dataProvider.ts` — `@refinedev/simple-rest` wrapped with a `fetch`-based
  http client that injects `Authorization: Bearer <access_token>` on every call.
- `src/App.tsx` — `<Refine>` wiring: data/auth/router/notification providers,
  resource registration, routes, and the `/callback` OIDC handler.
- `src/pages/*` — Ant Design (`@refinedev/antd`) List/Create/Edit/Show pages.

The sider/menu is rendered by Refine's `ThemedLayoutV2`, which derives its
navigation from the registered resources in `App.tsx`.

## Project layout

```
ui/
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json
├── tsconfig.node.json
├── .env.example
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── oidc.ts
    ├── authProvider.ts
    ├── dataProvider.ts
    ├── types.ts
    ├── vite-env.d.ts
    └── pages/
        ├── servers/    (virtual-servers)
        ├── upstreams/  (upstream-servers)
        ├── teams/
        └── tokens/
```

## Notes

- **Secrets are write-only.** The API never returns stored upstream credentials;
  edit forms start blank and only send a secret when the operator enters a new
  value to rotate it.
- **One-time tokens.** `POST /tokens` returns `{ token: "<plaintext>" }` once;
  the UI shows it in a modal and never stores it.
- This UI is intentionally decoupled from the gateway data plane — it only
  manages configuration via the control-plane API.
```
