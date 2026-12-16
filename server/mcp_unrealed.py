"""
unrealed99-mcp — Dedicated Model Context Protocol (MCP) Server for UnrealEd 99/GOTY & UAH.

Implements JSON-RPC 2.0 (MCP `2025-11-25` / `2024-11-05`) over stdio and HTTP with:
  - Compact 7-tool fused schema (< 1,400 tokens) + zero-token MCP Resources & Prompts
  - Strict argument & unknown-key validation before tool execution
  - `--root` path-confinement sandbox (resolves symlinks and `..`)
  - `--read-only` mode and destructive-command guard (`MAP NEW`, `ACTOR DELETE`, `OBJ GARBAGE`)
  - Append-only JSONL audit journal (`--log`) aligned with the Agentic Sacred Covenant
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if __name__ == "__main__":
    os.environ.setdefault("UAH_MCP_STDIO", "1")

from core.ue1_constants import (
    DESTRUCTIVE_CMD_PATTERNS,
    PathSandbox,
    find_destructive_command,
    sanitize_filename_stem,
)
from version import __version__

PROTOCOL_VERSION = "2025-11-25"
SERVER_INFO = {"name": "unrealed99-mcp", "version": __version__}
MAX_FRAME_BYTES = 16 * 1024 * 1024

TOPICS: Dict[str, str] = {
    "t3d_grammar": (
        "UT99/UE1 T3D Map Structure: Begin Map -> LevelInfo0 -> CSG_Active Brush0 -> "
        "CSG_Subtract world shells -> CSG_Add solids -> PF_Semisolid (PolyFlags=32) detail brushes -> "
        "Actors (PlayerStart +50 UU above floor, Lights, PathNodes, Weapons) -> End Map. "
        "Max polygon vertices: 16 (FPoly::MAX_VERTICES). Always use unit outward face normals."
    ),
    "ut99_textures": (
        "Verified UT99 UTX packages: UTtech1.utx (rClfFlr2, bmwall3, bmCeiling3, bmTrim), "
        "UTtech2.utx (rCFlr14x, rClfWl2), Ancient.utx (FLOOR2B, BRIXG, TRIM1A), "
        "NaliCast.utx (CasFLOR, OldWallH, steps), GenEarth.utx (Grass, path, Rockfac1), "
        "GenFluid.utx (Water.Water1), ShaneDay.utx (Daysky), SkyBox.utx (Lnd_1..4, nebula), "
        "SpaceFX.utx (nebula3, planet1..4), ShaneChurch.utx (Bwood)."
    ),
    "exec_cmds": (
        "Core UnrealEd Exec commands: MAP NEW | MAP IMPORT FILE=... | MAP EXPORT FILE=... | "
        "MAP SAVE FILE=... | MAP REBUILD | LIGHT APPLY | PATHS BUILD | MAP CHECK | FLUSH | "
        "OBJ LOAD FILE=... PACKAGE=... | OBJ LIST CLASS=Texture | BRUSH MOVETO X= Y= Z= | "
        "BRUSH IMPORT FILE=... | ACTOR ADD CLASS=... | TRANSACTION BEGIN/END/UNDO/REDO | CAMERA MOVETO ..."
    ),
    "poly_flags": (
        "UE1 PolyFlags bitmask (UnObjBas.h): 0=Normal, 1=PF_Invisible, 2=PF_Masked, 4=PF_Translucent, "
        "8=PF_NotSolid, 32=PF_Semisolid (0 BSP cuts!), 64=PF_Modulated, 128=PF_FakeBackdrop (SkyBox), "
        "256=PF_TwoSided, 4194304=PF_Unlit, 67108864=PF_Portal (ZonePortal), "
        "4194432=PF_FakeBackdrop|PF_Unlit (Sky Aperture)."
    ),
    "presets": (
        "Available ue_build presets: tournament_arena, valley_fortress, desert_ruins, moonbase_crater, "
        "unreal1_sanctuary, skybox_day, skybox_night, skybox_space, skybox_alien, skybox_hellfire, "
        "utron_disc_arena, utron_hub_city, utron_mcp_core, ut2004_arena, ue5_modular_arena."
    ),
    "spatial_layout": (
        "Use `core.t3d_inspector` relational helpers (`place_on_floor`, `align_to_wall`, `connect_portal`) "
        "and `assertions` (`has_playerstart`, `grounded(PlayerStart)`, `capsule_fit(PlayerStart)`, "
        "`has_skybox`, `max_path_gap <= 700`, `min_start_spacing >= 128`, `within_budget`) to prevent coordinate drift."
    ),
    "sculta_prop": (
        "Optional Sculta prop pipeline (GPL-3.0 external CLI): `prop_sculta` runs `sculta eval --strict --out .obj`, "
        "scales 64 UU/m, grid-snaps, fan-triangulates <=16 verts, and writes a PolyFlags=32 Semi-Solid `.t3d` brush."
    ),
    "swarm": (
        "Phase 3 LevelDesignSwarm: coordinates MasterArchitect, AestheticLighting, NavigationBalance, and "
        "EncounterObjective agents over AMTP v3.0 & Chirpy milestones. Invoke via `ue_build(swarm_brief=..., gametype='DM|CTF|RPG|ONS', theme=...)`."
    ),
    "headless_ci": (
        "Phase 4 Headless CI/CD & 16-Bot QA: run `python -m tools.uah_build --preset ... --certify --render-preview --json` "
        "or pass `bot_log_path` + `heatmap_out` to `ue_playtest` for death heatmap & bottleneck scoring."
    ),
    "transpiler": (
        "Phase 5 UniversalLevelTranspiler: bidirectional UE1 <-> UE2.5 <-> UE5 transpilation via `uah.level_ir.v1`. "
        "Invoke via `ue_build(transpile_from='<path>', target_generation='UE1|UE2.5|UE5')`."
    ),
}

TOOL_DEFS: List[Dict[str, Any]] = [
    {
        "name": "ue_status",
        "description": "Report active engine profile, UnrealEd attach state, driver capabilities, and UCC/Sculta availability.",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "engine_id": {"type": "string", "description": "Optional engine profile id to inspect or switch to."},
                "check_drivers": {"type": "boolean", "description": "Probe driver & sidecar endpoints."},
            },
        },
    },
    {
        "name": "ue_inspect",
        "description": (
            "Inspect live UnrealEd map (via MAP EXPORT) or a T3D file: delta-first scene graph, "
            "Layer A craftsmanship lint, spatial assertions, optional offline preview PNG, or lazy topic docs."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "path": {"type": "string", "description": "Optional .t3d path (omit to export live UnrealEd map)."},
                "live": {"type": "boolean", "description": "Force live MAP EXPORT inspection."},
                "lint": {"type": "boolean", "description": "Run Layer A craftsmanship checks (default true)."},
                "include_contacts": {"type": "boolean", "description": "Include non-disjoint brush/actor contact graph."},
                "assertions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Spatial contracts (e.g. ['has_playerstart', 'capsule_fit(PlayerStart)']).",
                },
                "render_preview": {"type": "boolean", "description": "Also return an offline 4-view PNG preview."},
                "topic": {
                    "type": "string",
                    "enum": sorted(TOPICS.keys()),
                    "description": "Load on-demand UnrealEd reference specification.",
                },
            },
        },
    },
    {
        "name": "ue_build",
        "description": (
            "Fused 1-turn level/prop builder: synthesize preset, validate/repair T3D, convert OBJ/Sculta prop to "
            "Semi-Solid T3D, checkpoint, execute in UnrealEd, and optionally return preview PNG."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "preset": {"type": "string", "description": "UAH preset name (see inspect topic='presets')."},
                "swarm_brief": {"type": "string", "description": "Phase 3 4-agent swarm brief to synthesize a level."},
                "gametype": {"type": "string", "enum": ["DM", "CTF", "RPG", "ONS"], "description": "Swarm gametype."},
                "theme": {"type": "string", "description": "Swarm texture/HSV lighting theme (e.g. industrial, cyber, ancient)."},
                "transpile_from": {"type": "string", "description": "Source .t3d or UE5 JSON path to cross-engine transpile."},
                "target_generation": {"type": "string", "enum": ["UE1", "UE2.5", "UE5"], "description": "Transpiler target engine."},
                "detail_level": {"type": "string", "enum": ["standard", "high", "ultra"]},
                "t3d_path": {"type": "string", "description": "Existing .t3d map/brush file to validate, repair, and import."},
                "commands": {"type": "array", "items": {"type": "string"}, "description": "Raw command list to stage-execute."},
                "prop_sculta": {"type": "string", "description": "Optional Sculta-Pipe source to convert into a Semi-Solid UT99 prop."},
                "prop_recipe": {
                    "type": "string",
                    "enum": ["fortress_statue", "desert_obelisk", "desert_urn", "moonbase_radar", "moonbase_console"],
                    "description": "Curated Sculta hero prop recipe (produces Semi-Solid .t3d + optional _d.3d/_a.3d Vertex Mesh).",
                },
                "prop_obj": {"type": "string", "description": "Optional Wavefront .obj path to convert into a Semi-Solid UT99 prop."},
                "prop_name": {"type": "string", "description": "Name for generated prop brush (default ScultaProp)."},
                "compile_vertex_mesh": {"type": "boolean", "description": "Compile UT99 _d.3d/_a.3d + .uc Vertex Mesh alongside Semi-Solid T3D (default true)."},
                "allow_npx_fallback": {"type": "boolean", "description": "Allow `npx -y` pinned WASM fallback when native `sculta` CLI is absent (default false)."},
                "auto_checkpoint": {"type": "boolean", "description": "Save checkpoint before executing (default true)."},
                "rebuild": {"type": "boolean", "description": "Include MAP REBUILD + LIGHT APPLY + PATHS BUILD."},
                "capture": {"type": "boolean", "description": "Return preview PNG inline (live if attached, else offline quad)."},
                "preview_path": {"type": "string", "description": "Optional path to write preview PNG."},
                "dry_run": {"type": "boolean", "description": "Generate & validate without injecting into live UnrealEd."},
            },
        },
    },
    {
        "name": "ue_exec",
        "description": "Run UnrealEd Exec commands with log-sentinel sync and optional TRANSACTION BEGIN/END wrapper.",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["commands"],
            "properties": {
                "commands": {"type": "array", "items": {"type": "string"}},
                "sync": {"type": "boolean", "description": "Wait for Editor.log delta settle (default true)."},
                "transaction": {"type": "boolean", "description": "Wrap batch in TRANSACTION BEGIN/END."},
                "allow_destructive": {"type": "boolean", "description": "Required true for MAP NEW, ACTOR DELETE, or OBJ GARBAGE."},
            },
        },
    },
    {
        "name": "ue_tx",
        "description": "Manage undo/redo and T3D scene checkpoints (checkpoint, rollback, undo, redo, list).",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["action"],
            "properties": {
                "action": {"type": "string", "enum": ["checkpoint", "rollback", "undo", "redo", "list"]},
                "tag": {"type": "string", "description": "Checkpoint tag (default 'default')."},
                "source_t3d": {"type": "string", "description": "Optional T3D path to snapshot for checkpoint."},
            },
        },
    },
    {
        "name": "ue_capture",
        "description": "Capture live UnrealEd viewport or offline T3D quad-view PNG with optional camera auto-framing.",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "viewport": {
                    "type": "string",
                    "enum": ["perspective", "top", "front", "side", "quad", "offline_quad", "offline_top", "offline_iso"],
                },
                "t3d_path": {"type": "string", "description": "T3D path for offline rendering."},
                "frame_target": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Optional [min_x,min_y,min_z,max_x,max_y,max_z] bbox to auto-frame live camera.",
                },
                "add_grid": {"type": "boolean", "description": "Overlay alignment grid on live capture."},
                "art_direct": {"type": "boolean", "description": "Run iterative multi-angle VisualArtDirector critique & polish loop."},
                "max_passes": {"type": "integer", "description": "Max art-direction iterations (1-4, default 2)."},
                "auto_apply": {"type": "boolean", "description": "Automatically apply lighting/contrast directives between passes (default false)."},
                "save_path": {"type": "string", "description": "Optional path to save captured PNG."},
            },
        },
    },
    {
        "name": "ue_playtest",
        "description": "Save/preflight current map and launch UnrealTournament/game playtest (or dry_run verification).",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "map_name": {"type": "string", "description": "Target map stem or 'Current'."},
                "game_type": {"type": "string", "description": "GameType class (e.g. Botpack.DeathMatchPlus)."},
                "num_bots": {"type": "integer", "description": "Number of bots to spawn (0-16)."},
                "bot_log_path": {"type": "string", "description": "Optional botmatch log path to analyze for heatmaps & bottlenecks."},
                "heatmap_out": {"type": "string", "description": "Optional PNG path for top-down bot death heatmap."},
                "dry_run": {"type": "boolean", "description": "Validate preflight gates without launching game binary."},
            },
        },
    },
]

MUTATING_TOOLS = {"ue_build", "ue_exec", "ue_tx", "ue_playtest"}


class AuditJournal:
    """Append-only JSONL tool call audit log (Sacred Covenant Law 9)."""

    def __init__(self, log_path: Optional[Path] = None) -> None:
        self.log_path = Path(log_path) if log_path else None
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, entry: Dict[str, Any]) -> None:
        if self.log_path is None:
            return
        try:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry) + "\n")
        except Exception:
            pass


def _validate_against_schema(schema: Dict[str, Any], args: Any) -> Optional[str]:
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return f"ERR: arguments must be an object, got {type(args).__name__}"

    props = schema.get("properties", {})
    if schema.get("additionalProperties", True) is False:
        unknown = sorted(set(args.keys()) - set(props.keys()))
        if unknown:
            return f"ERR: unknown argument(s): {', '.join(unknown)}"

    for req_key in schema.get("required", []):
        if req_key not in args or args[req_key] is None:
            return f"ERR: missing required argument '{req_key}'"

    for key, val in args.items():
        if val is None or key not in props:
            continue
        spec = props[key]
        expected = spec.get("type")
        if expected == "string":
            if not isinstance(val, str):
                return f"ERR: '{key}' must be a string, got {type(val).__name__}"
        elif expected == "boolean":
            if not isinstance(val, bool):
                return f"ERR: '{key}' must be a boolean, got {type(val).__name__}"
        elif expected == "integer":
            if isinstance(val, bool) or not isinstance(val, int):
                return f"ERR: '{key}' must be an integer, got {type(val).__name__}"
        elif expected == "number":
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                return f"ERR: '{key}' must be a number, got {type(val).__name__}"
        elif expected == "array":
            if not isinstance(val, list):
                return f"ERR: '{key}' must be an array, got {type(val).__name__}"
            item_t = spec.get("items", {}).get("type")
            if item_t == "string" and any(not isinstance(x, str) for x in val):
                return f"ERR: all items in '{key}' must be strings"
            if item_t == "number" and any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in val):
                return f"ERR: all items in '{key}' must be numbers"
        if "enum" in spec and val not in spec["enum"]:
            return f"ERR: '{key}' must be one of {spec['enum']}, got {val!r}"
    return None


class UnrealEdMCPServer:
    """Core MCP dispatcher for `unrealed99-mcp` (shared by stdio and FastAPI HTTP)."""

    def __init__(
        self,
        roots: Optional[List[Path]] = None,
        log_path: Optional[Path] = None,
        read_only: bool = False,
        config_mgr: Any = None,
        controller: Any = None,
    ) -> None:
        from core.config_manager import ConfigManager
        from core.engine_controller import EngineController
        from core.vision_inspector import VisionInspector

        self.sandbox = PathSandbox(roots)
        self.journal = AuditJournal(log_path)
        self.read_only = read_only
        self.config_mgr = config_mgr or ConfigManager()
        self.controller = controller or EngineController(self.config_mgr)
        self.vision = VisionInspector()
        self._learning_engine: Any = None
        self._tool_schemas = {t["name"]: t["inputSchema"] for t in TOOL_DEFS}

    def handle_jsonrpc(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or "method" not in req:
            return {
                "jsonrpc": "2.0",
                "id": req.get("id") if isinstance(req, dict) else None,
                "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 request."},
            }

        req_id = req.get("id")
        method = str(req["method"])
        params = req.get("params") or {}

        # Notifications have no id and expect no response
        if req_id is None and method.startswith("notifications/"):
            return None

        try:
            if method == "initialize":
                client_proto = params.get("protocolVersion") if isinstance(params, dict) else None
                result = {
                    "protocolVersion": client_proto if client_proto in ("2024-11-05", "2025-03-26", "2025-11-25") else PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                        "prompts": {"listChanged": False},
                    },
                    "serverInfo": SERVER_INFO,
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOL_DEFS}
            elif method == "tools/call":
                name = params.get("name")
                arguments = params.get("arguments") or {}
                result = self._call_tool(name, arguments)
            elif method == "resources/list":
                result = {"resources": self._list_resources()}
            elif method == "resources/read":
                result = self._read_resource(str(params.get("uri", "")))
            elif method == "prompts/list":
                result = {"prompts": self._list_prompts()}
            elif method == "prompts/get":
                result = self._get_prompt(str(params.get("name", "")), params.get("arguments") or {})
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }

    @staticmethod
    def _text_result(payload: Any, is_error: bool = False, image_b64: Optional[str] = None) -> Dict[str, Any]:
        text = payload if isinstance(payload, str) else json.dumps(payload, indent=2)
        content: List[Dict[str, Any]] = [{"type": "text", "text": text}]
        if image_b64:
            content.append({"type": "image", "data": image_b64, "mimeType": "image/png"})
        return {"content": content, "isError": is_error}

    def _call_tool(self, name: Any, arguments: Dict[str, Any]) -> Dict[str, Any]:
        started = time.time()
        if not isinstance(name, str) or name not in self._tool_schemas:
            return self._text_result(f"ERR: unknown tool '{name}'", is_error=True)

        err = _validate_against_schema(self._tool_schemas[name], arguments)
        if err:
            self.journal.record({"ts": time.time(), "tool": name, "ok": False, "error": err})
            return self._text_result(err, is_error=True)

        if self.read_only:
            ro_err = self._check_read_only_violation(name, arguments)
            if ro_err:
                self.journal.record({"ts": time.time(), "tool": name, "ok": False, "error": ro_err})
                return self._text_result(ro_err, is_error=True)

        try:
            handler = getattr(self, f"_tool_{name}")
            res = handler(arguments)
            dur_ms = round((time.time() - started) * 1000.0, 2)
            self.journal.record({
                "ts": time.time(),
                "tool": name,
                "ok": not res.get("isError", False),
                "duration_ms": dur_ms,
                "engine_id": self.config_mgr.get_active_engine_id(),
            })
            return res
        except PermissionError as exc:
            dur_ms = round((time.time() - started) * 1000.0, 2)
            self.journal.record({"ts": time.time(), "tool": name, "ok": False, "duration_ms": dur_ms, "error": str(exc)})
            return self._text_result(f"ERR: sandbox violation: {exc}", is_error=True)
        except ValueError as exc:
            dur_ms = round((time.time() - started) * 1000.0, 2)
            self.journal.record({"ts": time.time(), "tool": name, "ok": False, "duration_ms": dur_ms, "error": str(exc)})
            return self._text_result(f"ERR: invalid argument: {exc}", is_error=True)
        except Exception as exc:
            dur_ms = round((time.time() - started) * 1000.0, 2)
            self.journal.record({"ts": time.time(), "tool": name, "ok": False, "duration_ms": dur_ms, "error": str(exc)})
            return self._text_result(f"ERR: {exc}", is_error=True)

    def _check_read_only_violation(self, name: str, arguments: Dict[str, Any]) -> Optional[str]:
        if name == "ue_status" and arguments.get("engine_id"):
            return "ERR: server is running in --read-only mode; switching/saving active engine is disabled."
        if name == "ue_capture":
            if arguments.get("save_path") or arguments.get("frame_target") or arguments.get("art_direct"):
                return "ERR: server is running in --read-only mode; file/editor mutations in 'ue_capture' are disabled."
        if name == "ue_playtest":
            if arguments.get("heatmap_out") or not bool(arguments.get("dry_run", False)):
                return "ERR: server is running in --read-only mode; 'ue_playtest' writes and launches are disabled."
        if name == "ue_build":
            if not bool(arguments.get("dry_run", False)):
                return "ERR: server is running in --read-only mode; live 'ue_build' is disabled."
            mutating_build_keys = (
                "prop_sculta", "prop_recipe", "prop_obj",
                "transpile_from", "swarm_brief", "preset", "preview_path",
            )
            if any(arguments.get(k) for k in mutating_build_keys):
                return "ERR: server is running in --read-only mode; generating/writing artifacts in 'ue_build' is disabled."
        if name in {"ue_exec", "ue_tx"}:
            if name == "ue_tx" and arguments.get("action") == "list":
                return None
            return f"ERR: server is running in --read-only mode; '{name}' is disabled."
        return None

    def _tool_ue_status(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from core.drivers.ue1_native_bridge import UCCCommandletRunner
        from core.sculta_sidecar import ScultaSidecar

        if args.get("engine_id"):
            if not self.config_mgr.set_active_engine_id(args["engine_id"]):
                return self._text_result(f"ERR: unknown engine_id '{args['engine_id']}'", is_error=True)
            self.controller._refresh_paths()

        profile = self.config_mgr.get_active_engine_profile()
        hwnd, edit_hwnd, pid = self.controller.find_unrealed_window()
        ucc = UCCCommandletRunner(self.controller.system_dir)

        payload: Dict[str, Any] = {
            "active_engine": profile.get("id"),
            "engine_name": profile.get("name"),
            "generation": profile.get("generation"),
            "system_dir": str(self.controller.system_dir),
            "unrealed_connected": hwnd is not None,
            "unrealed_hwnd": hwnd,
            "edit_hwnd": edit_hwnd,
            "pid": pid,
            "read_only": self.read_only,
            "sandbox_roots": [str(r) for r in self.sandbox.roots],
            "ucc_available": ucc.is_available(),
            "sculta_sidecar": ScultaSidecar.detect(),
        }
        if args.get("check_drivers"):
            drv = self.controller.get_driver(force_refresh=True)
            payload["driver_status"] = drv.status()
        return self._text_result(payload)

    def _tool_ue_inspect(self, args: Dict[str, Any]) -> Dict[str, Any]:
        if args.get("topic"):
            topic = args["topic"]
            return self._text_result({"topic": topic, "spec": TOPICS[topic]})

        t3d_path: Optional[Path] = None
        if args.get("path"):
            t3d_path = self.sandbox.check_path(args["path"])
            if not t3d_path.exists():
                return self._text_result(f"ERR: T3D file not found: {t3d_path}", is_error=True)

        report = self.controller.inspect_live_scene(
            t3d_path=t3d_path,
            lint=bool(args.get("lint", True)),
            include_contacts=bool(args.get("include_contacts", False)),
            assertions=args.get("assertions"),
        )
        if not report.get("ok"):
            return self._text_result(report, is_error=True)

        img_b64: Optional[str] = None
        if args.get("render_preview") and report.get("file"):
            from core.t3d_inspector import T3DSceneGraph
            from core.t3d_renderer import image_to_base64_png, render_t3d_preview
            graph = T3DSceneGraph.from_file(Path(report["file"]))
            img = render_t3d_preview(graph, view="quad", size=768)
            img_b64 = image_to_base64_png(img)
        return self._text_result(report, is_error=False, image_b64=img_b64)

    def _preset_commands(self, preset: str, detail_level: str, system_dir: Path) -> Tuple[List[str], Optional[Path]]:
        from core.formula_engine import FormulaEngine

        key = preset.strip().lower()
        if key == "tournament_arena":
            cmds = FormulaEngine.generate_ut99_tournament_arena(system_dir=system_dir, detail_level=detail_level)
        elif key == "valley_fortress":
            cmds = FormulaEngine.generate_ut99_valley_fortress(system_dir=system_dir, detail_level=detail_level)
        elif key == "desert_ruins":
            cmds = FormulaEngine.generate_ut99_desert_ruins(system_dir=system_dir)
        elif key == "moonbase_crater":
            cmds = FormulaEngine.generate_ut99_moonbase_crater(system_dir=system_dir)
        elif key == "unreal1_sanctuary":
            cmds = FormulaEngine.generate_unreal1_sp_sanctuary(system_dir=system_dir, detail_level=detail_level)
        elif key.startswith("skybox_"):
            sky_preset = key.split("skybox_", 1)[1]
            cmds = FormulaEngine.generate_ut99_skybox_showcase(preset=sky_preset, system_dir=system_dir)
        elif key == "utron_disc_arena":
            cmds = FormulaEngine.generate_utron_disc_arena(system_dir=system_dir)
        elif key == "utron_hub_city":
            cmds = FormulaEngine.generate_utron_hub_city(system_dir=system_dir)
        elif key == "utron_mcp_core":
            cmds = FormulaEngine.generate_utron_mcp_core(system_dir=system_dir)
        elif key == "ut2004_arena":
            cmds = FormulaEngine.generate_ut2004_arena(system_dir=system_dir)
        elif key == "ue5_modular_arena":
            items = FormulaEngine.generate_ue5_modular_arena()
            return [json.dumps(items)], None
        else:
            raise ValueError(f"Unknown preset '{preset}'. Inspect topic='presets' for valid names.")

        # Locate primary *_Complete.t3d or first referenced .t3d
        primary_t3d = self.controller._resolve_monolithic_complete_t3d(cmds)
        if primary_t3d is None:
            for c in cmds:
                m = re.search(r'FILE="([^"]+\.t3d)"', c, flags=re.IGNORECASE)
                if m:
                    cand = system_dir / Path(m.group(1)).name
                    if cand.exists():
                        primary_t3d = cand
                        break
        return cmds, primary_t3d

    def _tool_ue_build(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from core.sculta_sidecar import ScultaSidecar, obj_to_ut99_semisolid_t3d
        from core.t3d_inspector import LayerALevelCritic, T3DSceneGraph
        from core.t3d_renderer import image_to_base64_png, render_t3d_preview

        dry_run = bool(args.get("dry_run", False))
        detail_level = args.get("detail_level", "ultra")
        out_dir = self.sandbox.roots[0] if self.sandbox.enabled else self.controller.system_dir
        if not out_dir.exists():
            out_dir = _REPO_ROOT / "logs" / "mcp_builds"
            out_dir.mkdir(parents=True, exist_ok=True)

        commands: List[str] = list(args.get("commands") or [])
        if commands:
            bad_cmd = find_destructive_command(commands)
            if bad_cmd:
                return self._text_result(
                    f"ERR: destructive command '{bad_cmd}' blocked inside 'ue_build(commands=...)'.",
                    is_error=True,
                )
        target_t3d: Optional[Path] = None
        extra: Dict[str, Any] = {}

        if args.get("prop_sculta") or args.get("prop_recipe"):
            recipe_name = args.get("prop_recipe")
            prop_name = sanitize_filename_stem(args.get("prop_name") or (recipe_name or "ScultaProp"), default="ScultaProp")
            prop_res = ScultaSidecar.synthesize_prop(
                sculta_code=args.get("prop_sculta", ""),
                output_dir=out_dir,
                name=prop_name,
                target_engine=self.config_mgr.get_active_engine_id(),
                allow_npx_fallback=bool(args.get("allow_npx_fallback", False)),
                compile_vertex_mesh=bool(args.get("compile_vertex_mesh", True)),
                fallback_to_procedural=bool(recipe_name),
                recipe=recipe_name,
            )
            extra["prop_sculta"] = prop_res
            if not prop_res.get("ok"):
                return self._text_result(prop_res, is_error=True)
            t3d_conv = prop_res.get("t3d_conversion") or {}
            if t3d_conv.get("t3d_path"):
                target_t3d = self.sandbox.check_path(str(t3d_conv["t3d_path"]))
                commands.extend(prop_res.get("unrealed_commands", []))

        elif args.get("prop_obj"):
            obj_p = self.sandbox.check_path(args["prop_obj"])
            prop_name = sanitize_filename_stem(args.get("prop_name") or obj_p.stem, default="ScultaProp")
            t3d_out = self.sandbox.check_path(str(out_dir / f"{prop_name}.t3d"))
            conv = obj_to_ut99_semisolid_t3d(obj_p, t3d_out, brush_name=prop_name)
            extra["prop_obj"] = conv
            if not conv.get("ok"):
                return self._text_result(conv, is_error=True)
            target_t3d = t3d_out
            commands.extend([f'MAP IMPORT FILE="{t3d_out}"', "FLUSH"])

        elif args.get("transpile_from"):
            from core.level_transpiler import UniversalLevelTranspiler
            src_p = self.sandbox.check_path(args["transpile_from"])
            if not src_p.exists():
                return self._text_result(f"ERR: transpile_from path not found: {src_p}", is_error=True)
            tgt_gen = str(args.get("target_generation") or "UE5").upper()
            safe_stem = sanitize_filename_stem(src_p.stem, default="transpiled")
            if tgt_gen == "UE5":
                ue5_out = self.sandbox.check_path(str(out_dir / f"{safe_stem}_ue5"))
                tr_res = UniversalLevelTranspiler.transpile_legacy_to_ue5(src_p, ue5_out)
            elif tgt_gen == "UE2.5":
                dst_t3d = self.sandbox.check_path(str(out_dir / f"{safe_stem}_ue25.t3d"))
                tr_res = UniversalLevelTranspiler.transpile_ue1_to_ue25(src_p, dst_t3d)
                target_t3d = dst_t3d
            else:
                dst_t3d = self.sandbox.check_path(str(out_dir / f"{safe_stem}_ue1.t3d"))
                if src_p.suffix.lower() == ".json":
                    tr_res = UniversalLevelTranspiler.transpile_ue5_to_ue1(src_p, dst_t3d)
                else:
                    tr_res = UniversalLevelTranspiler.transpile_ue25_to_ue1(src_p, dst_t3d)
                target_t3d = dst_t3d
            extra["transpiled"] = tr_res
            if not tr_res.get("ok"):
                return self._text_result(tr_res, is_error=True)
            if target_t3d and not commands:
                commands = ["MAP NEW", f'MAP IMPORT FILE="{target_t3d}"', "MAP REBUILD", "LIGHT APPLY", "PATHS BUILD", "FLUSH"]

        elif args.get("swarm_brief"):
            from core.swarm_orchestrator import LevelDesignSwarm
            sw_res = LevelDesignSwarm(controller=self.controller).synthesize_level(
                brief=args["swarm_brief"],
                gametype=args.get("gametype", "DM"),
                theme=args.get("theme", "industrial"),
                engine_id=self.config_mgr.get_active_engine_id(),
                output_dir=out_dir,
                render_preview=bool(args.get("capture", False)),
                emit_chirps=False,
            )
            extra["swarm"] = sw_res
            if not sw_res.get("ok"):
                return self._text_result(sw_res, is_error=True)
            target_t3d = Path(sw_res["t3d_path"])
            commands = ["MAP NEW", f'MAP IMPORT FILE="{target_t3d}"', "MAP REBUILD", "LIGHT APPLY", "PATHS BUILD", "FLUSH"]

        elif args.get("t3d_path"):
            target_t3d = self.sandbox.check_path(args["t3d_path"])
            if not target_t3d.exists():
                return self._text_result(f"ERR: T3D file not found: {target_t3d}", is_error=True)
            if not commands:
                commands = ["MAP NEW", f'MAP IMPORT FILE="{target_t3d}"', "MAP REBUILD", "LIGHT APPLY", "PATHS BUILD", "FLUSH"]

        elif args.get("preset"):
            preset_cmds, preset_t3d = self._preset_commands(args["preset"], detail_level, out_dir)
            commands.extend(preset_cmds)
            target_t3d = preset_t3d
            extra["preset"] = args["preset"]

        if not commands and target_t3d is None and "transpiled" not in extra:
            return self._text_result("ERR: provide preset, swarm_brief, transpile_from, t3d_path, commands, prop_obj, prop_recipe, or prop_sculta.", is_error=True)

        if target_t3d is not None and target_t3d.exists():
            wt = self.controller.validate_t3d_geometry_watertight(target_t3d)
            if not wt.get("ok") and not self.read_only:
                self.controller.repair_t3d_file(target_t3d)
                wt = self.controller.validate_t3d_geometry_watertight(target_t3d)
            extra["watertight"] = wt
            graph = T3DSceneGraph.from_file(target_t3d)
            extra["scene"] = graph.to_compact_summary()
            extra["lint"] = LayerALevelCritic.lint(graph)

        if args.get("rebuild") and not any("MAP REBUILD" in c.upper() for c in commands):
            commands.extend(["MAP REBUILD", "LIGHT APPLY", "PATHS BUILD", "FLUSH"])

        exec_report: Any = None
        if not dry_run:
            if args.get("auto_checkpoint", True) and self.controller.is_connected():
                extra["checkpoint"] = self.controller.tx_checkpoint(tag="pre_build", source_t3d=target_t3d)
            if self.controller.is_connected():
                exec_report = self.controller.execute_batch_staged(commands)
            else:
                exec_report = {"ok": True, "offline": True, "command_count": len(commands)}

        img_b64: Optional[str] = None
        if args.get("capture") or args.get("preview_path"):
            preview_target: Optional[Path] = None
            if args.get("preview_path"):
                preview_target = self.sandbox.check_path(args["preview_path"])
            if self.controller.is_connected() and not dry_run:
                png_bytes = self.controller.capture_viewport_image()
                if png_bytes:
                    img_b64 = base64.b64encode(png_bytes).decode("utf-8")
                    if preview_target:
                        preview_target.parent.mkdir(parents=True, exist_ok=True)
                        preview_target.write_bytes(png_bytes)
            if img_b64 is None and target_t3d is not None and target_t3d.exists():
                graph = T3DSceneGraph.from_file(target_t3d)
                img = render_t3d_preview(graph, view="quad", size=768)
                img_b64 = image_to_base64_png(img)
                if preview_target:
                    preview_target.parent.mkdir(parents=True, exist_ok=True)
                    img.save(str(preview_target), format="PNG")

        return self._text_result({
            "ok": True,
            "dry_run": dry_run,
            "command_count": len(commands),
            "target_t3d": str(target_t3d) if target_t3d else None,
            "execution": exec_report,
            **extra,
        }, image_b64=img_b64)

    def _tool_ue_exec(self, args: Dict[str, Any]) -> Dict[str, Any]:
        commands: List[str] = args["commands"]
        allow_destructive = bool(args.get("allow_destructive", False))
        if not allow_destructive:
            bad_cmd = find_destructive_command(commands)
            if bad_cmd:
                return self._text_result(
                    f"ERR: destructive command '{bad_cmd}' blocked (Sacred Covenant Laws 2 & 10). Pass allow_destructive=true to confirm.",
                    is_error=True,
                )

        use_tx = bool(args.get("transaction", False))
        use_sync = bool(args.get("sync", True))
        if use_tx:
            self.controller.tx_begin("ue_exec")
        results = []
        try:
            for cmd in commands:
                if use_sync:
                    results.append(self.controller.execute_command_synced(cmd))
                else:
                    results.append(self.controller.execute_command(cmd))
        finally:
            if use_tx:
                self.controller.tx_end()

        ok = all(r.get("success", False) for r in results) if results else True
        return self._text_result({"ok": ok, "results": results}, is_error=not ok)

    def _tool_ue_tx(self, args: Dict[str, Any]) -> Dict[str, Any]:
        action = args["action"]
        tag = args.get("tag", "default")
        if action == "checkpoint":
            src = self.sandbox.check_path(args["source_t3d"]) if args.get("source_t3d") else None
            res = self.controller.tx_checkpoint(tag=tag, source_t3d=src)
            return self._text_result(res, is_error=not res.get("success", False))
        if action == "rollback":
            res = self.controller.tx_rollback(tag=tag)
            return self._text_result(res, is_error=not res.get("success", False))
        if action == "undo":
            res = self.controller.tx_undo()
            return self._text_result(res, is_error=not res.get("success", False))
        if action == "redo":
            res = self.controller.tx_redo()
            return self._text_result(res, is_error=not res.get("success", False))
        return self._text_result({"ok": True, "checkpoints": self.controller.list_checkpoints()})

    def _tool_ue_capture(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from PIL import Image
        from core.t3d_inspector import T3DSceneGraph
        from core.t3d_renderer import image_to_base64_png, image_to_png_bytes, render_t3d_preview

        viewport = args.get("viewport", "perspective")
        save_path = self.sandbox.check_path(args["save_path"]) if args.get("save_path") else None

        if args.get("art_direct"):
            from core.art_director import VisualArtDirector
            t3d_p = self.sandbox.check_path(args["t3d_path"]) if args.get("t3d_path") else None
            ad_dir = (save_path.parent if save_path else (self.sandbox.roots[0] / "art_direction" if self.sandbox.enabled else (_REPO_ROOT / "logs" / "screenshots" / "art_direction")))
            report = VisualArtDirector.run_art_direction_loop(
                t3d_path=t3d_p,
                controller=self.controller,
                max_passes=int(args.get("max_passes", 2)),
                auto_apply=bool(args.get("auto_apply", False)),
                output_dir=ad_dir,
            )
            img_b64: Optional[str] = None
            shots = report.get("saved_screenshots") or []
            if shots and Path(shots[-1]).exists():
                with Image.open(shots[-1]) as im:
                    img_b64 = image_to_base64_png(im)
            return self._text_result(report, image_b64=img_b64)

        if viewport.startswith("offline_") or args.get("t3d_path"):
            if not args.get("t3d_path"):
                return self._text_result("ERR: offline capture requires 't3d_path'.", is_error=True)
            t3d_p = self.sandbox.check_path(args["t3d_path"])
            if not t3d_p.exists():
                return self._text_result(f"ERR: T3D file not found: {t3d_p}", is_error=True)
            mode = viewport.replace("offline_", "") if viewport.startswith("offline_") else "quad"
            graph = T3DSceneGraph.from_file(t3d_p)
            img = render_t3d_preview(graph, view=mode, size=768)
            if save_path:
                save_path.parent.mkdir(parents=True, exist_ok=True)
                img.save(str(save_path), format="PNG")
            return self._text_result(
                {"ok": True, "mode": f"offline_{mode}", "width": img.size[0], "height": img.size[1], "summary": graph.to_compact_summary()},
                image_b64=image_to_base64_png(img),
            )

        hwnd, _, _ = self.controller.find_unrealed_window()
        if not hwnd:
            return self._text_result("ERR: UnrealEd window is not connected for live capture. Use offline_quad + t3d_path.", is_error=True)

        if args.get("frame_target"):
            ft = args["frame_target"]
            if len(ft) != 6:
                return self._text_result("ERR: frame_target must have 6 floats [min_x,min_y,min_z,max_x,max_y,max_z].", is_error=True)
            cam_cmds = self.vision.frame_target_commands(tuple(float(v) for v in ft))
            self.controller.execute_batch(cam_cmds)

        if viewport == "quad":
            ctx = self.vision.capture_standard_quad_view(hwnd)
            return self._text_result({"ok": True, "mode": "live_quad", "viewports": list(ctx.get("viewports", {}).keys())})

        img = self.vision.capture_viewport(hwnd, viewport)
        if img is None:
            return self._text_result("ERR: live viewport capture returned empty image.", is_error=True)
        if args.get("add_grid"):
            img = self.vision.annotate_with_grid(img)
        quality = self.vision.analyze_viewport_quality(img)
        lighting_hom = self.vision.analyze_lighting_and_hom(img)
        if save_path:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(str(save_path), format="PNG")
        return self._text_result(
            {
                "ok": bool(quality.get("ok", True) and lighting_hom.get("ok", True)),
                "mode": f"live_{viewport}",
                "quality": quality,
                "lighting_hom": lighting_hom,
            },
            image_b64=image_to_base64_png(img),
        )

    def _tool_ue_playtest(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from core.bot_qa_simulator import BotSimulationQA
        from core.runtime_qa import RuntimeQACertifier

        map_name = args.get("map_name", "Current")
        game_type = args.get("game_type")
        num_bots = int(args.get("num_bots", 0))
        if args.get("bot_log_path"):
            bot_log = self.sandbox.check_path(args["bot_log_path"])
            if not bot_log.exists():
                return self._text_result(f"ERR: bot_log_path not found: {bot_log}", is_error=True)
            qa_rep = BotSimulationQA.analyze_bot_log(bot_log)
            if args.get("heatmap_out"):
                hm_path = self.sandbox.check_path(args["heatmap_out"])
                qa_rep["heatmap"] = BotSimulationQA.render_heatmap_png(qa_rep, hm_path)
            return self._text_result({"ok": qa_rep.get("ok", False), "bot_qa": qa_rep})
        if args.get("dry_run"):
            preflight = self.controller.run_map_preflight()
            payload: Dict[str, Any] = {"ok": preflight["ok"], "dry_run": True, "preflight": preflight}
            for log_name in self.controller.log_filenames:
                lp = self.controller.system_dir / log_name
                if lp.exists() and "tournament" in log_name.lower():
                    payload["game_log_check"] = RuntimeQACertifier.certify_game_log(
                        lp, expected_map=None if str(map_name).lower() == "current" else str(map_name)
                    )
                    break
            return self._text_result(payload)
        res = self.controller.launch_playtest(map_name=map_name, game_type=game_type, num_bots=num_bots)
        return self._text_result(res, is_error=not res.get("success", False))

    @staticmethod
    def _list_resources() -> List[Dict[str, Any]]:
        return [
            {"uri": "uah://presets/catalog", "name": "UAH Procedural Presets", "mimeType": "text/plain"},
            {"uri": "uah://textures/ut99", "name": "UT99 Verified Texture Packages", "mimeType": "text/plain"},
            {"uri": "uah://covenant/laws", "name": "Agentic Sacred Covenant Summary", "mimeType": "text/plain"},
            {"uri": "uah://academy/lessons", "name": "Unreal Academy Lessons Index", "mimeType": "application/json"},
        ]

    def _read_resource(self, uri: str) -> Dict[str, Any]:
        if uri == "uah://presets/catalog":
            text = TOPICS["presets"]
            mime = "text/plain"
        elif uri == "uah://textures/ut99":
            text = TOPICS["ut99_textures"]
            mime = "text/plain"
        elif uri == "uah://covenant/laws":
            cov = _REPO_ROOT / "AGENTIC_SACRED_COVENANT.md"
            text = cov.read_text(encoding="utf-8", errors="replace")[:8000] if cov.exists() else "Sacred Covenant Laws 1-10."
            mime = "text/markdown"
        elif uri == "uah://academy/lessons":
            if self._learning_engine is None:
                from core.learning_engine import LearningEngine
                self._learning_engine = LearningEngine()
            lessons = self._learning_engine.get_all_lessons()
            text = json.dumps({"count": len(lessons), "lessons": lessons[:25]}, indent=2)
            mime = "application/json"
        else:
            raise ValueError(f"Resource not found: {uri}")
        return {"contents": [{"uri": uri, "mimeType": mime, "text": text}]}

    @staticmethod
    def _list_prompts() -> List[Dict[str, Any]]:
        return [
            {
                "name": "build_verified_arena",
                "description": "Build a UT99 arena, inspect Layer A lint + assertions, and return a 4-view PNG preview.",
                "arguments": [{"name": "preset", "required": True}],
            },
            {
                "name": "audit_t3d_map",
                "description": "Run Layer A craftsmanship checks and 4-view preview on a T3D map file.",
                "arguments": [{"name": "path", "required": True}],
            },
            {
                "name": "synthesize_semisolid_prop",
                "description": "Convert a Sculta-Pipe script or OBJ mesh into a UT99 PolyFlags=32 Semi-Solid brush.",
                "arguments": [{"name": "name", "required": True}],
            },
        ]

    @staticmethod
    def _get_prompt(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        if name == "build_verified_arena":
            preset = arguments.get("preset", "tournament_arena")
            msg = f"Call ue_build(preset='{preset}', detail_level='ultra', capture=true), then ue_inspect(lint=true, assertions=['has_playerstart','capsule_fit(PlayerStart)','grounded(PlayerStart)','within_budget'])."
        elif name == "audit_t3d_map":
            path = arguments.get("path", "")
            msg = f"Call ue_inspect(path='{path}', lint=true, include_contacts=true, render_preview=true) and fix any ERROR findings."
        elif name == "synthesize_semisolid_prop":
            prop_name = arguments.get("name", "ScultaProp")
            msg = f"Call ue_build(prop_name='{prop_name}', prop_sculta='...', capture=true) to produce a PolyFlags=32 Semi-Solid UT99 brush."
        else:
            raise ValueError(f"Unknown prompt: {name}")
        return {"description": name, "messages": [{"role": "user", "content": {"type": "text", "text": msg}}]}


def serve_stdio(server: UnrealEdMCPServer, stdin_buf: Any, stdout_buf: Any) -> None:
    """Reads newline-delimited JSON-RPC 2.0 requests from stdin_buf and writes responses to stdout_buf."""
    while True:
        raw_line = stdin_buf.readline(MAX_FRAME_BYTES + 1)
        if not raw_line:
            break
        if len(raw_line) > MAX_FRAME_BYTES:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Request line exceeds 16 MiB frame limit."},
            }
            stdout_buf.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            stdout_buf.flush()
            # Drain remainder of oversized line safely
            while not raw_line.endswith(b"\n"):
                chunk = stdin_buf.readline(65536)
                if not chunk:
                    break
                raw_line = chunk
            continue

        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            stdout_buf.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            stdout_buf.flush()
            continue

        resp = server.handle_jsonrpc(req)
        if resp is not None:
            stdout_buf.write((json.dumps(resp) + "\n").encode("utf-8"))
            stdout_buf.flush()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="unrealed99-mcp", description="MCP server for UnrealEd 99/GOTY & UAH")
    parser.add_argument("--root", action="append", default=[], help="Allowed filesystem root (repeatable).")
    parser.add_argument("--log", default=os.getenv("UAH_MCP_LOG", ""), help="Append-only JSONL audit log path.")
    parser.add_argument("--read-only", action="store_true", help="Disable mutating tool calls.")
    args = parser.parse_args(argv)

    env_roots = [r for r in os.getenv("UAH_MCP_ROOT", "").split(os.pathsep) if r.strip()]
    roots = [Path(r) for r in (args.root or env_roots)]
    log_path = Path(args.log) if args.log.strip() else None

    # Isolate stdio strictly before importing/initializing core.* modules
    os.environ["UAH_MCP_STDIO"] = "1"
    raw_stdin = sys.stdin.buffer
    raw_stdout = sys.stdout.buffer
    orig_stdout = sys.stdout
    sys.stdout = sys.stderr

    import logging
    for lgr in list(logging.Logger.manager.loggerDict.values()):
        if isinstance(lgr, logging.Logger):
            for h in getattr(lgr, "handlers", []):
                if isinstance(h, logging.StreamHandler) and getattr(h, "stream", None) in (orig_stdout, sys.__stdout__):
                    h.setStream(sys.stderr)

    server = UnrealEdMCPServer(roots=roots, log_path=log_path, read_only=args.read_only)
    serve_stdio(server, raw_stdin, raw_stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
