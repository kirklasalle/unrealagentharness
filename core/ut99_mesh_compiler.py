"""
Pure-Python UT99 / Unreal Engine 1 Binary Vertex Mesh Compiler (MIT License).

Compiles standard Wavefront `.obj` meshes into Unreal Engine 1 binary vertex mesh
assets (`Models/{Name}_d.3d`, `Models/{Name}_a.3d`) and UnrealScript `Decoration`
source files (`Classes/{Name}.uc`) with `#exec MESH IMPORT` directives so bespoke
props render in UT99 with ZERO BSP tree cuts.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .formula_engine import _sanitize_ut99_texture_ref
from .logger import get_logger

logger = get_logger("UT99MeshCompiler", "ut99_mesh_compiler.log")

_DATA_HDR_STRUCT = struct.Struct("<HH44x")  # 48 bytes
_TRI_STRUCT = struct.Struct("<HHHBBBBBBBBBB")  # 16 bytes
_ANIM_HDR_STRUCT = struct.Struct("<HH")  # 4 bytes
_PACKED_VERT_STRUCT = struct.Struct("<I")  # 4 bytes


def _parse_obj_with_uvs(
    obj_path: Path,
) -> Tuple[List[Tuple[float, float, float]], List[Tuple[float, float]], List[List[Tuple[int, Optional[int]]]]]:
    """Parses vertex positions (`v`), optional UVs (`vt`), and indexed faces (`f`)."""
    verts: List[Tuple[float, float, float]] = []
    uvs: List[Tuple[float, float]] = []
    faces: List[List[Tuple[int, Optional[int]]]] = []

    text = Path(obj_path).read_text(encoding="utf-8", errors="replace")
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "v" and len(parts) >= 4:
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif tag == "vt" and len(parts) >= 3:
            uvs.append((float(parts[1]), float(parts[2])))
        elif tag == "f" and len(parts) >= 4:
            loop: List[Tuple[int, Optional[int]]] = []
            for tok in parts[1:]:
                segs = tok.split("/")
                if not segs[0]:
                    continue
                vi = int(segs[0])
                vi = (len(verts) + vi) if vi < 0 else (vi - 1)
                ti: Optional[int] = None
                if len(segs) >= 2 and segs[1]:
                    raw_ti = int(segs[1])
                    raw_ti = (len(uvs) + raw_ti) if raw_ti < 0 else (raw_ti - 1)
                    if 0 <= raw_ti < len(uvs):
                        ti = raw_ti
                if 0 <= vi < len(verts):
                    loop.append((vi, ti))
            if len(loop) >= 3:
                faces.append(loop)
    return verts, uvs, faces


def _pack_11_11_10(x: float, y: float, z: float) -> int:
    """Packs Unreal 1 vertex coords into signed 11:11:10 DWORD (`x*8`, `y*8`, `z*4`)."""
    xi = max(-1024, min(1023, int(round(x * 8.0))))
    yi = max(-1024, min(1023, int(round(y * 8.0))))
    zi = max(-512, min(511, int(round(z * 4.0))))
    return (xi & 0x7FF) | ((yi & 0x7FF) << 11) | ((zi & 0x3FF) << 22)


def _unpack_11_11_10(word: int) -> Tuple[float, float, float]:
    """Unpacks a 32-bit 11:11:10 Unreal 1 vertex word back into local units."""
    xi = word & 0x7FF
    if xi & 0x400:
        xi -= 0x800
    yi = (word >> 11) & 0x7FF
    if yi & 0x400:
        yi -= 0x800
    zi = (word >> 22) & 0x3FF
    if zi & 0x200:
        zi -= 0x400
    return (xi / 8.0, yi / 8.0, zi / 4.0)


def _quantize_uv(u: float, v: float) -> Tuple[int, int]:
    """Quantizes floating-point `[0, 1]` UV coords into `[0, 255]` unsigned bytes smoothly."""
    u_norm = 1.0 if u == 1.0 else (u % 1.0 if (u < 0.0 or u > 1.0) else u)
    v_norm = 1.0 if v == 1.0 else (v % 1.0 if (v < 0.0 or v > 1.0) else v)
    uq = int(round(u_norm * 255.0))
    vq = int(round((1.0 - v_norm) * 255.0))
    return (max(0, min(255, uq)), max(0, min(255, vq)))


def compile_obj_to_ut99_vertex_mesh(
    obj_path: Path,
    output_dir: Path,
    mesh_name: str,
    package_name: str = "UahProps",
    texture_ref: str = "UTtech1.Wall.bmwall3",
    target_height_uu: float = 96.0,
    poly_type: int = 0,
    obj_y_up_to_ue_z_up: bool = True,
) -> Dict[str, Any]:
    """
    Compiles a Wavefront `.obj` mesh into UT99 `_d.3d`, `_a.3d`, and `Decoration` `.uc`
    assets ready for `UCC.exe make` with zero BSP cost.
    """
    src = Path(obj_path)
    out_root = Path(output_dir)
    if not src.exists():
        return {"ok": False, "error": f"OBJ file not found: {src}"}

    raw_verts, raw_uvs, raw_faces = _parse_obj_with_uvs(src)
    if not raw_verts or not raw_faces:
        return {"ok": False, "error": f"OBJ file contains no valid geometry: {src}"}

    safe_name = "".join(c if c.isalnum() or c == "_" else "_" for c in mesh_name).strip("_") or "UahPropMesh"
    safe_pkg = "".join(c if c.isalnum() or c == "_" else "_" for c in package_name).strip("_") or "UahProps"
    safe_tex = _sanitize_ut99_texture_ref(texture_ref)

    ue_verts: List[Tuple[float, float, float]] = []
    for vx, vy, vz in raw_verts:
        if obj_y_up_to_ue_z_up:
            ue_verts.append((vx, -vz, vy))
        else:
            ue_verts.append((vx, vy, vz))

    min_x = min(v[0] for v in ue_verts)
    max_x = max(v[0] for v in ue_verts)
    min_y = min(v[1] for v in ue_verts)
    max_y = max(v[1] for v in ue_verts)
    min_z = min(v[2] for v in ue_verts)
    max_z = max(v[2] for v in ue_verts)

    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    span_x = max(max_x - min_x, 1e-4)
    span_y = max(max_y - min_y, 1e-4)
    span_z = max(max_z - min_z, 1e-4)

    # Center XY at 0 and center Z around middle so packed vertices fit safely in [-120, +120]
    cz = (min_z + max_z) * 0.5
    centered = [(v[0] - cx, v[1] - cy, v[2] - cz) for v in ue_verts]
    max_half = max(max(abs(v[0]), abs(v[1]), abs(v[2])) for v in centered)
    norm_scale = 120.0 / max(max_half, 1e-4)
    packed_space_verts = [(v[0] * norm_scale, v[1] * norm_scale, v[2] * norm_scale) for v in centered]

    # Compensating scale for #exec MESHMAP SCALE to achieve target_height_uu
    desired_scale = float(target_height_uu) / span_z
    mesh_scale = desired_scale / norm_scale

    # Triangulate faces and build UVs (falling back to cylindrical projection when vt omitted)
    tris: List[Tuple[int, int, int, Tuple[int, int], Tuple[int, int], Tuple[int, int]]] = []
    for loop in raw_faces:
        v0, t0 = loop[0]
        for k in range(1, len(loop) - 1):
            v1, t1 = loop[k]
            v2, t2 = loop[k + 1]
            if v0 == v1 or v1 == v2 or v0 == v2:
                continue

            tri_uvs: List[Tuple[int, int]] = []
            for vi, ti in ((v0, t0), (v1, t1), (v2, t2)):
                if ti is not None:
                    u_f, v_f = raw_uvs[ti]
                else:
                    px, py, pz = centered[vi]
                    ang = (math.atan2(py, px) / (2.0 * math.pi)) + 0.5
                    hv = (pz + span_z * 0.5) / span_z
                    u_f, v_f = ang, max(0.0, min(1.0, hv))
                tri_uvs.append(_quantize_uv(u_f, v_f))

            tris.append((v0, v1, v2, tri_uvs[0], tri_uvs[1], tri_uvs[2]))

    if not tris:
        return {"ok": False, "error": "No valid triangles after triangulation."}

    models_dir = out_root / "Models"
    classes_dir = out_root / "Classes"
    models_dir.mkdir(parents=True, exist_ok=True)
    classes_dir.mkdir(parents=True, exist_ok=True)

    data_path = models_dir / f"{safe_name}_d.3d"
    anim_path = models_dir / f"{safe_name}_a.3d"
    uc_path = classes_dir / f"{safe_name}.uc"

    num_polys = len(tris)
    num_verts = len(packed_space_verts)
    if num_verts > 16383:
        raise ValueError(
            f"UT99 _a.3d frame_size uint16 overflows at {num_verts} vertices (max 16383; 4 bytes/vert)."
        )
    if num_polys > 65535:
        raise ValueError(
            f"UT99 _d.3d num_polys uint16 overflows at {num_polys} triangles (max 65535)."
        )

    data_buf = bytearray(_DATA_HDR_STRUCT.pack(num_polys, num_verts))
    for v0, v1, v2, uv0, uv1, uv2 in tris:
        data_buf.extend(_TRI_STRUCT.pack(
            v0, v1, v2,
            int(poly_type) & 0xFF, 0,
            uv0[0], uv0[1],
            uv1[0], uv1[1],
            uv2[0], uv2[1],
            0, 0,
        ))
    data_path.write_bytes(bytes(data_buf))

    anim_buf = bytearray(_ANIM_HDR_STRUCT.pack(1, num_verts * 4))
    for vx, vy, vz in packed_space_verts:
        anim_buf.extend(_PACKED_VERT_STRUCT.pack(_pack_11_11_10(vx, vy, vz)))
    anim_path.write_bytes(bytes(anim_buf))

    col_radius = max(16.0, round(max(span_x, span_y) * desired_scale * 0.45, 2))
    col_height = max(16.0, round(float(target_height_uu) * 0.5, 2))
    obj_load_line = ""
    tex_symbol = safe_tex
    if "." in safe_tex:
        tex_pkg = safe_tex.split(".", 1)[0]
        tex_symbol = safe_tex.rsplit(".", 1)[-1]
        obj_load_line = f"#exec OBJ LOAD FILE=..\\Textures\\{tex_pkg}.utx PACKAGE={tex_pkg}"

    uc_lines = [
        "// Auto-generated by Unreal Agent Harness UT99 Vertex Mesh Compiler (MIT)",
        f"class {safe_name} extends Decoration;",
        "",
    ]
    if obj_load_line:
        uc_lines.append(obj_load_line)
    uc_lines.extend([
        f"#exec MESH IMPORT MESH={safe_name} ANIVFILE=Models\\{safe_name}_a.3d DATAFILE=Models\\{safe_name}_d.3d X=0 Y=0 Z=0 MLOD=1",
        f"#exec MESH ORIGIN MESH={safe_name} X=0 Y=0 Z=0",
        f"#exec MESH SEQUENCE MESH={safe_name} SEQ=All STARTFRAME=0 NUMFRAMES=1",
        f"#exec MESH SEQUENCE MESH={safe_name} SEQ=Still STARTFRAME=0 NUMFRAMES=1",
        f"#exec MESHMAP NEW MESHMAP={safe_name} MESH={safe_name}",
        f"#exec MESHMAP SCALE MESHMAP={safe_name} X={mesh_scale:.6f} Y={mesh_scale:.6f} Z={mesh_scale:.6f}",
        f"#exec MESHMAP SETTEXTURE MESHMAP={safe_name} NUM=0 TEXTURE={tex_symbol}",
        "",
        "defaultproperties",
        "{",
        "    DrawType=DT_Mesh",
        f"    Mesh=LodMesh'{safe_pkg}.{safe_name}'",
        "    bStatic=True",
        "    bCollideActors=True",
        "    bCollideWorld=False",
        "    bBlockActors=True",
        "    bBlockPlayers=True",
        f"    CollisionRadius={col_radius:.6f}",
        f"    CollisionHeight={col_height:.6f}",
        "}",
        "",
    ])
    uc_text = "\n".join(uc_lines)
    uc_path.write_text(uc_text, encoding="utf-8")

    verification = inspect_ut99_vertex_mesh(data_path, anim_path)
    return {
        "ok": bool(verification.get("ok")),
        "mesh_name": safe_name,
        "package_name": safe_pkg,
        "texture": safe_tex,
        "data_path": str(data_path),
        "anim_path": str(anim_path),
        "uc_path": str(uc_path),
        "num_polys": num_polys,
        "num_verts": num_verts,
        "data_bytes": len(data_buf),
        "anim_bytes": len(anim_buf),
        "mesh_scale": round(mesh_scale, 6),
        "verification": verification,
    }


def inspect_ut99_vertex_mesh(data_path: Path, anim_path: Path) -> Dict[str, Any]:
    """Reads and validates UT99 `_d.3d` and `_a.3d` binary vertex mesh headers and bounds."""
    dp = Path(data_path)
    ap = Path(anim_path)
    if not dp.exists() or not ap.exists():
        return {"ok": False, "error": "Missing _d.3d or _a.3d file."}

    d_bytes = dp.read_bytes()
    a_bytes = ap.read_bytes()
    if len(d_bytes) < _DATA_HDR_STRUCT.size or len(a_bytes) < _ANIM_HDR_STRUCT.size:
        return {"ok": False, "error": "Binary header truncated."}

    num_polys, num_verts = _DATA_HDR_STRUCT.unpack_from(d_bytes, 0)
    num_frames, frame_size = _ANIM_HDR_STRUCT.unpack_from(a_bytes, 0)

    expected_d_size = _DATA_HDR_STRUCT.size + num_polys * _TRI_STRUCT.size
    expected_a_size = _ANIM_HDR_STRUCT.size + num_frames * frame_size

    issues: List[str] = []
    if len(d_bytes) != expected_d_size:
        issues.append(f"_d.3d size mismatch: expected {expected_d_size}, got {len(d_bytes)}")
    if len(a_bytes) != expected_a_size:
        issues.append(f"_a.3d size mismatch: expected {expected_a_size}, got {len(a_bytes)}")
    if num_frames > 0 and frame_size != num_verts * 4:
        issues.append(f"FrameSize {frame_size} != num_verts*4 ({num_verts * 4})")

    for i in range(min(num_polys, max(0, (len(d_bytes) - _DATA_HDR_STRUCT.size) // _TRI_STRUCT.size))):
        v0, v1, v2, *_ = _TRI_STRUCT.unpack_from(d_bytes, _DATA_HDR_STRUCT.size + i * _TRI_STRUCT.size)
        if max(v0, v1, v2) >= num_verts:
            issues.append(f"Triangle {i} vertex index ({v0},{v1},{v2}) out of range (< {num_verts})")
            break

    unpacked: List[Tuple[float, float, float]] = []
    if num_frames > 0 and len(a_bytes) >= _ANIM_HDR_STRUCT.size + num_verts * 4:
        for vi in range(num_verts):
            word = _PACKED_VERT_STRUCT.unpack_from(a_bytes, _ANIM_HDR_STRUCT.size + vi * 4)[0]
            unpacked.append(_unpack_11_11_10(word))

    bbox = None
    if unpacked:
        bbox = [
            round(min(v[0] for v in unpacked), 3),
            round(min(v[1] for v in unpacked), 3),
            round(min(v[2] for v in unpacked), 3),
            round(max(v[0] for v in unpacked), 3),
            round(max(v[1] for v in unpacked), 3),
            round(max(v[2] for v in unpacked), 3),
        ]

    return {
        "ok": len(issues) == 0 and num_polys > 0 and num_verts > 0,
        "num_polys": num_polys,
        "num_verts": num_verts,
        "num_frames": num_frames,
        "frame_size": frame_size,
        "unpacked_bbox": bbox,
        "issues": issues,
    }
