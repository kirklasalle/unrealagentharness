"""
Unreal Engine 5 Driver (`UE5MCPDriver`).

Connects to UE5 editors via:
  1. Epic's Native UE 5.8/5.9 HTTP MCP (`ToolsetRegistry`) at `http://127.0.0.1:8000/mcp`
     or auto-discovered `<project_root>/Saved/UnrealMCP/port.json`.
  2. UE 5.4-5.7 Remote Control HTTP API (`PUT /remote/object/call`, `GET /remote/info`)
     on port 30010 (`RemoteExecutionPort30010`).

Implemented purely with Python stdlib (`urllib.request`, `json`) under MIT License.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..logger import get_logger
from .base import BaseEngineDriver

logger = get_logger("UE5MCPDriver", "ue5_driver.log")


def _is_loopback_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Blocks HTTP 3xx redirects to prevent loopback-to-remote SSRF."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError(f"HTTP redirects are disabled for UE5MCPDriver (status {code} -> {newurl})")


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler)


class UE5MCPDriver(BaseEngineDriver):
    """Driver for Unreal Engine 5.x (HTTP MCP ToolsetRegistry + Remote Control API)."""

    driver_id = "ue5_mcp"
    generation = "UE5"

    def __init__(
        self,
        profile: Optional[Dict[str, Any]] = None,
        mcp_url: Optional[str] = None,
        remote_control_url: Optional[str] = None,
        bearer_token: Optional[str] = None,
        allow_remote: bool = False,
        timeout_s: float = 5.0,
        screenshots_dir: Optional[Path] = None,
    ) -> None:
        self.profile = profile or {}
        self.allow_remote = allow_remote
        self.timeout_s = timeout_s
        self.screenshots_dir = Path(screenshots_dir) if screenshots_dir else None
        self._rpc_id = 0
        self._cached_mode: Optional[str] = None
        self._mode_checked_at: float = 0.0
        self._mode_ttl_s: float = 10.0
        self.bearer_token = bearer_token or os.getenv("UAH_UE5_MCP_TOKEN", "").strip()

        discovered = self._discover_port_file()
        default_mcp = discovered.get("mcp_url") or self.profile.get("mcp_url") or "http://127.0.0.1:8000/mcp"
        default_rc = discovered.get("remote_control_url") or self.profile.get("remote_control_url") or "http://127.0.0.1:30010"
        if not self.bearer_token and discovered.get("token"):
            self.bearer_token = str(discovered["token"])

        self.mcp_url = str(mcp_url or os.getenv("UAH_UE5_MCP_URL", "") or default_mcp)
        self.remote_control_url = str(remote_control_url or os.getenv("UAH_UE5_RC_URL", "") or default_rc).rstrip("/")

    def _discover_port_file(self) -> Dict[str, Any]:
        """Auto-discovers `<project_root>/Saved/UnrealMCP/port.json` if present."""
        root_dir = self.profile.get("root_dir")
        if not root_dir:
            return {}
        cand = Path(root_dir) / "Saved" / "UnrealMCP" / "port.json"
        if cand.exists():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {}

    def _validate_url(self, url: str) -> None:
        if not self.allow_remote and not _is_loopback_url(url):
            raise ValueError(f"Refusing non-loopback UE5 endpoint '{url}' (set allow_remote=True to override).")

    def _http_json(
        self,
        url: str,
        method: str = "POST",
        payload: Optional[Dict[str, Any]] = None,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        self._validate_url(url)
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        if extra_headers:
            headers.update(extra_headers)
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with _NO_REDIRECT_OPENER.open(req, timeout=self.timeout_s) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            exc.close()
            self._cached_mode = None
            raise
        except Exception:
            self._cached_mode = None
            raise

    def _mcp_rpc(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self._rpc_id += 1
        body = {
            "jsonrpc": "2.0",
            "id": self._rpc_id,
            "method": method,
            "params": params or {},
        }
        return self._http_json(self.mcp_url, method="POST", payload=body)

    def _rc_call(
        self,
        object_path: str,
        function_name: str,
        parameters: Optional[Dict[str, Any]] = None,
        generate_transaction: bool = True,
    ) -> Dict[str, Any]:
        payload = {
            "objectPath": object_path,
            "functionName": function_name,
            "parameters": parameters or {},
            "generateTransaction": generate_transaction,
        }
        return self._http_json(f"{self.remote_control_url}/remote/object/call", method="PUT", payload=payload)

    def detect_mode(self, force_refresh: bool = False) -> Optional[str]:
        """Probes UE5 MCP HTTP endpoint first, then Remote Control API (cached briefly)."""
        now = time.monotonic()
        if not force_refresh and self._cached_mode is not None and (now - self._mode_checked_at) < self._mode_ttl_s:
            return self._cached_mode
        try:
            res = self._mcp_rpc("tools/call", {"name": "status", "arguments": {}})
            if "result" in res or "jsonrpc" in res:
                self._cached_mode = "native_mcp"
                self._mode_checked_at = now
                return "native_mcp"
        except Exception:
            pass
        try:
            res = self._http_json(f"{self.remote_control_url}/remote/info", method="GET")
            if isinstance(res, dict) and (res.get("HttpRoutes") or res.get("Routes") or "ok" in res or res):
                self._cached_mode = "remote_control"
                self._mode_checked_at = now
                return "remote_control"
        except Exception:
            pass
        self._cached_mode = None
        self._mode_checked_at = now
        return None

    def is_connected(self) -> bool:
        return self.detect_mode() is not None

    def status(self) -> Dict[str, Any]:
        mode = self.detect_mode(force_refresh=True)
        return {
            "driver": self.driver_id,
            "generation": self.generation,
            "connected": mode is not None,
            "mode": mode,
            "mcp_url": self.mcp_url,
            "remote_control_url": self.remote_control_url,
            "capabilities": self.capabilities(),
        }

    def capabilities(self) -> Dict[str, bool]:
        return {
            "native_mcp": True,
            "remote_control": True,
            "toolset_registry": True,
            "transactions": True,
            "python_remote_exec": True,
            "nanite_lumen": True,
        }

    def list_toolsets(self) -> Dict[str, Any]:
        return self._mcp_rpc("tools/call", {"name": "list_toolsets", "arguments": {}})

    def describe_toolset(self, toolset: str) -> Dict[str, Any]:
        return self._mcp_rpc("tools/call", {"name": "describe_toolset", "arguments": {"toolset": toolset}})

    def call_mcp_tool(self, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return self._mcp_rpc("tools/call", {"name": "call_tool", "arguments": {"tool": tool_name, "arguments": arguments or {}}})

    def execute_python(self, script: str) -> Dict[str, Any]:
        """Executes Python code inside UE5 via native MCP or Remote Control PythonScriptLibrary."""
        mode = self.detect_mode()
        if mode == "native_mcp":
            return self.call_mcp_tool("editor_run_python", {"code": script})
        return self._rc_call(
            "/Script/PythonScriptPlugin.Default__PythonScriptLibrary",
            "ExecutePythonCommand",
            {"PythonCommand": script},
            generate_transaction=True,
        )

    def execute_command(self, cmd: str) -> Dict[str, Any]:
        """Runs a UE5 console command via native MCP or Remote Control KismetSystemLibrary."""
        mode = self.detect_mode()
        try:
            if mode == "native_mcp":
                res = self.call_mcp_tool("execute_console_command", {"command": cmd})
                return {"success": True, "command": cmd, "mode": "native_mcp", "response": res}
            if mode == "remote_control":
                res = self._rc_call(
                    "/Script/Engine.Default__KismetSystemLibrary",
                    "ExecuteConsoleCommand",
                    {"Command": cmd},
                    generate_transaction=True,
                )
                return {"success": True, "command": cmd, "mode": "remote_control", "response": res}
            return {"success": False, "command": cmd, "error": "UE5 editor endpoint is not reachable."}
        except Exception as exc:
            return {"success": False, "command": cmd, "error": str(exc)}

    def spawn_actor(self, actor_class: str, location: List[float], properties: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        mode = self.detect_mode()
        loc = location if len(location) >= 3 else [0.0, 0.0, 0.0]
        if mode == "native_mcp":
            return self.call_mcp_tool("spawn_actor", {"class": actor_class, "location": loc, "properties": properties or {}})
        if mode == "remote_control":
            return self._rc_call(
                "/Script/UnrealEd.Default__EditorActorSubsystem",
                "SpawnActorFromClass",
                {"ActorClass": actor_class, "Location": {"X": loc[0], "Y": loc[1], "Z": loc[2]}},
                generate_transaction=True,
            )
        return {"success": False, "error": "UE5 editor endpoint is not reachable."}

    def build_modular_arena(self, items: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Translates `FormulaEngine.generate_ue5_modular_arena()` specs into live UE5 actor spawns."""
        if items is None:
            from ..formula_engine import FormulaEngine
            items = FormulaEngine.generate_ue5_modular_arena()
        results = []
        for item in items:
            actor_cls = f"/Script/Engine.{item.get('type', 'StaticMeshActor')}"
            loc = item.get("location", [0, 0, 0])
            props = {k: v for k, v in item.items() if k not in ("type", "location")}
            results.append(self.spawn_actor(actor_cls, loc, props))
        return {"success": all(r.get("success", True) for r in results), "spawned": len(results), "results": results}

    def inspect_scene(self, **kwargs: Any) -> Dict[str, Any]:
        mode = self.detect_mode()
        if mode == "native_mcp":
            return {"ok": True, "mode": "native_mcp", "scene": self.call_mcp_tool("get_level_actors", kwargs)}
        if mode == "remote_control":
            res = self._rc_call(
                "/Script/UnrealEd.Default__EditorActorSubsystem",
                "GetAllLevelActors",
                {},
                generate_transaction=False,
            )
            return {"ok": True, "mode": "remote_control", "scene": res}
        return {"ok": False, "error": "UE5 editor endpoint is not reachable."}

    def _candidate_screenshot_dirs(self) -> List[Path]:
        dirs: List[Path] = []
        if self.screenshots_dir is not None:
            dirs.append(self.screenshots_dir)
        root_dir = self.profile.get("root_dir")
        if root_dir:
            base = Path(root_dir) / "Saved" / "Screenshots"
            dirs.extend([base / "WindowsEditor", base / "Windows", base])
        return [d for d in dirs if d.exists()]

    def _find_latest_screenshot(self, after_mtime: float) -> Optional[Path]:
        candidates: List[Tuple[float, Path]] = []
        for sdir in self._candidate_screenshot_dirs():
            for png in sdir.glob("*.png"):
                try:
                    st = png.stat()
                    if st.st_mtime >= after_mtime and st.st_size > 0:
                        candidates.append((st.st_mtime, png))
                except OSError:
                    pass
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    def capture_viewport(
        self,
        resolution: str = "1280x720",
        timeout_s: float = 4.0,
        poll_interval_s: float = 0.08,
        **kwargs: Any,
    ) -> Optional[bytes]:
        """Triggers `HighResShot <resolution>` and polls Unreal's Screenshots directory for the PNG."""
        before_ts = time.time() - 0.05
        res = self.execute_command(f"HighResShot {resolution}")
        if not res.get("success"):
            return None
        if not self._candidate_screenshot_dirs():
            return None

        deadline = time.time() + timeout_s
        while time.time() < deadline:
            png_path = self._find_latest_screenshot(before_ts)
            if png_path is not None:
                try:
                    return png_path.read_bytes()
                except OSError:
                    pass
            time.sleep(poll_interval_s)
        return None
