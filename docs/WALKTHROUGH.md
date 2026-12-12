# Walkthrough: every part of Calm MCP

For each piece: **why it exists**, **what's good**, **what's weak**, and **what you'd do next**.

---

## 1. `raw/server_by_hand.py`: MCP with no SDK

**Why.** To prove MCP is not magic. It is JSON-RPC 2.0 messages, a handful of method names and agreed result shapes. Once you've seen the wire, SDK errors and client logs stop being mysterious.

**How it works.**
- Transport: one JSON object per line on stdin, one per line on stdout.
- `server/discover` answers "who are you, which versions, what capabilities?"
- `tools/list` returns each tool's `name`, `description` and `inputSchema` (JSON Schema).
- `tools/call` runs the tool and returns `content` (for the model) plus optional `structuredContent` (for programs).
- Every result has `resultType: "complete"`. List results carry cache hints, `ttlMs` and `cacheScope`.

**Good.** The official SDK client connects to it and calls the tool. That's the point of a protocol.

**Weak.** No schema validation, no HTTP, no auth, no resources or prompts, no error codes beyond the basics.

**Next.** Don't grow this file. Use the SDK.

---

## 2. `server/ops_server.py`: the real server

### `MCPServer(...)`
**Why.** The SDK writes the protocol for you: discovery, schemas from type hints, validation, errors, transports. In `mcp` 2.x the class is `MCPServer` (it was `FastMCP` in 1.x).

### Logging to stderr
**Why.** On stdio the client reads stdout as protocol. Any `print()` there corrupts the stream, and the symptom is a confusing "connection closed". Every log line goes to stderr with a timestamp, the tool name and the duration.

### `search_runbooks(query, limit)`
**Why.** Turns "checkout is throwing 502s" into the right runbook.
**Good.** The docstring is the description the model reads, so it says *when* to use the tool. `limit` is clamped to 1-5.
**Weak.** Keyword counting. **Next:** call the RAG search from the previous video (`calm-rag`) instead.

### `get_service_status(service) -> ServiceStatus`
**Why.** Live data the model cannot know.
**Good.** Input is validated with a strict regex; a Pydantic return type becomes an `outputSchema`; expected failures raise `ToolError`, so the model gets a message it can act on, while unexpected crashes are hidden from the client and logged in full on the server.
**Next.** Read from your real monitoring API (Datadog, Cloud Monitoring, Prometheus) with a timeout.

### `create_incident_note(service, summary)`
**Why.** Shows a *write* tool. Writes deserve more care than reads.
**Good.** Length limits, safe file names. The description says it writes, so clients can ask the user first.
**Next.** Post to your ticketing system and record *who* asked (from the auth token).

### Resource `runbook://{name}`
**Why.** Resources are data the *app* chooses to attach as context, different from tools, which the *model* chooses to call.
**Good.** The name is validated, which blocks `../../` path tricks.

### Prompt `incident_summary(service)`
**Why.** Prompts are templates the *user* picks, often shown as slash commands. They encode your team's best way of asking.

---

## 3. `client/use_server.py`

**Why.** This is exactly what Claude Desktop, VS Code or an agent framework does: launch or connect to the server, list tools, call them, read resources. In `mcp` 2.x, `Client` probes `server/discover` and falls back to the old `initialize` handshake for older servers.

---

## 4. `production/secure_http_server.py`

**Why.** stdio is one user on one machine. Companies run one shared server for many people and agents, so it goes over **Streamable HTTP**, behind sign-in.

**How.**
- Same tools, different transport: `mcp.run("streamable-http")`.
- Every request must carry `Authorization: Bearer <token>`. Without it: **401**.
- Headers `Mcp-Method` and `Mcp-Name` must match the body. Gateways use them to route, rate-limit and meter without parsing JSON. A mismatch gets **400**.
- Since 2026-07-28 there are no sessions, so it scales horizontally like any stateless web service.

**Weak.** The demo verifier compares a fixed string. **Next:** validate a JWT from your IdP (Okta, Entra ID, Google): signature, issuer, audience = this server's URL, expiry, scopes.

---

## 5. `tests/`

`Client(mcp)` connects to the server object in-process: no subprocess, no ports, milliseconds per test. Test the contract: the tool list, typed output, and that bad input returns `isError` instead of crashing.

---

## API vs MCP, in practice

**Without MCP**, to give a model your status API you write, per AI app:
1. a function schema in that vendor's format,
2. code that reads the model's tool call and calls your API,
3. code that formats the response back,
4. auth for that app.

**With MCP** you write the server once. Each client discovers the tools with `tools/list` and calls them with `tools/call`.

**When NOT to use MCP:** a fixed integration between two of your own services (just call the API), hot paths where every millisecond matters, or anything where a model shouldn't be choosing the action at all.

---

## How companies run MCP

| Area | Practice |
|---|---|
| **Registry** | An internal, approved list of MCP servers, pinned versions; no random installs. |
| **Gateway** | One MCP gateway in front of servers for auth, rate limits, audit logs and routing (`Mcp-Method` / `Mcp-Name` headers). |
| **Identity** | OAuth through the company IdP; tokens issued *for this server* (audience check). |
| **Least privilege** | Read-only tools by default; write tools need scopes and human confirmation. |
| **Observability** | Log tool, caller, duration, result size; trace with OpenTelemetry. |
| **Tool design** | Few task-shaped tools with clear descriptions beat 80 thin wrappers of every endpoint. |
| **Evaluation** | A test set of user requests and the tools that should be called, run in CI. |
