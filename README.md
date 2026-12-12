<p align="center">
  <img src="docs/images/banner.png" alt="Calm MCP: build an MCP server from scratch" width="100%">
</p>

<p align="center">
  <a href="https://www.youtube.com/@TheCalmEngineerTech"><img src="https://img.shields.io/badge/YouTube-The%20Calm%20Engineer-ff6b4a" alt="YouTube"></a>
  <img src="https://img.shields.io/badge/MCP-2026--07--28-0e9488" alt="MCP 2026-07-28">
  <img src="https://img.shields.io/badge/python-3.10%2B-0e9488" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/license-MIT-64748b" alt="MIT">
</p>

**Calm MCP** teaches the Model Context Protocol by building it, twice:

1. **By hand**, with no SDK, so you see every JSON message on the wire.
2. **With the official Python SDK**, the way you would ship it, plus the company version: HTTP, tokens, validation, logging and tests.

Everything targets the current spec, **MCP 2026-07-28** (stateless core, `server/discover`, no `initialize` handshake), and the **`mcp` 2.x** Python SDK, where `FastMCP` is now `MCPServer`.

---

## Why MCP? (the problem it solves)

An AI model can only *talk*. To be useful it needs to *do* things: search your docs, check a dashboard, open a ticket.

Before MCP, every AI app wrote its own glue for every tool. 5 AI apps × 20 tools = 100 custom integrations, each with its own schema format and auth.

**MCP is one standard plug.** You write a tool once as an MCP server, and every MCP client can use it: Claude, VS Code, Cursor, your own agent.

> Think of it as **USB-C for AI**. The laptop doesn't need a special port for every device. The device speaks USB-C.

<p align="center"><img src="docs/images/architecture.png" alt="Host, client and server" width="92%"></p>

## API vs MCP (they are not rivals)

| | REST API | MCP server |
|---|---|---|
| **Built for** | Programs written by developers | AI models choosing tools at runtime |
| **Who reads the docs** | A human, once | The model, on every request (`tools/list`) |
| **Discovery** | Read docs, write client code | Client asks the server: "what can you do?" |
| **Input contract** | OpenAPI (optional) | JSON Schema per tool (required) |
| **Integration cost** | One integration per app | Write once, every MCP client can use it |
| **Typical shape** | Many fine-grained endpoints | A few task-shaped tools with good descriptions |

**MCP usually wraps your API.** The API stays the source of truth; the MCP server is a thin, AI-friendly layer on top. Use the API directly when *your code* calls it; add MCP when *a model* should decide when to call it.

## The three things a server can offer

| Primitive | Who decides to use it | Example here |
|---|---|---|
| **Tools** | The **model** | `search_runbooks`, `get_service_status`, `create_incident_note` |
| **Resources** | The **app** (or user) | `runbook://checkout-502` |
| **Prompts** | The **user** | `incident_summary` |

## Quick start

```bash
git clone https://github.com/TheCalmEngineerTech/calm-mcp
cd calm-mcp
pip install -r requirements.txt

python -m raw.talk_by_hand        # 1. watch raw JSON-RPC with a server written by hand
python -m client.use_server       # 2. the official client talks to the SDK server
python -m pytest -q               # 3. tests, in-process, no subprocess
```

Real output of step 2:

```text
connected, protocol 2026-07-28
tools the server offers:
  - search_runbooks: Search the team's runbooks by keyword. ...
  - get_service_status: Get live health for one service ...
  - create_incident_note: Save a short incident note for a service. This WRITES data ...
get_service_status -> {'service': 'checkout-api', 'status': 'degraded', 'error_rate': '4.2%', ...}
bad input -> isError = True | Error executing tool get_service_status: service must be lowercase ...
```

## Use it from Claude Code, VS Code or Cursor

The repo ships a portable **`.mcp.json`** (project root, `mcpServers` key). Claude Code and VS Code pick it up from the project, so your whole team gets the same tools from git.

```bash
# or add it by hand in Claude Code
claude mcp add --transport stdio calm-ops -- python -m server.ops_server
```

Then ask: *"checkout is throwing 502s, what should I do?"* The model calls `get_service_status`, then `search_runbooks`, then answers with the runbook steps.

## What's on the wire

```json
>> {"jsonrpc":"2.0","id":3,"method":"tools/call",
    "params":{"name":"get_service_status","arguments":{"service":"checkout-api"},
              "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28", ...}}}
<< {"jsonrpc":"2.0","id":3,"result":{"resultType":"complete","isError":false,
    "structuredContent":{"service":"checkout-api","status":"degraded", ...}}}
```

Since 2026-07-28 every request carries its own version and client info in `_meta`. There is no session, so any server instance behind a load balancer can answer it.

## From tutorial to company

| Practice | Where | Why |
|---|---|---|
| Logs go to **stderr**, never stdout | `server/ops_server.py` | On stdio, stdout *is* the protocol. One `print()` breaks it. |
| **Validate every input** | `SERVICE_NAME` regex | The model writes the arguments. Treat them like user input. |
| **Expected errors** as `ToolError` | `get_service_status` | The model sees the message and can fix its call; crashes stay private. |
| **Typed output** | `ServiceStatus` model | The SDK publishes an `outputSchema`; clients get checked data. |
| **Read vs write tools** | `create_incident_note` | Clients can ask a human before a tool changes anything. |
| **HTTP + bearer token** | `production/secure_http_server.py` | One shared server, sign-in through your IdP, 401 without a token. |
| **Stateless** | the 2026-07-28 spec | Deploy on Cloud Run / Kubernetes behind a plain load balancer. |
| **Tests in-process** | `tests/` | `Client(mcp)` talks to the server object directly: fast, no ports. |

```bash
MCP_DEMO_TOKEN=let-me-in python -m production.secure_http_server
curl ... (no token)  -> 401 Unauthorized
curl ... (token)     -> 200 + the tool result
```

## Project structure

```text
calm-mcp/
├── raw/
│   ├── server_by_hand.py     # an MCP server in ~80 lines, no SDK
│   └── talk_by_hand.py       # send JSON lines, print replies
├── server/ops_server.py      # the real server: tools, resources, prompts, logging, validation
├── client/use_server.py      # what Claude / VS Code do under the hood
├── production/secure_http_server.py   # Streamable HTTP + token check
├── tests/test_ops_server.py  # pytest, in-process
├── data/                     # sample runbooks and service health
├── .mcp.json                 # portable client config for your team
└── docs/WALKTHROUGH.md       # every part explained: why, good, weak, next
```

## Security, in one list

- Treat tool descriptions and tool *output* as untrusted text: they can carry prompt injection.
- Give each server the **least privilege** it needs. Read-only by default.
- Install servers only from sources you trust, pinned to a version.
- Put a human confirmation in front of anything that writes, sends, pays or deletes.
- Log every tool call with who called it. You will need it in the incident review.

## Watch the video

**[MCP Explained: Build One from Scratch](https://www.youtube.com/@TheCalmEngineerTech)** on The Calm Engineer.

## License

MIT
