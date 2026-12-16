"""
Phase D Client Driver: Native OldUnreal 469e In-Process Editor Bridge & UCC Runner.

Auto-discovers `<system_dir>/_uah_native_bridge.json` written by the optional C++ DLL
(`native/ue1_469e_bridge/`), connects strictly over loopback (`127.0.0.1`) with bearer-token
authentication over newline-delimited JSON-RPC 2.0, and falls back transparently to
`UE1Win32Driver` if the native DLL is not loaded.
"""

from __future__ import annotations

import base64
import json
import socket
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..logger import get_logger
from .base import BaseEngineDriver

logger = get_logger("UE1NativeBridge", "ue1_native_bridge.log")


class UE1NativeBridgeDriver(BaseEngineDriver):
    """TCP JSON-RPC 2.0 client for the OldUnreal 469e in-process UnrealEd DLL."""

    driver_id = "ue1_native_bridge"
    generation = "UE1"

    def __init__(
        self,
        system_dir: Path,
        fallback_driver: Optional[BaseEngineDriver] = None,
        timeout_s: float = 3.0,
    ) -> None:
        self.system_dir = Path(system_dir)
        self.handshake_file = self.system_dir / "_uah_native_bridge.json"
        self.fallback_driver = fallback_driver
        self.timeout_s = timeout_s
        self._rpc_id = 0

    def read_handshake(self) -> Optional[Dict[str, Any]]:
        if not self.handshake_file.exists():
            return None
        try:
            data = json.loads(self.handshake_file.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return None
            host = str(data.get("host", "127.0.0.1"))
            if host not in ("127.0.0.1", "localhost", "::1"):
                logger.warning(f"Ignoring non-loopback native bridge host: {host}")
                return None
            port = int(data.get("port", 0))
            if port <= 0 or port > 65535:
                return None
            return {
                "host": host,
                "port": port,
                "token": str(data.get("token", "")),
                "pid": data.get("pid"),
                "protocol": data.get("protocol", "uah-ue1-bridge/1.0"),
            }
        except Exception as exc:
            logger.debug(f"Failed reading native bridge handshake: {exc}")
            return None

    def _call(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        hs = self.read_handshake()
        if hs is None:
            raise ConnectionError("Native bridge handshake file not found.")
        self._rpc_id += 1
        req = {
            "jsonrpc": "2.0",
            "id": self._rpc_id,
            "token": hs["token"],
            "method": method,
            "params": params or {},
        }
        payload = (json.dumps(req) + "\n").encode("utf-8")
        with socket.create_connection((hs["host"], hs["port"]), timeout=self.timeout_s) as sock:
            sock.settimeout(self.timeout_s)
            sock.sendall(payload)
            chunks: List[bytes] = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if b"\n" in data:
                    break
        raw = b"".join(chunks).decode("utf-8", errors="replace").splitlines()[0]
        resp = json.loads(raw)
        if "error" in resp and resp["error"] is not None:
            err = resp["error"]
            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise RuntimeError(f"Native bridge RPC error ({method}): {msg}")
        return resp.get("result", {})

    def ping(self) -> bool:
        try:
            res = self._call("ping", {})
            return bool(res.get("ok", False))
        except Exception:
            return False

    def is_connected(self) -> bool:
        if self.ping():
            return True
        if self.fallback_driver is not None:
            return self.fallback_driver.is_connected()
        return False

    def status(self) -> Dict[str, Any]:
        hs = self.read_handshake()
        native_alive = self.ping() if hs else False
        return {
            "driver": self.driver_id if native_alive else (self.fallback_driver.driver_id if self.fallback_driver else self.driver_id),
            "generation": self.generation,
            "native_bridge_active": native_alive,
            "handshake_file": str(self.handshake_file),
            "port": hs["port"] if hs else None,
            "connected": native_alive or (self.fallback_driver.is_connected() if self.fallback_driver else False),
            "capabilities": self.capabilities(),
        }

    def capabilities(self) -> Dict[str, bool]:
        native_alive = self.ping()
        return {
            "csg_t3d": True,
            "transactions": True,
            "live_map_export": True,
            "native_exec": native_alive,
            "native_collision_query": native_alive,
            "win32_fallback": self.fallback_driver is not None,
        }

    def execute_command(self, cmd: str) -> Dict[str, Any]:
        try:
            res = self._call("exec", {"command": cmd})
            return {
                "success": bool(res.get("ok", True)),
                "command": cmd,
                "method": "native_bridge",
                "output": res.get("output", ""),
                "log_deltas": [line for line in str(res.get("output", "")).splitlines() if line.strip()],
            }
        except Exception as exc:
            if self.fallback_driver is not None:
                return self.fallback_driver.execute_command(cmd)
            return {"success": False, "command": cmd, "error": str(exc)}

    def query_actors(self, actor_class: Optional[str] = None) -> Dict[str, Any]:
        params = {"class": actor_class} if actor_class else {}
        return self._call("query_actors", params)

    def point_check(
        self,
        x: float,
        y: float,
        z: float,
        radius: float = 17.0,
        half_height: float = 39.0,
    ) -> Dict[str, Any]:
        return self._call("point_check", {
            "location": [float(x), float(y), float(z)],
            "extent": [float(radius), float(radius), float(half_height)],
        })

    def line_check(
        self,
        start: Tuple[float, float, float],
        end: Tuple[float, float, float],
        extent: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> Dict[str, Any]:
        return self._call("line_check", {
            "start": [float(v) for v in start],
            "end": [float(v) for v in end],
            "extent": [float(v) for v in extent],
        })

    def inspect_scene(self, **kwargs: Any) -> Dict[str, Any]:
        if self.ping():
            try:
                actors = self.query_actors()
                return {"ok": True, "source": "native_bridge", **actors}
            except Exception:
                pass
        if self.fallback_driver is not None:
            return self.fallback_driver.inspect_scene(**kwargs)
        return {"ok": False, "error": "Native bridge not connected and no fallback driver available."}

    def capture_viewport(self, **kwargs: Any) -> Optional[bytes]:
        if self.ping():
            try:
                res = self._call("get_viewport_frame", {})
                b64 = res.get("base64_png")
                if b64:
                    return base64.b64decode(b64)
            except Exception:
                pass
        if self.fallback_driver is not None:
            return self.fallback_driver.capture_viewport(**kwargs)
        return None


class UCCCommandletRunner:
    """Safe wrapper around Unreal Tournament `UCC.exe` commandlets (make, batchexport, UahAudit)."""

    def __init__(self, system_dir: Path) -> None:
        self.system_dir = Path(system_dir)
        self.ucc_path = self.system_dir / "UCC.exe"

    def is_available(self) -> bool:
        return self.ucc_path.exists()

    def run_commandlet(self, commandlet_name: str, args: Optional[List[str]] = None, timeout_s: float = 60.0) -> Dict[str, Any]:
        if not self.is_available():
            return {"ok": False, "error": f"UCC.exe not found at {self.ucc_path}"}
        cmd = [str(self.ucc_path), commandlet_name, *(args or [])]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.system_dir),
                capture_output=True,
                text=True,
                shell=False,
                timeout=timeout_s,
            )
            return {
                "ok": proc.returncode == 0,
                "returncode": proc.returncode,
                "command": cmd,
                "stdout": proc.stdout[-4000:],
                "stderr": proc.stderr[-2000:],
            }
        except Exception as exc:
            return {"ok": False, "command": cmd, "error": str(exc)}

    def run_make(self, ini_file: Optional[str] = None, timeout_s: float = 120.0) -> Dict[str, Any]:
        args = [f"INI={ini_file}"] if ini_file else []
        return self.run_commandlet("make", args=args, timeout_s=timeout_s)

    def run_audit(self, target: str, timeout_s: float = 60.0) -> Dict[str, Any]:
        return self.run_commandlet("UahAudit", args=[target], timeout_s=timeout_s)
