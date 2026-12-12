"""An MCP server with NO SDK: just JSON-RPC over stdin/stdout (MCP 2026-07-28).

Why build it by hand? So you see there is no magic. MCP is:
    1. JSON-RPC 2.0 messages (one JSON object per line on stdio),
    2. a few agreed method names (server/discover, tools/list, tools/call, ...),
    3. agreed shapes for the results.

In real projects use the SDK (server/ops_server.py). This file is for understanding.

    python -m raw.server_by_hand        # then type JSON lines, or run raw/talk_by_hand.py
"""

import json
import sys

VERSION = "2026-07-28"
SERVICES = {
    "checkout-api": {"status": "degraded", "error_rate": "4.2%"},
    "auth-service": {"status": "healthy", "error_rate": "0.1%"},
}

# 1. Describe the tool: name, what it does (the model reads this!), and a JSON Schema for its input.
TOOLS = [{
    "name": "get_service_status",
    "description": "Get live health for one service, for example checkout-api.",
    "inputSchema": {
        "type": "object",
        "properties": {"service": {"type": "string"}},
        "required": ["service"],
    },
}]


def handle(method: str, params: dict) -> dict:
    """2. Route each method name to an answer. Every 2026-07-28 result says resultType.
    List-style results also carry cache hints (ttlMs, cacheScope), new in 2026-07-28."""
    if method == "server/discover":  # "who are you and what can you do?"
        return {"resultType": "complete", "ttlMs": 0, "cacheScope": "private", "supportedVersions": [VERSION],
                "capabilities": {"tools": {}},
                "_meta": {"io.modelcontextprotocol/serverInfo": {"name": "by-hand", "version": "0.1"}}}
    if method == "tools/list":  # "which tools do you have?"
        return {"resultType": "complete", "ttlMs": 60000, "cacheScope": "public", "tools": TOOLS}
    if method == "tools/call":  # "run this tool with these arguments"
        name, args = params["name"], params.get("arguments", {})
        if name != "get_service_status":
            raise LookupError(f"unknown tool {name}")
        service = args.get("service", "")
        if service not in SERVICES:  # a tool failure is a normal result with isError: true
            return {"resultType": "complete", "isError": True,
                    "content": [{"type": "text", "text": f"unknown service {service!r}"}]}
        data = {"service": service, **SERVICES[service]}
        return {"resultType": "complete", "isError": False,
                "content": [{"type": "text", "text": json.dumps(data)}],
                "structuredContent": data}
    raise LookupError(f"method not found: {method}")


def main() -> None:
    # 3. The transport: read one JSON line from stdin, write one JSON line to stdout. Logs -> stderr.
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        if "id" not in msg:  # a notification: no reply expected
            continue
        try:
            reply = {"jsonrpc": "2.0", "id": msg["id"], "result": handle(msg["method"], msg.get("params", {}))}
        except LookupError as e:
            reply = {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": str(e)}}
        print(f"[by-hand] {msg['method']}", file=sys.stderr)
        sys.stdout.write(json.dumps(reply) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
