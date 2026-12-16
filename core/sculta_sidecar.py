"""
Process-Isolated Sculta Sidecar & Wavefront OBJ -> UT99 Semi-Solid T3D Converter.

LICENSE BOUNDARY (GPL-3.0 Isolation):
  Unreal Agent Harness (UAH) is MIT-licensed. `wrong-nebula/sculta` is GPL-3.0-or-later.
  This module NEVER imports, links, or vendors Sculta Rust/WASM code or binaries.
  Instead, `ScultaSidecar` optionally invokes an externally installed `sculta` CLI
  (or `npx -y sculta-3d`) in a separate OS subprocess via `subprocess.run(..., shell=False)`
  and consumes standard interchange files (`.obj`, `.glb`, `.png`).

  The Wavefront `.obj` -> UT99 Semi-Solid (`PolyFlags=32`) `.t3d` converter below is
  100% original pure-Python MIT code written for UAH.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .formula_engine import _cross, _dot, _normalize, _sanitize_ut99_texture_ref
from .logger import get_logger
from .t3d_validator import validate_t3d_geometry_watertight
from .ue1_constants import EPolyFlags, sanitize_filename_stem

logger = get_logger("ScultaSidecar", "sculta_sidecar.log")

PF_SEMISOLID = int(EPolyFlags.PF_SEMISOLID)
UE1_MAX_POLY_VERTICES = 16
DEFAULT_SCULTA_NPX_PKG = "sculta-3d@0.3.2"


def _snap_val(val: float, grid: float) -> float:
    if grid <= 0.0:
        return val
    return round(val / grid) * grid


def _signed_triangle_volume(v0: Tuple[float, float, float], v1: Tuple[float, float, float], v2: Tuple[float, float, float]) -> float:
    return (
        v0[0] * (v1[1] * v2[2] - v1[2] * v2[1])
        - v0[1] * (v1[0] * v2[2] - v1[2] * v2[0])
        + v0[2] * (v1[0] * v2[1] - v1[1] * v2[0])
    ) / 6.0


def parse_obj_mesh(obj_path: Path) -> Tuple[List[Tuple[float, float, float]], List[List[int]]]:
    """
    Parses vertices (`v`) and face index loops (`f`) from a Wavefront `.obj` file.
    Supports `v`, `v/vt`, `v/vt/vn`, `v//vn`, and negative relative vertex indices.
    """
    verts: List[Tuple[float, float, float]] = []
    faces: List[List[int]] = []

    text = Path(obj_path).read_text(encoding="utf-8", errors="replace")
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "v" and len(parts) >= 4:
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif tag == "f" and len(parts) >= 4:
            loop: List[int] = []
            for tok in parts[1:]:
                v_str = tok.split("/")[0]
                if not v_str:
                    continue
                idx = int(v_str)
                if idx < 0:
                    idx = len(verts) + idx
                else:
                    idx = idx - 1
                if 0 <= idx < len(verts):
                    loop.append(idx)
            if len(loop) >= 3:
                faces.append(loop)
    return verts, faces


def obj_to_ut99_semisolid_t3d(
    obj_path: Path,
    out_t3d_path: Path,
    brush_name: str = "ScultaProp",
    texture: str = "UTtech1.Wall.bmwall3",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale_uu_per_meter: float = 64.0,
    grid_snap: float = 1.0,
    semisolid: bool = True,
    obj_y_up_to_ue_z_up: bool = True,
) -> Dict[str, Any]:
    """
    Converts a Wavefront `.obj` mesh into a watertight UT99/UE1 Brush T3D file
    (defaulting to `PolyFlags=32` Semi-Solid for zero BSP cuts).

    - Converts Y-up glTF/OBJ coordinates `(X, Y, Z)` into Unreal Z-up `(X, -Z, Y)` when enabled.
    - Scales meters -> Unreal Units (default `64.0` UU/m) and snaps to `grid_snap`.
    - Fan-triangulates faces (`<= 16` vertices guaranteed) and drops degenerate triangles.
    - Ensures globally outward winding via signed mesh volume and computes exact unit normals.
    - Validates the resulting `.t3d` via `EngineController.validate_t3d_geometry_watertight()`.
    """
    src = Path(obj_path)
    dst = Path(out_t3d_path)
    if not src.exists():
        return {"ok": False, "error": f"OBJ file not found: {src}"}

    raw_verts, raw_faces = parse_obj_mesh(src)
    if not raw_verts or not raw_faces:
        return {"ok": False, "error": f"OBJ file contains no valid geometry: {src}"}

    transformed_verts: List[Tuple[float, float, float]] = []
    for vx, vy, vz in raw_verts:
        if obj_y_up_to_ue_z_up:
            ux, uy, uz = vx * scale_uu_per_meter, -vz * scale_uu_per_meter, vy * scale_uu_per_meter
        else:
            ux, uy, uz = vx * scale_uu_per_meter, vy * scale_uu_per_meter, vz * scale_uu_per_meter
        transformed_verts.append((
            _snap_val(ux, grid_snap),
            _snap_val(uy, grid_snap),
            _snap_val(uz, grid_snap),
        ))

    # Fan-triangulate every face so every polygon is planar, convex, and <= 16 vertices
    tris: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = []
    for face in raw_faces:
        v0 = transformed_verts[face[0]]
        for k in range(1, len(face) - 1):
            v1 = transformed_verts[face[k]]
            v2 = transformed_verts[face[k + 1]]
            # Skip zero-area / collapsed triangles
            e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
            e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
            c = _cross(e1, e2)
            area2 = math.sqrt(c[0] * c[0] + c[1] * c[1] + c[2] * c[2])
            if area2 < 1e-3:
                continue
            tris.append((v0, v1, v2))

    if not tris:
        return {"ok": False, "error": "No non-degenerate triangles remained after grid snapping."}

    # Ensure globally outward orientation for closed shells via signed volume
    signed_vol = sum(_signed_triangle_volume(t[0], t[1], t[2]) for t in tris)
    if signed_vol < 0.0:
        tris = [(t[0], t[2], t[1]) for t in tris]

    safe_tex = _sanitize_ut99_texture_ref(texture)
    poly_flag = PF_SEMISOLID if semisolid else 0

    poly_lines: List[str] = ["Begin PolyList"]
    for idx, (v0, v1, v2) in enumerate(tris):
        e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
        e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
        n = _normalize(_cross(e1, e2))
        up_hint = (1.0, 0.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
        tex_u = _normalize(_cross(up_hint, n))
        tex_v = _normalize(_cross(n, tex_u))
        poly_lines.extend([
            f"   Begin Polygon Item=Tri{idx} Texture={safe_tex} Flags={poly_flag}",
            f"      Origin   {v0[0]:+.6f},{v0[1]:+.6f},{v0[2]:+.6f}",
            f"      Normal   {n[0]:+.6f},{n[1]:+.6f},{n[2]:+.6f}",
            f"      TextureU {tex_u[0]:+.6f},{tex_u[1]:+.6f},{tex_u[2]:+.6f}",
            f"      TextureV {tex_v[0]:+.6f},{tex_v[1]:+.6f},{tex_v[2]:+.6f}",
            f"      Vertex   {v0[0]:+.6f},{v0[1]:+.6f},{v0[2]:+.6f}",
            f"      Vertex   {v1[0]:+.6f},{v1[1]:+.6f},{v1[2]:+.6f}",
            f"      Vertex   {v2[0]:+.6f},{v2[1]:+.6f},{v2[2]:+.6f}",
            "   End Polygon",
        ])
    poly_lines.append("End PolyList")

    indented_polylist = "\n".join("        " + line for line in poly_lines)
    poly_flags_line = f"    PolyFlags={PF_SEMISOLID}\n" if semisolid else ""
    t3d_content = (
        f"Begin Actor Class=Brush Name={brush_name}\n"
        f"    CsgOper=CSG_Add\n"
        f"{poly_flags_line}"
        f"    Location=(X={location[0]:.6f},Y={location[1]:.6f},Z={location[2]:.6f})\n"
        f"    Begin Brush Name={brush_name}_Model\n"
        f"{indented_polylist}\n"
        f"    End Brush\n"
        f"    Brush=Model'{brush_name}_Model'\n"
        f"End Actor\n"
    )

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(t3d_content, encoding="utf-8")

    # Validate watertightness with pure T3D 3D-Printer validator
    validation = validate_t3d_geometry_watertight(dst)

    return {
        "ok": bool(validation.get("ok")),
        "t3d_path": str(dst),
        "brush_name": brush_name,
        "semisolid": semisolid,
        "poly_count": len(tris),
        "signed_volume_uu3": round(abs(signed_vol), 2),
        "validation": validation,
    }


def _write_closed_loft_obj(
    out_path: Path,
    rings: List[Tuple[float, float, float, int]],
    tilt_x: float = 0.0,
) -> Path:
    """
    Pure-Python MIT helper writing a closed, watertight Y-up `.obj` mesh
    from a stack of `(y_height, rx, rz, sides)` profile rings.
    """
    verts: List[Tuple[float, float, float]] = []
    faces: List[List[int]] = []

    sides = rings[0][3]
    ring_indices: List[List[int]] = []
    for y_h, rx, rz, _ in rings:
        row: List[int] = []
        shift_x = y_h * tilt_x
        for i in range(sides):
            ang = 2.0 * math.pi * i / float(sides)
            vx = rx * math.cos(ang) + shift_x
            vz = rz * math.sin(ang)
            verts.append((vx, y_h, vz))
            row.append(len(verts))
        ring_indices.append(row)

    # Bottom cap (outward normal -Y)
    faces.append(list(reversed(ring_indices[0])))
    # Side quads
    for r_i in range(len(ring_indices) - 1):
        r0 = ring_indices[r_i]
        r1 = ring_indices[r_i + 1]
        for s in range(sides):
            sn = (s + 1) % sides
            faces.append([r0[s], r0[sn], r1[sn], r1[s]])
    # Top cap (outward normal +Y)
    faces.append(list(ring_indices[-1]))

    lines = ["# UAH Pure-Python MIT Procedural Hero Prop (Y-up meters)"]
    for vx, vy, vz in verts:
        lines.append(f"v {vx:.6f} {vy:.6f} {vz:.6f}")
    for f in faces:
        lines.append("f " + " ".join(str(idx) for idx in f))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


SCULTA_HERO_PROP_RECIPES: Dict[str, Dict[str, Any]] = {
    "fortress_statue": {
        "title": "Fortress Sentinel Statue",
        "texture": "NaliCast.Wall.CasWAL",
        "scale_uu_per_meter": 48.0,
        "target_height_uu": 112.0,
        "sculta_code": (
            'units("m")\n'
            "revolve([(0.58, 0.0), (0.54, 0.35), (0.36, 0.50), (0.30, 1.35), "
            "(0.40, 1.70), (0.22, 2.15), (0.06, 2.30)], segs=8)"
        ),
        "rings": [
            (0.00, 0.58, 0.58, 8),
            (0.35, 0.54, 0.54, 8),
            (0.50, 0.36, 0.36, 8),
            (1.35, 0.30, 0.24, 8),
            (1.70, 0.42, 0.28, 8),
            (2.10, 0.20, 0.20, 8),
            (2.30, 0.06, 0.06, 8),
        ],
        "tilt_x": 0.0,
    },
    "desert_obelisk": {
        "title": "Pharaonic Sandstone Obelisk",
        "texture": "Egypt.Hiero1",
        "scale_uu_per_meter": 48.0,
        "target_height_uu": 144.0,
        "sculta_code": (
            'units("m")\n'
            "revolve([(0.65, 0.0), (0.58, 0.45), (0.42, 0.60), (0.24, 2.55), "
            "(0.04, 3.00)], segs=4)"
        ),
        "rings": [
            (0.00, 0.65, 0.65, 4),
            (0.45, 0.58, 0.58, 4),
            (0.60, 0.42, 0.42, 4),
            (2.55, 0.24, 0.24, 4),
            (3.00, 0.04, 0.04, 4),
        ],
        "tilt_x": 0.0,
    },
    "desert_urn": {
        "title": "Ancient Sanctuary Amphora Urn",
        "texture": "Egypt.GypTrim1",
        "scale_uu_per_meter": 48.0,
        "target_height_uu": 72.0,
        "sculta_code": (
            'units("m")\n'
            "revolve([(0.34, 0.0), (0.22, 0.25), (0.48, 0.80), (0.20, 1.20), "
            "(0.32, 1.45)], segs=8)"
        ),
        "rings": [
            (0.00, 0.34, 0.34, 8),
            (0.25, 0.22, 0.22, 8),
            (0.80, 0.48, 0.48, 8),
            (1.20, 0.20, 0.20, 8),
            (1.45, 0.32, 0.32, 8),
        ],
        "tilt_x": 0.0,
    },
    "moonbase_radar": {
        "title": "Orbital Deep-Space Radar Array",
        "texture": "UTtech1.Trim.bmTrim",
        "scale_uu_per_meter": 48.0,
        "target_height_uu": 120.0,
        "sculta_code": (
            'units("m")\n'
            "revolve([(0.55, 0.0), (0.42, 0.30), (0.18, 1.35), (0.72, 1.75), "
            "(0.88, 2.25)], segs=8)"
        ),
        "rings": [
            (0.00, 0.55, 0.55, 8),
            (0.30, 0.42, 0.42, 8),
            (1.35, 0.18, 0.18, 8),
            (1.75, 0.72, 0.56, 8),
            (2.25, 0.88, 0.68, 8),
        ],
        "tilt_x": 0.12,
    },
    "moonbase_console": {
        "title": "Airlock Telemetry Control Console",
        "texture": "Starship.Deco.sh_pnl3",
        "scale_uu_per_meter": 48.0,
        "target_height_uu": 64.0,
        "sculta_code": (
            'units("m")\n'
            "revolve([(0.55, 0.0), (0.45, 0.65), (0.52, 1.05), (0.38, 1.25)], segs=6)"
        ),
        "rings": [
            (0.00, 0.56, 0.42, 6),
            (0.65, 0.44, 0.34, 6),
            (1.05, 0.52, 0.40, 6),
            (1.25, 0.36, 0.28, 6),
        ],
        "tilt_x": 0.10,
    },
}


def generate_procedural_hero_obj(recipe_name: str, out_obj_path: Path) -> Path:
    """Generates a deterministic, watertight Wavefront `.obj` for a named hero prop recipe."""
    spec = SCULTA_HERO_PROP_RECIPES.get(recipe_name, SCULTA_HERO_PROP_RECIPES["fortress_statue"])
    return _write_closed_loft_obj(
        Path(out_obj_path),
        rings=spec["rings"],
        tilt_x=float(spec.get("tilt_x", 0.0)),
    )


def build_hero_prop_brush_t3d(
    recipe_name: str,
    brush_name: str = "HeroProp",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    texture: Optional[str] = None,
    scale_uu_per_meter: Optional[float] = None,
) -> str:
    """
    Synthesizes a monolithic-T3D-ready Semi-Solid (`PolyFlags=32`) hero prop brush block
    directly from `recipe_name` without leaving temporary files behind.
    """
    spec = SCULTA_HERO_PROP_RECIPES.get(recipe_name, SCULTA_HERO_PROP_RECIPES["fortress_statue"])
    tex = texture or spec["texture"]
    scale = float(scale_uu_per_meter or spec.get("scale_uu_per_meter", 48.0))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        obj_p = generate_procedural_hero_obj(recipe_name, tmp / f"{brush_name}.obj")
        t3d_p = tmp / f"{brush_name}.t3d"
        obj_to_ut99_semisolid_t3d(
            obj_path=obj_p,
            out_t3d_path=t3d_p,
            brush_name=brush_name,
            texture=tex,
            location=location,
            scale_uu_per_meter=scale,
            grid_snap=1.0,
            semisolid=True,
        )
        return t3d_p.read_text(encoding="utf-8").strip()


class ScultaSidecar:
    """
    Optional external CLI bridge to `sculta` / `sculta-3d` for watertight prop synthesis.
    Never imports or bundles GPL-3.0 code; communicates purely over subprocess + files.
    """

    @staticmethod
    def list_recipes() -> List[Dict[str, Any]]:
        return [
            {
                "key": k,
                "title": v["title"],
                "texture": v["texture"],
                "target_height_uu": v["target_height_uu"],
            }
            for k, v in SCULTA_HERO_PROP_RECIPES.items()
        ]

    @staticmethod
    def detect() -> Dict[str, Any]:
        sculta_bin = shutil.which("sculta")
        sculta_mcp = shutil.which("sculta-mcp")
        npx_bin = shutil.which("npx")
        mode = "native_cli" if sculta_bin else ("npx_wasm" if npx_bin else "procedural_mit")
        return {
            "sculta_cli": sculta_bin,
            "sculta_mcp": sculta_mcp,
            "npx": npx_bin,
            "available": bool(sculta_bin),
            "npx_available": bool(npx_bin),
            "npx_fallback_ready": bool(npx_bin),
            "mode": mode,
            "recipe_count": len(SCULTA_HERO_PROP_RECIPES),
            "license_boundary": "external-subprocess-only (GPL-3.0 isolated from UAH MIT core)",
        }

    @classmethod
    def synthesize_prop(
        cls,
        sculta_code: str = "",
        output_dir: Path = Path("logs/sculta_props"),
        name: str = "sculta_prop",
        target_engine: str = "ut99_goty",
        texture: Optional[str] = None,
        location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        scale_uu_per_meter: Optional[float] = None,
        grid_snap: float = 1.0,
        export_preview: bool = True,
        allow_npx_fallback: bool = False,
        compile_vertex_mesh: bool = True,
        fallback_to_procedural: bool = True,
        recipe: Optional[str] = None,
        timeout_s: float = 30.0,
    ) -> Dict[str, Any]:
        """
        Runs external `sculta eval --strict` (or pinned `npx` WASM fallback when opted in)
        on `sculta_code` / `recipe`, exports `.obj`, and when targeting UE1/UT99 produces:
          1. A Semi-Solid (`PolyFlags=32`) `.t3d` brush
          2. Optionally a binary `_d.3d` / `_a.3d` + `.uc` Vertex Mesh (`ut99_mesh_compiler`)
        Falls back cleanly to pure-Python MIT procedural `.obj` synthesis if offline
        and `fallback_to_procedural=True` with a valid recipe.
        """
        spec = SCULTA_HERO_PROP_RECIPES.get(recipe) if recipe else None
        effective_code = (sculta_code or (spec["sculta_code"] if spec else "")).strip()
        effective_tex = texture or (spec["texture"] if spec else "UTtech1.Wall.bmwall3")
        effective_scale = float(scale_uu_per_meter or (spec.get("scale_uu_per_meter", 64.0) if spec else 64.0))
        target_h = float(spec.get("target_height_uu", 96.0) if spec else 96.0)

        info = cls.detect()
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_name = sanitize_filename_stem(name, default="sculta_prop")

        obj_path = out_dir / f"{safe_name}.obj"
        glb_path = out_dir / f"{safe_name}.glb"
        png_path = out_dir / f"{safe_name}.png"
        t3d_path = out_dir / f"{safe_name}.t3d"

        source_mode = "none"
        cli_error = ""

        npx_pkg = os.getenv("UAH_SCULTA_NPX_PKG", DEFAULT_SCULTA_NPX_PKG).strip() or DEFAULT_SCULTA_NPX_PKG
        if effective_code and (info["available"] or (allow_npx_fallback and info["npx_available"])):
            base_cmd = [str(info["sculta_cli"])] if info["available"] else [str(info["npx"]), "-y", npx_pkg]
            cmd = [
                *base_cmd,
                "eval",
                "--strict",
                "--out", str(obj_path),
                "--out", str(glb_path),
            ]
            if export_preview:
                cmd.extend(["--render", str(png_path)])

            with tempfile.NamedTemporaryFile("w", suffix=".sculta", encoding="utf-8", delete=False) as tf:
                tf.write(effective_code)
                script_file = Path(tf.name)

            try:
                cmd.append(str(script_file))
                proc = subprocess.run(
                    cmd,
                    cwd=str(out_dir),
                    capture_output=True,
                    text=True,
                    shell=False,
                    timeout=timeout_s,
                )
                if proc.returncode == 0 and obj_path.exists():
                    source_mode = "native_cli" if info["available"] else "npx_wasm"
                else:
                    cli_error = (proc.stderr or proc.stdout or f"returncode={proc.returncode}")[-500:]
            except (OSError, subprocess.SubprocessError) as exc:
                cli_error = str(exc)
            finally:
                try:
                    script_file.unlink(missing_ok=True)
                except OSError:
                    pass
        else:
            cli_error = "External `sculta` CLI is not installed on PATH."

        if source_mode == "none":
            if fallback_to_procedural and (recipe or spec):
                recipe_key = recipe if recipe in SCULTA_HERO_PROP_RECIPES else "fortress_statue"
                generate_procedural_hero_obj(recipe_key, obj_path)
                source_mode = "procedural_mit"
            else:
                return {
                    "ok": False,
                    "installed": bool(info["available"]),
                    "detect": info,
                    "error": cli_error or "External `sculta` CLI is not installed on PATH.",
                    "hint": "Install `sculta` CLI, enable `fallback_to_procedural=True` with a recipe, or pass an existing `.obj` to `obj_to_ut99_semisolid_t3d()`.",
                }

        result: Dict[str, Any] = {
            "ok": True,
            "installed": bool(info["available"]),
            "source_mode": source_mode,
            "recipe": recipe,
            "name": safe_name,
            "obj_path": str(obj_path),
            "glb_path": str(glb_path) if glb_path.exists() else None,
            "preview_png": str(png_path) if png_path.exists() else None,
        }

        if target_engine.startswith("ut99") or target_engine.startswith("ue1"):
            conv = obj_to_ut99_semisolid_t3d(
                obj_path=obj_path,
                out_t3d_path=t3d_path,
                brush_name=safe_name,
                texture=effective_tex,
                location=location,
                scale_uu_per_meter=effective_scale,
                grid_snap=grid_snap,
                semisolid=True,
            )
            result["t3d_conversion"] = conv
            result["ok"] = result["ok"] and bool(conv.get("ok"))

            if compile_vertex_mesh:
                from .ut99_mesh_compiler import compile_obj_to_ut99_vertex_mesh
                vm_res = compile_obj_to_ut99_vertex_mesh(
                    obj_path=obj_path,
                    output_dir=out_dir / "UahProps",
                    mesh_name=safe_name,
                    package_name="UahProps",
                    texture_ref=effective_tex,
                    target_height_uu=target_h,
                )
                result["vertex_mesh"] = vm_res
                result["ok"] = result["ok"] and bool(vm_res.get("ok"))

            result["unrealed_commands"] = [
                f'MAP IMPORT FILE="{t3d_path.resolve()}"',
                "FLUSH",
            ]
        return result
