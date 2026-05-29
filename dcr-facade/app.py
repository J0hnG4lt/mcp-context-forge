"""Okta DCR facade for MCP clients (Claude Code, MCP Inspector, ...).

Why this exists
---------------
Okta gates RFC 7591 Dynamic Client Registration behind an Initial Access Token,
so it is *not* anonymous. MCP clients such as Claude Code, however, require a
``registration_endpoint`` in the authorization-server metadata and will refuse to
connect ("Incompatible auth server: does not support dynamic client registration")
unless one is present. The usual fallback - shipping a static ``client_id`` to
every user - is exactly the manual step we want to remove.

This service advertises itself as an RFC 8414 authorization server whose
``authorization_endpoint`` / ``token_endpoint`` / ``jwks_uri`` point straight at
Okta, but whose ``registration_endpoint`` is served locally and always returns a
single, pre-registered Okta ``client_id``. The net effect: Claude Code performs
its normal discovery + "DCR" handshake and transparently receives the shared
client, so end users never configure anything beyond the server URL.

End-to-end flow
---------------
1. ContextForge virtual server advertises this facade in its RFC 9728
   protected-resource metadata (``authorization_servers: [FACADE_PUBLIC_URL]``).
   In the Admin UI "OAuth 2.0" section set *Authorization Server URL* =
   ``FACADE_PUBLIC_URL``.
2. Claude Code fetches ``{FACADE_PUBLIC_URL}/.well-known/oauth-authorization-server``.
3. Claude Code POSTs to ``{FACADE_PUBLIC_URL}/register`` and gets STATIC_CLIENT_ID.
4. Claude Code runs auth-code + PKCE *directly against Okta* with that client_id
   and the loopback redirect ``http://localhost:<port>/callback``.

Configuration (environment variables)
--------------------------------------
FACADE_PUBLIC_URL     Externally reachable base URL of THIS service, no trailing
                      slash (e.g. https://mcp-auth.example.com). MUST equal the
                      value placed in the virtual server's authorization_servers,
                      because clients enforce issuer == fetch-origin (RFC 8414).
OKTA_ISSUER           Okta authorization-server issuer used to discover the real
                      endpoints (e.g. https://dev-123.okta.com/oauth2/default or
                      https://dev-123.okta.com for the org server).
STATIC_CLIENT_ID      The pre-registered Okta application's client_id handed to
                      every caller.
STATIC_CLIENT_SECRET  Optional. If set, the facade returns a confidential client
                      (token_endpoint_auth_method=client_secret_basic). LEAVE
                      UNSET for Claude Code / native clients - they are public
                      clients using PKCE and need no secret. See the security
                      note below before enabling this.
FACADE_SCOPES         Space-separated scopes to advertise (default
                      "openid profile email").
METADATA_TTL_SECONDS  Okta metadata cache TTL (default 3600).

Security note
-------------
The discovery and /register endpoints MUST be reachable by clients without an
interactive login (OAuth discovery is unauthenticated by spec). If you set
STATIC_CLIENT_SECRET, /register will hand that secret to any caller that reaches
it - so you must restrict who can reach this service (see deploy notes / WARP
egress bypass in README.md). For Claude Code, prefer the public-client default
and do NOT set a secret.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, Optional

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("dcr_facade")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Required environment variable {name} is not set")
    return value


FACADE_PUBLIC_URL = _require_env("FACADE_PUBLIC_URL").rstrip("/")
OKTA_ISSUER = _require_env("OKTA_ISSUER").rstrip("/")
STATIC_CLIENT_ID = _require_env("STATIC_CLIENT_ID")
STATIC_CLIENT_SECRET: Optional[str] = os.getenv("STATIC_CLIENT_SECRET") or None
FACADE_SCOPES = os.getenv("FACADE_SCOPES", "openid profile email")
METADATA_TTL_SECONDS = int(os.getenv("METADATA_TTL_SECONDS", "3600"))

REGISTRATION_ENDPOINT = f"{FACADE_PUBLIC_URL}/register"

# Simple in-process cache of the upstream Okta metadata document.
_okta_metadata_cache: Dict[str, Any] = {}
_okta_metadata_fetched_at: float = 0.0


async def _fetch_okta_metadata() -> Dict[str, Any]:
    """Fetch (and cache) Okta's discovery document.

    Tries the RFC 8414 path first, then the OIDC path, mirroring how clients
    themselves discover authorization servers.
    """
    global _okta_metadata_cache, _okta_metadata_fetched_at  # noqa: PLW0603

    now = time.monotonic()
    if _okta_metadata_cache and (now - _okta_metadata_fetched_at) < METADATA_TTL_SECONDS:
        return _okta_metadata_cache

    candidates = [
        f"{OKTA_ISSUER}/.well-known/oauth-authorization-server",
        f"{OKTA_ISSUER}/.well-known/openid-configuration",
    ]
    last_error: Optional[Exception] = None
    async with httpx.AsyncClient(timeout=10.0) as client:
        for url in candidates:
            try:
                resp = await client.get(url, headers={"Accept": "application/json"})
                resp.raise_for_status()
                data = resp.json()
                if data.get("authorization_endpoint") and data.get("token_endpoint"):
                    _okta_metadata_cache = data
                    _okta_metadata_fetched_at = now
                    logger.info("Loaded Okta metadata from %s", url)
                    return data
            except Exception as exc:  # noqa: BLE001 - try next candidate
                last_error = exc
                logger.warning("Okta metadata fetch failed for %s: %s", url, exc)

    raise RuntimeError(f"Unable to discover Okta metadata from {OKTA_ISSUER}: {last_error}")


def _build_facade_metadata(okta: Dict[str, Any]) -> Dict[str, Any]:
    """Compose the metadata we advertise: Okta endpoints, our issuer + DCR endpoint."""
    code_challenge_methods = okta.get("code_challenge_methods_supported") or ["S256"]
    auth_methods = ["none"]
    if STATIC_CLIENT_SECRET:
        auth_methods = ["client_secret_basic", "client_secret_post"]

    metadata: Dict[str, Any] = {
        # Must equal the URL the client fetched this from (RFC 8414 issuer check).
        "issuer": FACADE_PUBLIC_URL,
        # Point auth + token straight at Okta - the static client is a real Okta app.
        "authorization_endpoint": okta["authorization_endpoint"],
        "token_endpoint": okta["token_endpoint"],
        # The whole point: advertise a registration endpoint Okta won't give us.
        "registration_endpoint": REGISTRATION_ENDPOINT,
        "response_types_supported": okta.get("response_types_supported", ["code"]),
        "grant_types_supported": okta.get("grant_types_supported", ["authorization_code", "refresh_token"]),
        "code_challenge_methods_supported": code_challenge_methods,
        "token_endpoint_auth_methods_supported": auth_methods,
        "scopes_supported": okta.get("scopes_supported") or FACADE_SCOPES.split(),
    }
    # Pass through verification material / optional endpoints when present.
    for key in ("jwks_uri", "userinfo_endpoint", "introspection_endpoint", "revocation_endpoint"):
        if okta.get(key):
            metadata[key] = okta[key]
    return metadata


app = FastAPI(title="Okta DCR facade", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
async def healthz() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/.well-known/oauth-authorization-server")
@app.get("/.well-known/openid-configuration")
async def authorization_server_metadata() -> JSONResponse:
    """RFC 8414 metadata (and OIDC fallback path) advertising our DCR endpoint."""
    try:
        okta = await _fetch_okta_metadata()
    except RuntimeError as exc:
        logger.error("Metadata unavailable: %s", exc)
        return JSONResponse({"error": "server_error", "error_description": str(exc)}, status_code=503)
    return JSONResponse(_build_facade_metadata(okta), headers={"Cache-Control": "public, max-age=300"})


@app.post("/register")
async def register(request: Request) -> JSONResponse:
    """RFC 7591 registration that always returns the pre-registered Okta client.

    The client's requested metadata (redirect_uris, grant/response types) is
    echoed back so the response stays consistent with the request, but the
    issued client_id is fixed.
    """
    try:
        body: Dict[str, Any] = await request.json()
    except Exception:  # noqa: BLE001 - tolerate empty/non-JSON bodies
        body = {}

    auth_method = "client_secret_basic" if STATIC_CLIENT_SECRET else "none"
    response: Dict[str, Any] = {
        "client_id": STATIC_CLIENT_ID,
        "client_id_issued_at": int(time.time()),
        "redirect_uris": body.get("redirect_uris", []),
        "grant_types": body.get("grant_types", ["authorization_code", "refresh_token"]),
        "response_types": body.get("response_types", ["code"]),
        "token_endpoint_auth_method": auth_method,
        "scope": body.get("scope", FACADE_SCOPES),
    }
    if STATIC_CLIENT_SECRET:
        response["client_secret"] = STATIC_CLIENT_SECRET
        response["client_secret_expires_at"] = 0  # never expires (RFC 7591)

    logger.info("Issued static client_id to caller (redirect_uris=%s)", response["redirect_uris"])
    return JSONResponse(response, status_code=201)
