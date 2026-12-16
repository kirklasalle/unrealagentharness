# Unreal Agent Harness REST, WebSocket & MCP HTTP API Reference (`v3.4.0`)

The UAH automation server (`server/api_server.py`) exposes authenticated HTTP REST endpoints, a Streamable HTTP Model Context Protocol (`POST /mcp`) endpoint, and a live `Editor.log` WebSocket stream (`WS /ws/logs`).

- **Default Base URL:** `http://127.0.0.1:9090`
- **WebSocket URL:** `ws://127.0.0.1:9090/ws/logs`
- **CORS Policy:** Restricted strictly to loopback origins (`127.0.0.1` / `localhost` on ports `3000`, `5173`, `8000`, `8080`, `9090`).

---

## 1. Authentication

Every `/api/*` endpoint, `POST /mcp`, and `WS /ws/logs` requires Bearer token authentication:

- Set `UAH_API_TOKEN` in the environment before launching `server/api_server.py`, or let the server generate a CSPRNG token at startup (`app.state.api_token`, logged in masked form as `<prefix>...`).
- Pass `Authorization: Bearer <token>` on all HTTP requests (`401 Unauthorized` when missing or mismatched).
- For `WS /ws/logs`, pass either `Authorization: Bearer <token>` or `?token=<token>` (`1008 Policy Violation` close when invalid).

---

## 2. REST Endpoints

### `GET /api/status`
Returns active engine connection state, attached window handle, active engine profile summary, active LLM profile, and API version (`3.4.0`).

### `GET /api/engine/profiles`
Lists all configured multi-engine profiles (`ut99_goty`, `ut99_utron`, `ut99_chaosut`, `ut99_tacticalops`, `ut2003`, `ut2004`, `ut2004_utron2004`, `ue5`, plus any custom `config/engines/*.toml` profiles).

### `POST /api/engine/switch`
Switches the active target engine profile.
```json
{
  "engine_id": "ut99_goty"
}
```

### `POST /api/exec`
Executes staged UnrealEd commands on the active engine controller.
```json
{
  "commands": ["BRUSH MOVETO X=0 Y=0 Z=0", "ACTOR ADD CLASS=Engine.Light", "MAP REBUILD"],
  "allow_destructive": false
}
```
> Destructive commands (`MAP NEW`, `ACTOR DELETE`, `OBJ GARBAGE`, multiline destructive payloads) are rejected with HTTP `400` unless `"allow_destructive": true` is explicitly passed.

### `POST /api/spawn_actor`
Moves the builder brush to `[x, y, z]` and spawns the requested Unreal actor class (`ACTOR ADD CLASS=...`).
```json
{
  "actor_class": "Botpack.ShockRifle",
  "location": [256.0, 0.0, 48.0]
}
```

### `POST /api/chat`
Routes a natural-language prompt through `LLMEngine` (35 tool definitions + UKS RAG context) and returns assistant text plus executed tool trace.
```json
{
  "message": "Inspect the current map layout and check PlayerStart clearances.",
  "include_viewport": false
}
```

### `GET /api/viewport`
Captures the active UnrealEd viewport and returns a base64-encoded PNG image plus HOM/contrast analysis.

---

## 3. Embedded MCP Over HTTP (`POST /mcp` & `GET /api/mcp/info`)

- **`GET /api/mcp/info`:** Returns `serverInfo` (`{"name": "unrealed99-mcp", "version": "3.4.0"}`), supported tools (`ue_status`, `ue_inspect`, `ue_build`, `ue_exec`, `ue_tx`, `ue_capture`, `ue_playtest`), and read-only / sandbox configuration.
- **`POST /mcp`:** Dispatches JSON-RPC 2.0 MCP (`2025-11-25`) requests directly through the sandboxed `mcp_server` (`roots=[_REPO_ROOT], read_only=True`). Notifications return HTTP `204`.

---

## 4. WebSocket Log Stream (`WS /ws/logs`)

Streams newly tailed lines from the active UnrealEd / engine log file in real time using offloaded background polling. Clients that do not authenticate with a valid token are closed with code `1008`.
