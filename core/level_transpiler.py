"""
Phase 5: Cross-Engine Universal Level Transpiler (UE1 <-> UE2.5 <-> UE5).

Translates levels cleanly across 28 years of Unreal Engine generations via an
engine-neutral metric Intermediate Representation (`uah.level_ir.v1`):
  - UE1  (UT99 / Unreal 1): 64.0 UU/m, CSG BSP T3D, Botpack classes, HSV lights (0..255)
  - UE2.5 (UT2004):         64.0 UU/m, CSG + StaticMesh T3D, XWeapons/XPickups
  - UE5  (UE 5.x):         100.0 cm/m, Nanite Wavefront .obj meshes, Lumen RGB lights,
                           JSON scene manifest + Unreal Editor Python (`import_to_ue5.py`)
"""

from __future__ import annotations

import colorsys
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .formula_engine import (
    _generate_actor_t3d,
    _generate_brush_actor_t3d,
    _generate_monolithic_t3d_map,
    _sanitize_ut99_texture_ref,
)
from .logger import get_logger
from .t3d_inspector import LayerALevelCritic, T3DSceneGraph
from .t3d_validator import validate_t3d_geometry_watertight
from .ue1_constants import sanitize_filename_stem

logger = get_logger("LevelTranspiler", "level_transpiler.log")

SCALE_UU_PER_METER = {
    "UE1": 64.0,
    "UE2": 64.0,
    "UE2.0": 64.0,
    "UE2.5": 64.0,
    "UE5": 100.0,
}

UE1_TO_UE25_CLASSES = {
    "Botpack.ShockRifle": "XWeapons.ShockRiflePickup",
    "Botpack.UT_Eightball": "XWeapons.RocketLauncherPickup",
    "Botpack.UT_FlakCannon": "XWeapons.FlakCannonPickup",
    "Botpack.minigun2": "XWeapons.MinigunPickup",
    "Botpack.SniperRifle": "XWeapons.SniperRiflePickup",
    "Botpack.UT_BioRifle": "XWeapons.BioRiflePickup",
    "Botpack.PulseGun": "XWeapons.LinkGunPickup",
    "Botpack.UT_ShieldBelt": "XPickups.SuperShieldPack",
    "Botpack.Armor2": "XPickups.ShieldPack",
    "Botpack.MedBox": "XPickups.HealthPack",
    "Botpack.UDamage": "XPickups.UDamagePack",
    "Botpack.Kicker": "xPickups.JumpPad",
    "Botpack.DeathMatchPlus": "XGame.xDeathMatch",
    "Botpack.CTFGame": "XGame.xCTFGame",
}
UE25_TO_UE1_CLASSES = {v: k for k, v in UE1_TO_UE25_CLASSES.items()}

LEGACY_TO_UE5_CLASSES = {
    "PlayerStart": "/Script/Engine.PlayerStart",
    "Light": "/Script/Engine.PointLight",
    "SkyZoneInfo": "/Script/Engine.SkyLight",
    "PathNode": "/Script/NavigationSystem.NavMeshBoundsVolume",
}

UE5_TO_UE1_CLASSES = {
    "/Script/Engine.PlayerStart": "Engine.PlayerStart",
    "PlayerStart": "Engine.PlayerStart",
    "/Script/Engine.PointLight": "Engine.Light",
    "PointLight": "Engine.Light",
    "/Script/Engine.SpotLight": "Engine.Light",
    "SpotLight": "Engine.Light",
    "/Script/Engine.DirectionalLight": "Engine.Light",
    "DirectionalLight": "Engine.Light",
}


def ue1_hsv_to_rgb(hue: int = 0, sat: int = 255, brightness: int = 128) -> Tuple[float, float, float]:
    """Converts UE1 0..255 HSV light values into normalized linear-ish RGB [0..1].

    In UE1, LightSaturation is inverted: 0 = 100% pure saturated color, 255 = pure white (0% saturation).
    """
    h = (hue % 256) / 255.0
    s = max(0.0, min(1.0, 1.0 - (max(0, min(255, int(sat))) / 255.0)))
    v = max(0.05, min(1.0, brightness / 255.0))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return (round(r, 4), round(g, 4), round(b, 4))


def rgb_to_ue1_hsv(r: float, g: float, b: float) -> Tuple[int, int, int]:
    """Converts normalized RGB [0..1] into UE1 integer (LightHue, LightSaturation, LightBrightness)."""
    r_c = max(0.0, min(1.0, float(r)))
    g_c = max(0.0, min(1.0, float(g)))
    b_c = max(0.0, min(1.0, float(b)))
    h, s, v = colorsys.rgb_to_hsv(r_c, g_c, b_c)
    return (
        int(round(h * 255.0)) % 256,
        max(0, min(255, int(round((1.0 - s) * 255.0)))),
        max(16, min(255, int(round(v * 255.0)))),
    )


def _snap(val: float, grid: float) -> float:
    return round(val / grid) * grid if grid > 0 else val


class UniversalLevelTranspiler:
    """Bidirectional transpiler across UE1, UE2.5, and UE5."""

    @classmethod
    def t3d_to_ir(cls, t3d_path: Path, source_gen: str = "UE1") -> Dict[str, Any]:
        """Parses a UE1/UE2.5 T3D file into the metric `uah.level_ir.v1` intermediate representation."""
        src = Path(t3d_path)
        graph = T3DSceneGraph.from_file(src)
        scale = SCALE_UU_PER_METER.get(source_gen.upper(), 64.0)

        ir_brushes: List[Dict[str, Any]] = []
        for b in graph.level_brushes():
            bx0, by0, bz0, bx1, by1, bz1 = b.bbox
            cx = (bx0 + bx1) * 0.5 / scale
            cy = (by0 + by1) * 0.5 / scale
            cz = (bz0 + bz1) * 0.5 / scale
            dx = max((bx1 - bx0) / scale, 0.25)
            dy = max((by1 - by0) / scale, 0.25)
            dz = max((bz1 - bz0) / scale, 0.25)

            polys_ir = []
            for poly in b.polygons:
                wverts = poly.get("world_vertices") or poly.get("vertices", [])
                polys_ir.append({
                    "texture": poly.get("texture", ""),
                    "flags": poly.get("flags", 0),
                    "vertices_m": [[round(v[0] / scale, 4), round(v[1] / scale, 4), round(v[2] / scale, 4)] for v in wverts],
                })

            ir_brushes.append({
                "name": b.name,
                "csg_oper": b.csg_oper,
                "is_semisolid": b.is_semisolid,
                "has_fake_backdrop": b.has_fake_backdrop,
                "center_m": [round(cx, 4), round(cy, 4), round(cz, 4)],
                "dims_m": [round(dx, 4), round(dy, 4), round(dz, 4)],
                "textures": b.textures,
                "polygons": polys_ir,
            })

        ir_actors: List[Dict[str, Any]] = []
        for a in graph.actors:
            loc_m = [round(a.location[0] / scale, 4), round(a.location[1] / scale, 4), round(a.location[2] / scale, 4)]
            entry: Dict[str, Any] = {
                "name": a.name,
                "source_class": a.actor_class,
                "short_class": a.short_class,
                "location_m": loc_m,
                "rotation": list(a.rotation),
                "properties": dict(a.properties),
            }
            if a.short_class.lower() == "light":
                hue = int(float(a.properties.get("LightHue", 0)))
                sat = int(float(a.properties.get("LightSaturation", 255)))
                bri = int(float(a.properties.get("LightBrightness", 180)))
                entry["light_rgb"] = list(ue1_hsv_to_rgb(hue, sat, bri))
                entry["light_intensity"] = round((bri / 255.0) * 6500.0, 1)
            ir_actors.append(entry)

        return {
            "schema": "uah.level_ir.v1",
            "source": str(src),
            "source_generation": source_gen.upper(),
            "brushes": ir_brushes,
            "actors": ir_actors,
        }

    @staticmethod
    def _remap_t3d_classes_and_textures(text: str, class_map: Dict[str, str], sanitize_ut99: bool = False) -> Tuple[str, int]:
        remaps = 0
        out = text
        for src_cls, dst_cls in class_map.items():
            pattern = re.compile(re.escape(src_cls), flags=re.IGNORECASE)
            if pattern.search(out):
                out, n = pattern.subn(dst_cls, out)
                remaps += n
        if sanitize_ut99:
            def _tex_sub(m):
                nonlocal remaps
                fixed = _sanitize_ut99_texture_ref(m.group(2))
                if fixed != m.group(2):
                    remaps += 1
                return f"{m.group(1)}{fixed}"
            out = re.sub(r"(Texture=)([^\s]+)", _tex_sub, out)
        return out, remaps

    @classmethod
    def transpile_ue1_to_ue25(cls, t3d_path: Path, out_t3d: Path) -> Dict[str, Any]:
        src = Path(t3d_path)
        dst = Path(out_t3d)
        text = src.read_text(encoding="utf-8", errors="replace")
        converted, count = cls._remap_t3d_classes_and_textures(text, UE1_TO_UE25_CLASSES, sanitize_ut99=False)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(converted, encoding="utf-8")
        wt = validate_t3d_geometry_watertight(dst)
        return {"ok": bool(wt.get("watertight")), "direction": "UE1->UE2.5", "out_t3d": str(dst), "class_remaps": count, "watertight": wt}

    @classmethod
    def transpile_ue25_to_ue1(cls, t3d_path: Path, out_t3d: Path) -> Dict[str, Any]:
        src = Path(t3d_path)
        dst = Path(out_t3d)
        text = src.read_text(encoding="utf-8", errors="replace")
        converted, count = cls._remap_t3d_classes_and_textures(text, UE25_TO_UE1_CLASSES, sanitize_ut99=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(converted, encoding="utf-8")
        wt = validate_t3d_geometry_watertight(dst)
        return {"ok": bool(wt.get("ok")), "direction": "UE2.5->UE1", "out_t3d": str(dst), "remaps": count, "watertight": wt}

    @staticmethod
    def _export_brush_obj_cm(
        brush_ir: Dict[str, Any],
        out_obj: Path,
        invert_winding: bool = False,
    ) -> bool:
        """Exports an IR brush to a Wavefront `.obj` in UE5 centimeters (with optional inward shell winding)."""
        polys = brush_ir.get("polygons") or []
        verts: List[Tuple[float, float, float]] = []
        faces: List[List[int]] = []
        scale_cm = 100.0

        if polys:
            for p in polys:
                v_list = p.get("vertices_m") or []
                if len(v_list) < 3:
                    continue
                idxs = []
                for vx, vy, vz in v_list:
                    verts.append((round(vx * scale_cm, 3), round(vy * scale_cm, 3), round(vz * scale_cm, 3)))
                    idxs.append(len(verts))
                faces.append(list(reversed(idxs)) if invert_winding else idxs)
        else:
            cx, cy, cz = [c * scale_cm for c in brush_ir.get("center_m", [0, 0, 0])]
            hx, hy, hz = [d * scale_cm * 0.5 for d in brush_ir.get("dims_m", [2, 2, 2])]
            verts = [
                (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
                (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
                (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
                (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
            ]
            base_faces = [[1, 4, 3, 2], [5, 6, 7, 8], [1, 2, 6, 5], [2, 3, 7, 6], [3, 4, 8, 7], [4, 1, 5, 8]]
            faces = [list(reversed(f)) if invert_winding else f for f in base_faces]

        if not verts or not faces:
            return False
        lines = [f"# UAH Transpiled Brush: {brush_ir.get('name', 'Brush')} (UE5 cm)"]
        for vx, vy, vz in verts:
            lines.append(f"v {vx:.3f} {vy:.3f} {vz:.3f}")
        for f in faces:
            lines.append("f " + " ".join(str(idx) for idx in f))
        out_obj.parent.mkdir(parents=True, exist_ok=True)
        out_obj.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return True

    @classmethod
    def transpile_legacy_to_ue5(cls, t3d_path: Path, out_dir: Path, source_gen: str = "UE1") -> Dict[str, Any]:
        """
        Transpiles a UE1/UE2.5 `.t3d` map into a complete UE5 export package:
          - `level_ir.json` (`uah.level_ir.v1`)
          - `meshes/<brush>.obj` (Nanite-ready cm Wavefront meshes for additive/semi-solid brushes)
          - `ue5_scene.json` (actors, Lumen lights, StaticMeshActors, PlayerStarts)
          - `import_to_ue5.py` (executable Unreal Editor Python script)
        """
        ir = cls.t3d_to_ir(t3d_path, source_gen=source_gen)
        dst_dir = Path(out_dir)
        meshes_dir = dst_dir / "meshes"
        meshes_dir.mkdir(parents=True, exist_ok=True)

        ue5_actors: List[Dict[str, Any]] = []
        exported_meshes: List[str] = []

        for b in ir["brushes"]:
            oper = b.get("csg_oper", "")
            if oper not in ("CSG_Add", "CSG_Subtract"):
                continue
            safe_bname = sanitize_filename_stem(b.get("name"), default="Brush")
            is_sub = oper == "CSG_Subtract"
            obj_file = meshes_dir / f"SM_{safe_bname}.obj"
            if cls._export_brush_obj_cm(b, obj_file, invert_winding=is_sub):
                exported_meshes.append(str(obj_file))
                ue5_actors.append({
                    "type": "StaticMeshActor",
                    "ue5_class": "/Script/Engine.StaticMeshActor",
                    "brush_role": "subtractive_shell" if is_sub else "additive_solid",
                    "name": f"SM_{safe_bname}",
                    "mesh_obj": str(obj_file),
                    "location_cm": [0.0, 0.0, 0.0],  # vertices baked in world cm
                    "nanite_enabled": True,
                })

        for a in ir["actors"]:
            sc = a["short_class"]
            loc_cm = [round(c * 100.0, 2) for c in a["location_m"]]
            ue5_cls = LEGACY_TO_UE5_CLASSES.get(sc, f"/Script/Engine.Actor")
            actor_entry: Dict[str, Any] = {
                "type": ue5_cls.split(".")[-1],
                "ue5_class": ue5_cls,
                "name": a["name"],
                "location_cm": loc_cm,
            }
            if "light_rgb" in a:
                actor_entry["color_rgb"] = a["light_rgb"]
                actor_entry["intensity"] = a["light_intensity"]
            ue5_actors.append(actor_entry)

        ue5_scene = {
            "schema": "uah.ue5_scene.v1",
            "source_t3d": str(t3d_path),
            "units": "centimeters",
            "lumen_enabled": True,
            "nanite_enabled": True,
            "actors": ue5_actors,
        }

        ir_path = dst_dir / "level_ir.json"
        scene_path = dst_dir / "ue5_scene.json"
        py_path = dst_dir / "import_to_ue5.py"
        ir_path.write_text(json.dumps(ir, indent=2), encoding="utf-8")
        scene_path.write_text(json.dumps(ue5_scene, indent=2), encoding="utf-8")

        scene_path_literal = json.dumps(str(scene_path))
        py_script = f'''"""Auto-generated by UAH UniversalLevelTranspiler — run inside UE5 Python Editor."""
import json
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

SCENE_FILE = Path({scene_path_literal})

def _import_static_mesh(obj_path: str, asset_name: str):
    if not obj_path or unreal is None:
        return None
    task = unreal.AssetImportTask()
    task.filename = obj_path
    task.destination_path = "/Game/UAH_Imported"
    task.destination_name = asset_name
    task.automated = True
    task.save = True
    task.replace_existing = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return unreal.load_asset(f"/Game/UAH_Imported/{{asset_name}}.{{asset_name}}")

def import_scene():
    data = json.loads(SCENE_FILE.read_text(encoding="utf-8"))
    if unreal is None:
        return {{"ok": False, "reason": "Run inside Unreal Editor Python environment", "actor_count": len(data.get("actors", []))}}
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    spawned = 0
    for item in data.get("actors", []):
        loc = item.get("location_cm", [0.0, 0.0, 0.0])
        u_loc = unreal.Vector(loc[0], loc[1], loc[2])
        ue5_cls = item.get("ue5_class", "/Script/Engine.StaticMeshActor" if item.get("type") == "StaticMeshActor" else "/Script/Engine.PointLight")
        u_cls = unreal.load_class(None, ue5_cls)
        if u_cls:
            act = sub.spawn_actor_from_class(u_cls, u_loc)
            if act and item.get("name"):
                act.set_actor_label(item["name"])
            if act and item.get("mesh_obj"):
                sm_asset = _import_static_mesh(item["mesh_obj"], item["name"])
                if sm_asset and hasattr(act, "static_mesh_component") and act.static_mesh_component:
                    act.static_mesh_component.set_static_mesh(sm_asset)
            spawned += 1
    return {{"ok": True, "spawned": spawned}}

if __name__ == "__main__":
    print(import_scene())
'''
        py_path.write_text(py_script, encoding="utf-8")

        return {
            "ok": True,
            "direction": f"{source_gen.upper()}->UE5",
            "out_dir": str(dst_dir),
            "ir_json": str(ir_path),
            "ue5_scene_json": str(scene_path),
            "ue5_import_script": str(py_path),
            "exported_mesh_count": len(exported_meshes),
            "actor_count": len(ue5_actors),
        }

    @classmethod
    def transpile_ue5_to_ue1(
        cls,
        ue5_scene_or_ir_path: Path,
        out_t3d: Path,
        grid_snap: float = 16.0,
    ) -> Dict[str, Any]:
        """
        Down-samples a UE5 scene manifest (`uah.ue5_scene.v1`) or IR (`uah.level_ir.v1`)
        into a watertight, grid-snapped UT99/UE1 subtractive CSG `.t3d` map and validates
        it with both `validate_t3d_geometry_watertight()` and `LayerALevelCritic.lint()`.
        """
        src = Path(ue5_scene_or_ir_path)
        dst = Path(out_t3d)
        data = json.loads(src.read_text(encoding="utf-8"))
        schema = data.get("schema", "")

        # Normalize to UU (100 cm/m -> 64 UU/m => multiply cm by 0.64)
        cm_to_uu = 0.64
        points_uu: List[Tuple[float, float, float]] = []
        brush_specs: List[Tuple[str, Tuple[float, float, float], Tuple[float, float, float], bool]] = []
        starts_uu: List[Tuple[str, Tuple[float, float, float]]] = []
        lights_uu: List[Tuple[str, Tuple[float, float, float], Tuple[int, int, int]]] = []

        if schema == "uah.level_ir.v1":
            for b in data.get("brushes", []):
                c = tuple(_snap(v * 64.0, grid_snap) for v in b.get("center_m", [0, 0, 0]))
                d = tuple(max(32.0, _snap(v * 64.0, grid_snap)) for v in b.get("dims_m", [2, 2, 2]))
                points_uu.append((c[0] - d[0] * 0.5, c[1] - d[1] * 0.5, c[2] - d[2] * 0.5))
                points_uu.append((c[0] + d[0] * 0.5, c[1] + d[1] * 0.5, c[2] + d[2] * 0.5))
                if b.get("csg_oper") == "CSG_Add":
                    brush_specs.append((b["name"], c, d, bool(b.get("is_semisolid", False))))
            for a in data.get("actors", []):
                loc = tuple(_snap(v * 64.0, grid_snap) for v in a.get("location_m", [0, 0, 0]))
                sc = a.get("short_class", "").lower()
                if sc == "playerstart":
                    starts_uu.append((a["name"], loc))
                elif sc == "light":
                    rgb = a.get("light_rgb", [1.0, 0.9, 0.8])
                    lights_uu.append((a["name"], loc, rgb_to_ue1_hsv(*rgb)))
                points_uu.append(loc)
        else:
            for item in data.get("actors", []):
                t_low = str(item.get("type", "")).lower()
                loc_cm = item.get("location_cm") or item.get("location") or [0.0, 0.0, 0.0]
                loc = tuple(_snap(float(v) * cm_to_uu, grid_snap) for v in loc_cm[:3])
                points_uu.append(loc)
                if "playerstart" in t_low:
                    starts_uu.append((item.get("name", f"PlayerStart_{len(starts_uu)}"), loc))
                elif "light" in t_low:
                    rgb = item.get("color_rgb") or item.get("color") or [1.0, 0.9, 0.8]
                    lights_uu.append((item.get("name", f"Light_{len(lights_uu)}"), loc, rgb_to_ue1_hsv(rgb[0], rgb[1], rgb[2])))
                elif "staticmesh" in t_low:
                    dims_cm = item.get("dims_cm") or [200.0, 200.0, 200.0]
                    dims_uu = tuple(max(64.0, _snap(float(v) * cm_to_uu, grid_snap)) for v in dims_cm[:3])
                    brush_specs.append((item.get("name", f"StaticBrush_{len(brush_specs)}"), loc, dims_uu, True))

        # Build enclosing subtractive room with generous margin
        if points_uu:
            xs = [p[0] for p in points_uu]
            ys = [p[1] for p in points_uu]
            zs = [p[2] for p in points_uu]
            min_x, max_x = _snap(min(xs) - 512.0, grid_snap), _snap(max(xs) + 512.0, grid_snap)
            min_y, max_y = _snap(min(ys) - 512.0, grid_snap), _snap(max(ys) + 512.0, grid_snap)
            min_z, max_z = _snap(min(zs) - 128.0, grid_snap), _snap(max(zs) + 384.0, grid_snap)
        else:
            min_x, min_y, min_z, max_x, max_y, max_z = -1024.0, -1024.0, -256.0, 1024.0, 1024.0, 256.0

        room_c = ((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5)
        room_d = (max(1024.0, max_x - min_x), max(1024.0, max_y - min_y), max(512.0, max_z - min_z))
        floor_z = room_c[2] - room_d[2] * 0.5

        brush_blocks = [
            _generate_brush_actor_t3d(
                "TranspiledWorldShell", room_c, room_d, csg_oper="CSG_Subtract",
                floor_tex="UTtech1.Floor.rClfFlr2", wall_tex="UTtech1.Wall.bmwall3", ceil_tex="UTtech1.Ceiling.bmCeiling3",
            )
        ]
        for bname, bc, bd, is_semi in brush_specs:
            brush_blocks.append(
                _generate_brush_actor_t3d(
                    bname, bc, bd, csg_oper="CSG_Add", is_semisolid=is_semi,
                    floor_tex="UTtech1.Floor.rClfFlr2", wall_tex="UTtech1.Wall.bmwall3", ceil_tex="UTtech1.Ceiling.bmCeiling3",
                )
            )

        actor_blocks: List[str] = []
        # Guarantee at least one floor-grounded PlayerStart
        if not starts_uu:
            starts_uu = [("PlayerStart0", (room_c[0], room_c[1], floor_z + 50.0))]
        for sname, sloc in starts_uu:
            grounded_z = max(sloc[2], floor_z + 50.0)
            if grounded_z - floor_z > 128.0:
                grounded_z = floor_z + 50.0
            actor_blocks.append(_generate_actor_t3d("Engine.PlayerStart", sname, (sloc[0], sloc[1], grounded_z)))

        if not lights_uu:
            lights_uu = [("Light0", (room_c[0], room_c[1], room_c[2] + 96.0), (0, 0, 200))]
        for lname, lloc, (hue, sat, bri) in lights_uu:
            actor_blocks.append(
                _generate_actor_t3d("Engine.Light", lname, lloc, {"LightBrightness": bri, "LightHue": hue, "LightSaturation": sat})
            )

        # Add 2 PathNodes so navigation lattice exists
        actor_blocks.append(_generate_actor_t3d("Engine.PathNode", "PathNode0", (room_c[0] - 128.0, room_c[1], floor_z + 50.0)))
        actor_blocks.append(_generate_actor_t3d("Engine.PathNode", "PathNode1", (room_c[0] + 128.0, room_c[1], floor_z + 50.0)))

        t3d_text = _generate_monolithic_t3d_map(
            {"DefaultGameType": "Class'Botpack.DeathMatchPlus'", "Title": '"UE5->UE1 Transpiled Level"'},
            brush_blocks,
            actor_blocks,
        )
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(t3d_text, encoding="utf-8")

        wt = validate_t3d_geometry_watertight(dst)
        graph = T3DSceneGraph.from_file(dst)
        lint = LayerALevelCritic.lint(graph)
        return {
            "ok": bool(wt.get("ok")) and bool(lint.get("ok")),
            "direction": "UE5->UE1",
            "out_t3d": str(dst),
            "watertight": wt,
            "lint": lint,
        }
