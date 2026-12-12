"""Calm Ops: a small but real MCP server for an on-call engineer.

It gives any MCP client (Claude, VS Code, Cursor, your own agent) three kinds of things:

    Tools      -> actions the model can call:   search_runbooks, get_service_status, create_incident_note
    Resources  -> data the app can read:        runbook://{name}
    Prompts    -> ready-made templates:         incident_summary

Run it:
    python -m server.ops_server                 # stdio (a desktop app launches it)
    python -m server.ops_server --http          # Streamable HTTP on http://127.0.0.1:8000/mcp
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from pydantic import BaseModel

# ---------------------------------------------------------------- logging
# RULE #1 of stdio servers: stdout belongs to the protocol. A single print() to stdout
# corrupts the JSON-RPC stream. So every log line goes to stderr.
logging.basicConfig(
    stream=sys.stderr,
    level=os.getenv("OPS_LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("calm-ops")

DATA = Path(os.getenv("OPS_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
RUNBOOKS = DATA / "runbooks"
NOTES = DATA / "incident_notes"
SERVICE_NAME = re.compile(r"^[a-z0-9-]{1,40}$")  # validate every input that reaches a file or a system

mcp = MCPServer(
    name="calm-ops",
    version="1.0.0",
    instructions="Tools for on-call engineers: search runbooks, check service health, write incident notes.",
)


class ServiceStatus(BaseModel):
    """Typed output: the SDK turns this into an outputSchema, so clients get checked, structured data."""

    service: str
    status: str
    error_rate: str
    p95_ms: int
    last_deploy: str


def _timed(name: str, started: float, **fields) -> None:
    extra = " ".join(f"{k}={v}" for k, v in fields.items())
    log.info("tool=%s took=%.0fms %s", name, (time.perf_counter() - started) * 1000, extra)


# ---------------------------------------------------------------- tools
@mcp.tool()
def search_runbooks(query: str, limit: int = 3) -> list[dict]:
    """Search the team's runbooks by keyword. Use this when the user describes an outage or alert.

    Args:
        query: words from the alert or symptom, for example "502 checkout".
        limit: how many runbooks to return (1-5).
    """
    started = time.perf_counter()
    limit = max(1, min(limit, 5))
    words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2]
    hits = []
    for path in sorted(RUNBOOKS.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        score = sum(text.lower().count(w) for w in words)
        if score:
            title = text.splitlines()[0].lstrip("# ").strip()
            hits.append({"runbook": path.stem, "title": title, "score": score, "uri": f"runbook://{path.stem}"})
    hits.sort(key=lambda h: h["score"], reverse=True)
    _timed("search_runbooks", started, query=repr(query), hits=len(hits))
    return hits[:limit]


@mcp.tool()
def get_service_status(service: str) -> ServiceStatus:
    """Get live health for one service: status, error rate, p95 latency and last deploy.

    Args:
        service: the service name, for example "checkout-api".
    """
    started = time.perf_counter()
    if not SERVICE_NAME.match(service):
        # ToolError = an expected failure. The message goes back to the model so it can fix its input.
        raise ToolError("service must be lowercase letters, digits and dashes")
    services = json.loads((DATA / "services.json").read_text())
    if service not in services:
        raise ToolError(f"unknown service {service!r}. Known: {', '.join(sorted(services))}")
    _timed("get_service_status", started, service=service)
    return ServiceStatus(service=service, **services[service])


@mcp.tool()
def create_incident_note(service: str, summary: str) -> str:
    """Save a short incident note for a service. This WRITES data, so clients should ask the user first.

    Args:
        service: the affected service, for example "checkout-api".
        summary: one or two sentences about what happened.
    """
    started = time.perf_counter()
    if not SERVICE_NAME.match(service):
        raise ToolError("service must be lowercase letters, digits and dashes")
    if not 10 <= len(summary) <= 500:
        raise ToolError("summary must be 10-500 characters")
    NOTES.mkdir(parents=True, exist_ok=True)
    path = NOTES / f"{time.strftime('%Y%m%d-%H%M%S')}-{service}.md"
    path.write_text(f"# Incident: {service}\n\n{summary}\n", encoding="utf-8")
    _timed("create_incident_note", started, service=service, file=path.name)
    return f"Saved note {path.name}"


# ---------------------------------------------------------------- resources
@mcp.resource("runbook://{name}")
def read_runbook(name: str) -> str:
    """The full text of one runbook."""
    if not SERVICE_NAME.match(name):  # blocks ../../etc/passwd style paths
        raise ResourceError("invalid runbook name")
    path = RUNBOOKS / f"{name}.md"
    if not path.exists():
        raise ResourceError(f"no runbook called {name!r}")
    log.info("resource=runbook://%s read", name)
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------- prompts
@mcp.prompt()
def incident_summary(service: str) -> str:
    """A ready-made prompt that turns live status + the runbook into a short incident update."""
    return (
        f"Check the status of {service} with get_service_status, find the matching runbook with "
        f"search_runbooks, then write a 3-line incident update: impact, likely cause, next step. "
        f"Cite the runbook you used."
    )


if __name__ == "__main__":
    if "--http" in sys.argv:
        log.info("serving Streamable HTTP on http://127.0.0.1:8000/mcp")
        mcp.run("streamable-http", host="127.0.0.1", port=8000)
    else:
        log.info("serving on stdio (data=%s)", DATA)
        mcp.run()
