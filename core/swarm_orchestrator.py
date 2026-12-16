"""
Phase 3: Multi-Agent Collaborative Level Design Swarm over `.nexus` AMTP v3.0 & Chirpy.

Coordinates four specialized autonomous architect agents via a shared `SwarmBlackboard`:
  1. MasterArchitectAgent    — Macro room topology, portals, pillars, and skybox chamber
  2. AestheticLightingAgent  — HSV color harmony, key/fill/accent light rigs, theme materials
  3. NavigationBalanceAgent  — Floor-cleared PlayerStarts, <=512 UU PathNode lattice, pickups
  4. EncounterObjectiveAgent — Gametype objectives (DM, CTF, RPG, ONS)

Synthesizes watertight, Layer-A-verified monolithic T3D worlds + 4-view quad previews.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .engine_controller import EngineController
from .formula_engine import (
    UT99_TEXTURE_THEMES,
    _generate_actor_t3d,
    _generate_brush_actor_t3d,
    _generate_monolithic_t3d_map,
    _sanitize_ut99_texture_ref,
)
from .logger import get_logger
from .nexus_bridge import NexusBridge
from .ue1_constants import SKY_BACKDROP_FLAGS

logger = get_logger("SwarmOrchestrator", "swarm_orchestrator.log")


def _sanitize_t3d_str(val: str, max_len: int = 120) -> str:
    """Strips quotes, newlines, and control characters from strings interpolated into T3D properties."""
    cleaned = "".join(ch for ch in str(val or "") if ch >= " " and ch != '"')
    return cleaned[:max_len].strip()


def _qualify_swarm_tex(th: Dict[str, Any], key: str) -> str:
    raw = str(th.get(key, "UTtech1.Wall.bmwall3"))
    pkg = str((th.get("packages") or ["UTtech1"])[0]).replace(".utx", "")
    return _sanitize_ut99_texture_ref(raw if "." in raw else f"{pkg}.{raw}")
from .t3d_inspector import BBox, LayerALevelCritic, T3DSceneGraph, connect_portal, place_on_floor
from .t3d_renderer import render_t3d_to_file

logger = get_logger("SwarmOrchestrator", "swarm_orchestrator.log")


@dataclass
class SwarmBlackboard:
    """Shared episodic state for the 4 collaborative level design agents."""

    swarm_id: str
    brief: str
    gametype: str
    theme: str
    engine_id: str
    rooms: List[Dict[str, Any]] = field(default_factory=list)
    brush_blocks: List[str] = field(default_factory=list)
    actor_blocks: List[str] = field(default_factory=list)
    palette: Dict[str, Any] = field(default_factory=dict)
    handoffs: List[Dict[str, Any]] = field(default_factory=list)
    chirps: List[Dict[str, Any]] = field(default_factory=list)
    lint_report: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, str] = field(default_factory=dict)


class MasterArchitectAgent:
    """Designs room topology, portals, semi-solid columns, and optional skybox shell."""

    role = "master_architect"

    @staticmethod
    def _room_bbox(cx: float, cy: float, cz: float, dx: float, dy: float, dz: float) -> BBox:
        return (cx - dx * 0.5, cy - dy * 0.5, cz - dz * 0.5, cx + dx * 0.5, cy + dy * 0.5, cz + dz * 0.5)

    def run(self, board: SwarmBlackboard, nexus: NexusBridge, emit_chirps: bool = False) -> None:
        th = UT99_TEXTURE_THEMES.get(board.theme, UT99_TEXTURE_THEMES["industrial"])
        floor_tex = _qualify_swarm_tex(th, "floor")
        wall_tex = _qualify_swarm_tex(th, "wall")
        ceil_tex = _qualify_swarm_tex(th, "ceiling")
        dais_tex = _qualify_swarm_tex(th, "dais")

        gt = board.gametype.upper()
        # Central Hub Chamber
        hub_dims = (1536.0, 1536.0, 512.0)
        hub_center = (0.0, 0.0, 0.0)
        hub_box = self._room_bbox(*hub_center, *hub_dims)
        board.rooms.append({"name": "HubArena", "center": hub_center, "dims": hub_dims, "bbox": hub_box})
        board.brush_blocks.append(
            _generate_brush_actor_t3d(
                "HubArena", hub_center, hub_dims, csg_oper="CSG_Subtract",
                floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex,
            )
        )

        # Central elevated dais + 4 semi-solid columns (0 BSP cuts)
        board.brush_blocks.append(
            _generate_brush_actor_t3d(
                "CentralDais", (0.0, 0.0, -224.0), (384.0, 384.0, 64.0),
                csg_oper="CSG_Add", shape="BeveledBox", floor_tex=dais_tex, wall_tex=dais_tex, ceil_tex=dais_tex,
            )
        )
        for idx, (px, py) in enumerate(((-448.0, -448.0), (448.0, -448.0), (-448.0, 448.0), (448.0, 448.0))):
            board.brush_blocks.append(
                _generate_brush_actor_t3d(
                    f"HubColumn_{idx}", (px, py, 0.0), (96.0, 96.0, 512.0),
                    csg_oper="CSG_Add", shape="Cylinder", sides=12,
                    floor_tex=dais_tex, wall_tex=dais_tex, ceil_tex=dais_tex, is_semisolid=True,
                )
            )

        # Symmetrical East & West wings connected via relational portals
        wing_dims = (1024.0, 1024.0, 512.0)
        east_center = (1536.0, 0.0, 0.0)
        west_center = (-1536.0, 0.0, 0.0)
        east_box = self._room_bbox(*east_center, *wing_dims)
        west_box = self._room_bbox(*west_center, *wing_dims)

        for name, c, b in (("EastWing", east_center, east_box), ("WestWing", west_center, west_box)):
            board.rooms.append({"name": name, "center": c, "dims": wing_dims, "bbox": b})
            board.brush_blocks.append(
                _generate_brush_actor_t3d(
                    name, c, wing_dims, csg_oper="CSG_Subtract",
                    floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex,
                )
            )

        for cname, pair_side, target_box in (
            ("EastPortal", "east", east_box),
            ("WestPortal", "west", west_box),
        ):
            portal = connect_portal(hub_box, pair_side, target_box, width=320.0, height=320.0, overlap=24.0)
            board.brush_blocks.append(
                _generate_brush_actor_t3d(
                    cname, portal["location"], portal["dimensions"],
                    csg_oper="CSG_Subtract", floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex,
                )
            )

        # Isolated skybox chamber + SkyZoneInfo if outdoor/sky requested in brief or DM/CTF
        if any(kw in board.brief.lower() for kw in ("sky", "outdoor", "orbital", "courtyard", "roof")) or gt == "CTF":
            sky_tex = _sanitize_ut99_texture_ref("ShaneDay.Daysky")
            board.brush_blocks.append(
                _generate_brush_actor_t3d(
                    "SkyChamber", (-8192.0, -8192.0, 4096.0), (1024.0, 1024.0, 1024.0),
                    csg_oper="CSG_Subtract", floor_tex=sky_tex, wall_tex=sky_tex, ceil_tex=sky_tex,
                )
            )
            board.brush_blocks.append(
                _generate_brush_actor_t3d(
                    "HubSkyAperture", (0.0, 0.0, 272.0), (768.0, 768.0, 64.0),
                    csg_oper="CSG_Subtract", ceil_flags=SKY_BACKDROP_FLAGS, floor_flags=SKY_BACKDROP_FLAGS, wall_flags=SKY_BACKDROP_FLAGS,
                    floor_tex=sky_tex, wall_tex=sky_tex, ceil_tex=sky_tex,
                )
            )
            board.actor_blocks.append(_generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (-8192.0, -8192.0, 4096.0)))

        board.chirps.append(
            nexus.broadcast_swarm_milestone(
                board.swarm_id, self.role, "topology_ready",
                f"3 rooms + portals ({len(board.brush_blocks)} brushes)", emit_live=emit_chirps,
            )
        )
        board.handoffs.append(
            nexus.send_swarm_handoff(
                self.role, "aesthetic_lighting", "Topology Ready for HSV Lighting",
                {"room_count": len(board.rooms), "brush_count": len(board.brush_blocks)}, emit_live=emit_chirps,
            )
        )


class AestheticLightingAgent:
    """Places 3-layer HSV key, fill, and accent lighting rigs across every room."""

    role = "aesthetic_lighting"

    def run(self, board: SwarmBlackboard, nexus: NexusBridge, emit_chirps: bool = False) -> None:
        th = UT99_TEXTURE_THEMES.get(board.theme, UT99_TEXTURE_THEMES["industrial"])
        key_hue = int(th.get("key_light_hue", 32))
        key_sat = int(th.get("key_light_sat", 160))
        acc_hue = int(th.get("accent_light_hue", 145))
        acc_sat = int(th.get("accent_light_sat", 200))
        board.palette = {"theme": board.theme, "key_hue": key_hue, "accent_hue": acc_hue}

        light_idx = 0
        for room in board.rooms:
            cx, cy, cz = room["center"]
            dx, dy, dz = room["dims"]
            # Key light centered high
            board.actor_blocks.append(
                _generate_actor_t3d(
                    "Engine.Light", f"KeyLight_{light_idx}", (cx, cy, cz + dz * 0.35),
                    {"LightBrightness": 210, "LightHue": key_hue, "LightSaturation": key_sat, "LightRadius": 48},
                )
            )
            light_idx += 1
            # Two accent rim lights
            for off_x in (-dx * 0.3, dx * 0.3):
                board.actor_blocks.append(
                    _generate_actor_t3d(
                        "Engine.Light", f"AccentLight_{light_idx}", (cx + off_x, cy, cz + 64.0),
                        {"LightBrightness": 135, "LightHue": acc_hue, "LightSaturation": acc_sat, "LightRadius": 32},
                    )
                )
                light_idx += 1

        board.chirps.append(
            nexus.broadcast_swarm_milestone(
                board.swarm_id, self.role, "lighting_solved",
                f"Placed {light_idx} HSV lights ({board.theme})", emit_live=emit_chirps,
            )
        )
        board.handoffs.append(
            nexus.send_swarm_handoff(
                self.role, "navigation_balance", "Lighting Complete; Ready for Pathing",
                {"lights_placed": light_idx, "palette": board.palette}, emit_live=emit_chirps,
            )
        )


class NavigationBalanceAgent:
    """Places floor-cleared PlayerStarts, <=512 UU PathNodes, and tactical pickups."""

    role = "navigation_balance"

    def run(self, board: SwarmBlackboard, nexus: NexusBridge, emit_chirps: bool = False) -> None:
        ps_idx = 0
        pn_idx = 0
        # Place PlayerStarts inside East & West wings and safe Hub corners (+50 UU floor clearance)
        for room in board.rooms:
            bbox = room["bbox"]
            if room["name"] == "HubArena":
                for sx, sy in ((-540.0, 0.0), (540.0, 0.0), (0.0, -540.0), (0.0, 540.0)):
                    loc = place_on_floor(bbox, x=sx, y=sy, clearance=50.0)
                    board.actor_blocks.append(_generate_actor_t3d("Engine.PlayerStart", f"PlayerStart_{ps_idx}", loc))
                    ps_idx += 1
                # Hub PathNodes along axes and diagonals (<= 512 UU spacing)
                for px in (-512.0, -256.0, 0.0, 256.0, 512.0):
                    for py in (-512.0, 0.0, 512.0):
                        if abs(px) < 220.0 and abs(py) < 220.0:
                            continue  # keep clear of CentralDais
                        loc = place_on_floor(bbox, x=px, y=py, clearance=50.0)
                        board.actor_blocks.append(_generate_actor_t3d("Engine.PathNode", f"PathNode_{pn_idx}", loc))
                        pn_idx += 1
            else:
                cx, cy, _ = room["center"]
                for off_y in (-256.0, 256.0):
                    loc = place_on_floor(bbox, x=cx, y=cy + off_y, clearance=50.0)
                    board.actor_blocks.append(_generate_actor_t3d("Engine.PlayerStart", f"PlayerStart_{ps_idx}", loc))
                    ps_idx += 1
                # Bridge nodes between hub portal and wing center
                step_x = 1024.0 if cx > 0 else -1024.0
                for nx in (step_x, cx - 256.0, cx, cx + 256.0):
                    loc = place_on_floor(bbox, x=nx, y=cy, clearance=50.0)
                    board.actor_blocks.append(_generate_actor_t3d("Engine.PathNode", f"PathNode_{pn_idx}", loc))
                    pn_idx += 1

        # Weapons & pickups placed clear of CentralDais
        hub_box = board.rooms[0]["bbox"]
        east_box = board.rooms[1]["bbox"]
        west_box = board.rooms[2]["bbox"]
        pickups = [
            ("Botpack.ShockRifle", "ShockRifle0", place_on_floor(east_box, x=1536.0, y=0.0, clearance=44.0)),
            ("Botpack.UT_Eightball", "RocketLauncher0", place_on_floor(west_box, x=-1536.0, y=0.0, clearance=44.0)),
            ("Botpack.MedBox", "MedBox0", place_on_floor(hub_box, x=0.0, y=-360.0, clearance=40.0)),
            ("Botpack.Armor2", "Armor0", place_on_floor(hub_box, x=0.0, y=360.0, clearance=40.0)),
        ]
        for cls_name, name, loc in pickups:
            board.actor_blocks.append(_generate_actor_t3d(cls_name, name, loc))

        board.chirps.append(
            nexus.broadcast_swarm_milestone(
                board.swarm_id, self.role, "pathing_complete",
                f"{ps_idx} starts, {pn_idx} pathnodes, {len(pickups)} pickups", emit_live=emit_chirps,
            )
        )
        board.handoffs.append(
            nexus.send_swarm_handoff(
                self.role, "encounter_objective", "Navigation Ready for Objectives",
                {"player_starts": ps_idx, "pathnodes": pn_idx}, emit_live=emit_chirps,
            )
        )


class EncounterObjectiveAgent:
    """Places gametype-specific objectives (CTF flags, RPG lore/NPCs, or DM powerup)."""

    role = "encounter_objective"

    def run(self, board: SwarmBlackboard, nexus: NexusBridge, emit_chirps: bool = False) -> None:
        gt = board.gametype.upper()
        hub_box = board.rooms[0]["bbox"]
        east_box = board.rooms[1]["bbox"]
        west_box = board.rooms[2]["bbox"]

        if gt == "CTF":
            board.actor_blocks.append(
                _generate_actor_t3d("Botpack.FlagBase", "RedFlagBase", place_on_floor(east_box, x=1792.0, y=0.0, clearance=48.0), {"Team": 0})
            )
            board.actor_blocks.append(
                _generate_actor_t3d("Botpack.FlagBase", "BlueFlagBase", place_on_floor(west_box, x=-1792.0, y=0.0, clearance=48.0), {"Team": 1})
            )
            obj_desc = "Red/Blue CTF FlagBases"
        elif gt == "RPG":
            board.actor_blocks.append(
                _generate_actor_t3d(
                    "UnrealShare.TranslatorEvent", "LoreTablet0",
                    place_on_floor(hub_box, x=-300.0, y=0.0, clearance=44.0),
                    {"Message": f'"{_sanitize_t3d_str(board.brief, 120)}"'},
                )
            )
            board.actor_blocks.append(
                _generate_actor_t3d("UnrealShare.Nali", "NaliGuide0", place_on_floor(west_box, x=-1400.0, y=0.0, clearance=50.0))
            )
            board.actor_blocks.append(
                _generate_actor_t3d("UnrealI.SkaarjWarrior", "SkaarjGuard0", place_on_floor(east_box, x=1400.0, y=0.0, clearance=50.0))
            )
            obj_desc = "RPG TranslatorEvent + Nali + Skaarj"
        elif gt == "ONS":
            board.actor_blocks.append(
                _generate_actor_t3d("Onslaught.ONSPowerCore", "RedCore", place_on_floor(east_box, x=1792.0, y=0.0, clearance=64.0))
            )
            board.actor_blocks.append(
                _generate_actor_t3d("Onslaught.ONSPowerCore", "BlueCore", place_on_floor(west_box, x=-1792.0, y=0.0, clearance=64.0))
            )
            obj_desc = "ONS PowerCores"
        else:
            # Place UDamage atop the CentralDais (top Z = -224 + 32 = -192; +48 clearance = -144)
            board.actor_blocks.append(_generate_actor_t3d("Botpack.UDamage", "CenterUDamage", (0.0, 0.0, -144.0)))
            obj_desc = "Center Dais UDamage"

        board.chirps.append(
            nexus.broadcast_swarm_milestone(
                board.swarm_id, self.role, "objectives_placed",
                f"Placed {obj_desc} ({gt})", emit_live=emit_chirps,
            )
        )


class LevelDesignSwarm:
    """Orchestrates the 4-agent collaborative swarm into a verified monolithic T3D world."""

    def __init__(self, nexus_bridge: Optional[NexusBridge] = None, controller: Optional[EngineController] = None) -> None:
        self.nexus = nexus_bridge or NexusBridge()
        self.controller = controller or EngineController()

    def synthesize_level(
        self,
        brief: str,
        gametype: str = "DM",
        theme: str = "industrial",
        engine_id: str = "ut99_goty",
        output_dir: Optional[Path] = None,
        render_preview: bool = True,
        emit_chirps: bool = False,
    ) -> Dict[str, Any]:
        swarm_id = f"swarm-{uuid.uuid4().hex[:8]}"
        out_dir = Path(output_dir) if output_dir else (self.controller.system_dir if self.controller.system_dir.exists() else Path("logs/swarm_builds"))
        out_dir.mkdir(parents=True, exist_ok=True)

        board = SwarmBlackboard(
            swarm_id=swarm_id,
            brief=brief,
            gametype=gametype.upper(),
            theme=theme,
            engine_id=engine_id,
        )

        MasterArchitectAgent().run(board, self.nexus, emit_chirps=emit_chirps)
        AestheticLightingAgent().run(board, self.nexus, emit_chirps=emit_chirps)
        NavigationBalanceAgent().run(board, self.nexus, emit_chirps=emit_chirps)
        EncounterObjectiveAgent().run(board, self.nexus, emit_chirps=emit_chirps)

        default_gt = "Class'Botpack.CTFGame'" if board.gametype == "CTF" else "Class'Botpack.DeathMatchPlus'"
        t3d_text = _generate_monolithic_t3d_map(
            {"DefaultGameType": default_gt, "Title": f'"{_sanitize_t3d_str(board.brief, 64)}"'},
            board.brush_blocks,
            board.actor_blocks,
        )

        t3d_path = out_dir / f"{swarm_id}_Complete.t3d"
        t3d_path.write_text(t3d_text, encoding="utf-8")

        wt = self.controller.validate_t3d_geometry_watertight(t3d_path)
        graph = T3DSceneGraph.from_file(t3d_path)
        board.lint_report = LayerALevelCritic.lint(graph, include_contacts=False)

        board.artifacts["t3d_path"] = str(t3d_path)
        if render_preview:
            png_path = out_dir / f"{swarm_id}_quad.png"
            render_t3d_to_file(t3d_path, png_path, view="quad", size=768)
            board.artifacts["preview_png"] = str(png_path)

        bb_path = out_dir / f"{swarm_id}_blackboard.json"
        bb_dump = {
            "swarm_id": board.swarm_id,
            "brief": board.brief,
            "gametype": board.gametype,
            "theme": board.theme,
            "engine_id": board.engine_id,
            "rooms": [r["name"] for r in board.rooms],
            "palette": board.palette,
            "handoffs": board.handoffs,
            "chirps": board.chirps,
            "lint_report": board.lint_report,
            "artifacts": board.artifacts,
        }
        bb_path.write_text(json.dumps(bb_dump, indent=2), encoding="utf-8")
        board.artifacts["blackboard_json"] = str(bb_path)

        ok = bool(wt.get("ok")) and bool(board.lint_report.get("errors_ok"))
        return {
            "ok": ok,
            "swarm_id": swarm_id,
            "gametype": board.gametype,
            "theme": board.theme,
            "t3d_path": str(t3d_path),
            "preview_png": board.artifacts.get("preview_png"),
            "blackboard_json": str(bb_path),
            "watertight": wt,
            "lint": board.lint_report,
            "handoff_count": len(board.handoffs),
            "chirp_count": len(board.chirps),
        }
