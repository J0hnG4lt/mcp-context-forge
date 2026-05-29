# Okta DCR facade for MCP clients

A tiny authorization-server "shim" that lets DCR-only MCP clients (Claude Code,
MCP Inspector) connect to a ContextForge virtual server backed by Okta **without
every user configuring a `client_id`**.

## The problem it solves

Claude Code follows the MCP authorization spec strictly:

```
GET virtual server (401)
  -> RFC 9728 /.well-known/oauth-protected-resource   (ContextForge advertises this)
  -> RFC 8414 /.well-known/oauth-authorization-server  (the AS)
  -> RFC 7591 POST {registration_endpoint}             (Dynamic Client Registration)
  -> auth-code + PKCE
```

If the AS metadata has **no `registration_endpoint`**, Claude Code fails with
`Incompatible auth server: does not support dynamic client registration`. Okta
*has* DCR but gates it behind an Initial Access Token (not anonymous), so clients
can't self-register. Shipping a static `client_id` to each user (CLI flags
`--client-id` / `--callback-port`) works but is manual — and the `.mcp.json`
`oauth.clientId` field is unreliable (it still attempts DCR; see anthropics/claude-code#26675, #38102).

This facade makes the static client look like DCR: it advertises a
`registration_endpoint` and always returns your one pre-registered Okta client.

## How it fits together

```
Claude Code ──(1) MCP request──▶ ContextForge virtual server (/servers/{id}/mcp)
            ◀─ 401 + RFC 9728 protected-resource metadata
                 authorization_servers: [ https://mcp-auth.example.com ]   ◀── this facade

Claude Code ──(2) GET /.well-known/oauth-authorization-server──▶ FACADE
            ◀─ { issuer: facade, authorization_endpoint: OKTA, token_endpoint: OKTA,
                 registration_endpoint: facade/register, jwks_uri: OKTA, ... }

Claude Code ──(3) POST /register──▶ FACADE
            ◀─ { client_id: STATIC_CLIENT_ID, token_endpoint_auth_method: "none", ... }

Claude Code ──(4) auth-code + PKCE──▶ OKTA  (directly; redirect http://localhost:<port>/callback)
```

Only steps 2–3 hit the facade. The browser login (step 4) goes straight to Okta.

## ContextForge wiring

In the virtual server's Admin UI **"OAuth 2.0 Configuration"** section (or via
`POST /servers`):

- **Enable OAuth 2.0 for MCP Client Authentication**: on
- **Authorization Server URL**: `https://mcp-auth.example.com`  ← the facade's `FACADE_PUBLIC_URL`
- **Scopes**: e.g. `openid profile email`

ContextForge will advertise the facade in its RFC 9728 metadata. (Reminder:
ContextForge does *not* cryptographically validate the resulting Okta tokens —
it does advisory claim checks only. Set `oauth_config.issuer` to Okta's real
issuer for those checks, and put a validating proxy in front if you need
enforcement. The facade does not change that.)

## Okta app setup

1. Create an Okta OIDC application of type **Native** (public client, PKCE).
2. Allowed grant types: **Authorization Code** + **Refresh Token**.
3. Sign-in redirect URI: `http://localhost/callback` — Okta applies the RFC 8252
   loopback exception and ignores the port, so users don't need `--callback-port`.
   (If you pin a port, register `http://localhost:<port>/callback` instead.)
4. Copy the **Client ID** → `STATIC_CLIENT_ID`. Leave it a **public** client (no
   secret) so Claude Code works out of the box.

## Run it

```bash
export FACADE_PUBLIC_URL=https://mcp-auth.example.com
export OKTA_ISSUER=https://dev-123.okta.com/oauth2/default
export STATIC_CLIENT_ID=0oaXXXXXXXXXXXXXXXX
# Do NOT set STATIC_CLIENT_SECRET for native/public clients like Claude Code.

docker build -t dcr-facade .
docker run -p 8080:8080 \
  -e FACADE_PUBLIC_URL -e OKTA_ISSUER -e STATIC_CLIENT_ID \
  dcr-facade
```

Then the user experience is just:

```bash
claude mcp add --transport http myserver https://gateway.example.com/servers/<id>/mcp
```

No `--client-id`, no `--callback-port`, no `.mcp.json` edits.

## Deployment & access control (your topology)

The discovery (`/.well-known/...`) and `/register` endpoints **must be reachable
by the client without an interactive edge login** — OAuth discovery is
unauthenticated by spec. So whatever perimeter you use needs a non-interactive
allow path. Both of the options you floated work:

### EKS app behind Cloudflare Zero Trust, bypass on fixed WARP egress IP

- Run this container as a Deployment + Service (target port 8080), exposed via an
  Ingress / Cloudflare Tunnel.
- Put a **Cloudflare Access** application in front of the facade hostname **and**
  the ContextForge MCP hostname. Add a policy with **Action = Bypass** whose rule
  matches your org's **dedicated WARP egress IP** (the Cloudflare dedicated egress
  IP add-on — the default shared WARP egress is shared/unstable and not safe to
  allowlist). Result: only users on corporate WARP reach the endpoints; the public
  internet is blocked, with no Access login prompt to break discovery.
- Caveat: the step-4 browser leg goes to **Okta**, not through Cloudflare, so the
  bypass only needs to cover the facade + ContextForge — not Okta.
- Health check: `GET /healthz` for the k8s probe.

### AWS API Gateway in front

- HTTP API (or REST API) proxying to the EKS Service / an internal NLB, or to a
  Lambda packaging this app. Restrict source with an API Gateway **resource policy**
  or **AWS WAF IP set** limited to the WARP egress IP, mirroring the Cloudflare
  bypass. No authorizer on the `/.well-known/*` and `/register` routes (they must
  stay open to allowlisted source IPs).

Either way: deploy the facade and the ContextForge MCP endpoint behind the **same**
IP allowlist so discovery, registration, and the MCP calls all share one perimeter.

## Optional: confidential client

If you must use a confidential Okta client, set `STATIC_CLIENT_SECRET`. The facade
then returns `token_endpoint_auth_method=client_secret_basic` and includes the
secret in the `/register` response — which means **anyone who can reach `/register`
gets the secret**. Only do this behind the IP allowlist above, and note Claude Code
treats native clients as public (PKCE), so a secret is usually unnecessary.
