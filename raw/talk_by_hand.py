"""Talk to an MCP server by hand: start it, send JSON lines, print what comes back.

    python -m raw.talk_by_hand
"""

import json
import subprocess
import sys

META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientInfo": {"name": "talk-by-hand", "version": "0.1"},
        "io.modelcontextprotocol/clientCapabilities": {}}

server = subprocess.Popen([sys.executable, "-m", "raw.server_by_hand"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def send(i: int, method: str, params: dict | None = None) -> dict:
    msg = {"jsonrpc": "2.0", "id": i, "method": method, "params": {**(params or {}), "_meta": META}}
    server.stdin.write(json.dumps(msg) + "\n")
    server.stdin.flush()
    reply = json.loads(server.stdout.readline())
    print(f"\n>> {method} {json.dumps(params or {})}")
    print("<<", json.dumps(reply.get("result", reply.get("error")))[:150])
    return reply


send(1, "server/discover")
send(2, "tools/list")
send(3, "tools/call", {"name": "get_service_status", "arguments": {"service": "checkout-api"}})
send(4, "tools/call", {"name": "get_service_status", "arguments": {"service": "payments"}})
server.stdin.close()
server.wait()
