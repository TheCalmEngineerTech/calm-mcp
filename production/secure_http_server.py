"""The company version: the same tools, served over Streamable HTTP, behind a bearer token.

Why HTTP?  stdio runs the server on YOUR laptop, for YOU. Companies want ONE server that many people
and agents share, deployed like any web service (Cloud Run, Kubernetes, Lambda), with sign-in, logs
and rate limits. Since MCP 2026-07-28 the protocol is stateless, so it scales behind a plain load
balancer: no sticky sessions.

Why a token?  An HTTP MCP server is a door into your systems. Every request must say who is calling.
MCP uses OAuth: your identity provider (Okta, Entra ID, Google) issues the token, the MCP server only
VERIFIES it. Here a tiny verifier stands in for the real one so the demo runs offline.

    MCP_DEMO_TOKEN=let-me-in python -m production.secure_http_server
"""

from __future__ import annotations

import logging
import os

from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings

from server import ops_server

log = logging.getLogger("calm-ops.auth")
DEMO_TOKEN = os.getenv("MCP_DEMO_TOKEN", "let-me-in")


class DemoTokenVerifier:
    """Stand-in for real token checks. In production: validate a JWT's signature, issuer,
    audience (= this server's URL) and expiry with your IdP's keys. Never accept any string."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if token != DEMO_TOKEN:
            log.warning("rejected a request with an invalid token")
            return None
        return AccessToken(token=token, client_id="demo-agent", scopes=["ops:read"],
                           resource="http://127.0.0.1:8000/mcp")


def build():
    """Re-use the exact same tools, but attach auth settings and a verifier."""
    server = ops_server.mcp
    server.settings.auth = AuthSettings(
        issuer_url="https://login.example.com",        # your IdP
        resource_server_url="http://127.0.0.1:8000/mcp",  # this server: tokens must be issued for it
        required_scopes=["ops:read"],
    )
    server._token_verifier = DemoTokenVerifier()
    return server


if __name__ == "__main__":
    build().run("streamable-http", host="127.0.0.1", port=8000)
