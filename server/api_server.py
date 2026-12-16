"""
FastAPI REST & WebSocket Server for Standalone Multi-Engine Agent Harness.
Exposes control endpoints, multi-provider chat dispatcher, log streaming, and viewport capture.
"""

import asyncio
import hmac
import io
import os
import secrets
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import core.bootstrap
from version import __version__
from core.config_manager import ConfigManager
from core.engine_controller import EngineController
from core.llm_engine import LLMEngine
from core.logger import get_logger
from core.nexus_bridge import NexusBridge
from core.ue1_constants import find_destructive_command
from server.mcp_unrealed import PROTOCOL_VERSION, SERVER_INFO, TOOL_DEFS, UnrealEdMCPServer

server_logger = get_logger("HarnessAPIServer", "harness_server.log")

active_websockets: List[WebSocket] = []

_DEFAULT_CORS_ORIGINS = [
    "http://127.0.0.1:9090",
    "http://localhost:9090",
]
_env_cors = os.getenv("UAH_API_CORS_ORIGINS", "").strip()
ALLOWED_CORS_ORIGINS: List[str] = (
    [o.strip() for o in _env_cors.split(",") if o.strip()] if _env_cors else _DEFAULT_CORS_ORIGINS
)

_env_roots = os.getenv("UAH_MCP_ROOTS", "").strip()
MCP_SANDBOX_ROOTS: List[Path] = (
    [Path(r.strip()) for r in _env_roots.split(os.pathsep) if r.strip()] if _env_roots else [_REPO_ROOT]
)
MCP_READ_ONLY: bool = os.getenv("UAH_MCP_READ_ONLY", "true").strip().lower() in ("1", "true", "yes")

config_mgr = ConfigManager()
controller = EngineController(config_mgr)
nexus = NexusBridge()
llm_engine = LLMEngine(config_mgr, controller, nexus)
mcp_server = UnrealEdMCPServer(
    roots=MCP_SANDBOX_ROOTS,
    log_path=_REPO_ROOT / "logs" / "mcp_http_audit.jsonl",
    read_only=MCP_READ_ONLY,
    config_mgr=config_mgr,
    controller=controller,
)


def _get_api_token() -> str:
    return getattr(app.state, "api_token", "")


def _is_valid_bearer(auth_header: Optional[str]) -> bool:
    token = _get_api_token()
    if not token or not auth_header:
        return False
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False
    return hmac.compare_digest(parts[1].strip(), token)


async def background_log_watcher():
    """Streams log deltas from the active UnrealEd engine to connected WebSocket clients."""
    while True:
        try:
            deltas = await asyncio.to_thread(controller.get_log_deltas)
            if deltas and active_websockets:
                dead: List[WebSocket] = []
                for line in deltas:
                    msg = {"event": "log_entry", "line": line}
                    for ws in list(active_websockets):
                        try:
                            await ws.send_json(msg)
                        except Exception:
                            if ws not in dead:
                                dead.append(ws)
                for ws in dead:
                    if ws in active_websockets:
                        active_websockets.remove(ws)
        except Exception:
            pass
        await asyncio.sleep(0.5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(background_log_watcher())
    yield
    task.cancel()


app = FastAPI(
    title="Unreal Tournament AI Agent Harness API (Universal Multi-Engine)",
    description="Standalone autonomous level design engine supporting UT99 GOTY, UTron Mod, UT2003, and UT2004.",
    version=__version__,
    lifespan=lifespan,
)
app.state.api_token = os.getenv("UAH_API_TOKEN", "").strip() or secrets.token_urlsafe(32)


@app.middleware("http")
async def require_bearer_auth(request: Request, call_next):
    if request.method != "OPTIONS":
        if not _is_valid_bearer(request.headers.get("authorization")):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized: Bearer token required."})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


class ExecRequest(BaseModel):
    commands: List[str]
    allow_destructive: bool = False


class SpawnActorRequest(BaseModel):
    actor_class: str
    location: List[float]
    properties: Optional[Dict[str, Any]] = None


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = None


class SwitchEngineRequest(BaseModel):
    engine_id: str


@app.get("/api/status")
def get_status():
    hwnd, edit_hwnd, pid = controller.find_unrealed_window()
    active_engine = config_mgr.get_active_engine_profile()
    return {
        "status": "online" if hwnd else "offline",
        "active_engine": active_engine.get("id"),
        "engine_name": active_engine.get("name"),
        "generation": active_engine.get("generation"),
        "unrealed_hwnd": hwnd,
        "edit_hwnd": edit_hwnd,
        "pid": pid,
        "nexus_connected": nexus.is_available,
    }


@app.get("/api/engine/profiles")
def get_engine_profiles():
    return {
        "active_engine": config_mgr.get_active_engine_id(),
        "profiles": config_mgr.get_all_engine_profiles(),
    }


@app.post("/api/engine/switch")
def switch_engine(req: SwitchEngineRequest):
    ok = config_mgr.set_active_engine_id(req.engine_id)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Engine profile '{req.engine_id}' not found.")
    controller._refresh_paths()
    return {"status": "success", "active_engine": req.engine_id}


@app.post("/api/exec")
def execute_commands(req: ExecRequest):
    if not req.allow_destructive:
        bad_cmd = find_destructive_command(req.commands)
        if bad_cmd:
            mcp_server.journal.record({"ts": time.time(), "route": "/api/exec", "ok": False, "blocked_cmd": bad_cmd})
            raise HTTPException(
                status_code=400,
                detail=f"Destructive command '{bad_cmd}' blocked; pass allow_destructive=true to confirm.",
            )
    results = controller.execute_batch(req.commands)
    mcp_server.journal.record({
        "ts": time.time(),
        "route": "/api/exec",
        "ok": True,
        "command_count": len(req.commands),
        "engine_id": config_mgr.get_active_engine_id(),
    })
    return {"status": "success", "results": results}


@app.post("/api/spawn_actor")
def spawn_actor(req: SpawnActorRequest):
    loc = req.location if len(req.location) >= 3 else [0.0, 0.0, 0.0]
    cmds = [
        f"BRUSH MOVETO X={loc[0]} Y={loc[1]} Z={loc[2]}",
        f"ACTOR ADD CLASS={req.actor_class}",
        "FLUSH",
    ]
    results = controller.execute_batch(cmds)
    return {"status": "success", "commands": cmds, "results": results}


@app.post("/api/chat")
def chat(req: ChatRequest):
    resp = llm_engine.chat(req.message, req.history)
    return resp


@app.get("/api/viewport")
def get_viewport():
    img_bytes = controller.capture_viewport_image()
    if not img_bytes:
        raise HTTPException(status_code=404, detail="Viewport capture unavailable or UnrealEd not found.")
    return Response(content=img_bytes, media_type="image/png")


@app.get("/api/mcp/info")
def get_mcp_info():
    drv = controller.get_driver()
    return {
        "server": SERVER_INFO,
        "protocol_version": PROTOCOL_VERSION,
        "tool_count": len(TOOL_DEFS),
        "tools": [t["name"] for t in TOOL_DEFS],
        "active_driver": drv.driver_id,
        "capabilities": drv.capabilities(),
    }


@app.post("/mcp")
async def mcp_http_endpoint(request: Request):
    if not _is_valid_bearer(request.headers.get("authorization")):
        raise HTTPException(status_code=401, detail="Unauthorized: Bearer token required.")
    try:
        payload = await request.json()
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32700, "message": f"Parse error: {exc}"},
        }
    resp = mcp_server.handle_jsonrpc(payload)
    if resp is None:
        return Response(status_code=204)
    return resp


@app.websocket("/ws/logs")
async def websocket_logs(ws: WebSocket):
    auth_header = ws.headers.get("authorization")
    qp_token = ws.query_params.get("token", "")
    token_ok = _is_valid_bearer(auth_header) or (
        bool(qp_token) and hmac.compare_digest(qp_token, _get_api_token())
    )
    if not token_ok:
        await ws.close(code=1008)
        return
    await ws.accept()
    active_websockets.append(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if ws in active_websockets:
            active_websockets.remove(ws)
    except Exception:
        if ws in active_websockets:
            active_websockets.remove(ws)
