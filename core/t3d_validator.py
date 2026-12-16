"""
Pure-Python T3D Geometry Watertight Validator & Self-Healing Repair Engine.

Performs 3D-Printer pre-flight verification on UT99 / UE1 / UE2 `.t3d` brushes and maps:
  - Begin/End structural block balance (Polygon, Brush, Actor)
  - Polygon vertex limits (3 <= verts <= 16 UE1 FPoly::MAX_VERTICES)
  - Zero-length / collapsed edge detection
  - Newell's method polygon normal computation (resilient to collinear leading vertices)
  - Plane coplanarity, vertex winding, and convexity checks
  - Closed-shell 3D volume / directed half-edge manifold verification per solid brush
  - Legacy UT99 texture alias detection & remapping
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .ue1_constants import EPolyFlags

_NON_SOLID_MASK = int(
    EPolyFlags.PF_NOT_SOLID | EPolyFlags.PF_PORTAL | EPolyFlags.PF_TWO_SIDED | EPolyFlags.PF_INVISIBLE
)


def _newell_normal(verts: List[Tuple[float, float, float]]) -> Tuple[float, float, float]:
    """Computes polygon normal using Newell's method across all vertices."""
    nx = ny = nz = 0.0
    n = len(verts)
    for i in range(n):
        x1, y1, z1 = verts[i]
        x2, y2, z2 = verts[(i + 1) % n]
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    if mag < 1e-9:
        return (0.0, 0.0, 0.0)
    return (nx / mag, ny / mag, nz / mag)


def _quantize_v(v: Tuple[float, float, float]) -> Tuple[int, int, int]:
    """Quantizes 3D vertex to 0.01 UU integer grid for manifold edge matching."""
    return (int(round(v[0] * 100.0)), int(round(v[1] * 100.0)), int(round(v[2] * 100.0)))


def _check_brush_manifold(
    poly_verts_list: List[List[Tuple[float, float, float]]],
) -> Tuple[int, int]:
    """Returns (unpaired_edge_count, non_manifold_edge_count) for a brush's polygons."""
    edge_counts: Dict[Tuple[Tuple[int, int, int], Tuple[int, int, int]], int] = {}
    for verts in poly_verts_list:
        if len(verts) < 3:
            continue
        qverts = [_quantize_v(v) for v in verts]
        nv = len(qverts)
        for i in range(nv):
            a = qverts[i]
            b = qverts[(i + 1) % nv]
            if a == b:
                continue
            edge_counts[(a, b)] = edge_counts.get((a, b), 0) + 1

    unpaired = 0
    non_manifold = 0
    for (a, b), cnt in edge_counts.items():
        if cnt > 1:
            non_manifold += cnt - 1
        rev_cnt = edge_counts.get((b, a), 0)
        if rev_cnt != cnt:
            unpaired += abs(cnt - rev_cnt)
    return unpaired, non_manifold


def validate_t3d_geometry_watertight(t3d_path: Path) -> Dict[str, Any]:
    """
    Pre-flight 3D-Printer verification of a T3D PolyList or monolithic World Map.
    Verifies Begin/End balance, polygon limits, Newell normals, convexity,
    closed-shell manifold topology per solid brush, and deprecated textures.
    """
    from .formula_engine import UT99_TEXTURE_ALIASES

    path = Path(t3d_path)
    if not path.exists():
        return {
            "ok": False,
            "watertight": False,
            "file": str(path),
            "polygon_count": 0,
            "brush_count": 0,
            "actor_count": 0,
            "max_vertices_seen": 0,
            "open_boundary_edges": 0,
            "deprecated_textures": [],
            "geometry_issues": [f"T3D file not found: {path}"],
            "suggestions": ["Regenerate procedural T3D assets via FormulaEngine before compiling."],
        }

    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    begin_poly_count = sum(1 for l in lines if l.strip().startswith("Begin Polygon"))
    end_poly_count = sum(1 for l in lines if l.strip().startswith("End Polygon"))
    begin_actor_count = sum(1 for l in lines if l.strip().startswith("Begin Actor"))
    end_actor_count = sum(1 for l in lines if l.strip().startswith("End Actor"))
    brush_count = sum(1 for l in lines if l.strip().startswith("Begin Brush"))
    end_brush_count = sum(1 for l in lines if l.strip().startswith("End Brush"))

    geometry_issues: List[str] = []
    deprecated_textures: List[str] = []
    suggestions: List[str] = []
    max_vertices_seen = 0
    open_boundary_edges = 0

    if begin_poly_count != end_poly_count:
        geometry_issues.append(f"Unbalanced Polygon blocks: {begin_poly_count} Begin vs {end_poly_count} End.")
    if begin_actor_count != end_actor_count:
        geometry_issues.append(f"Unbalanced Actor blocks: {begin_actor_count} Begin vs {end_actor_count} End.")
    if brush_count != end_brush_count:
        geometry_issues.append(f"Unbalanced Brush blocks: {brush_count} Begin vs {end_brush_count} End.")

    alias_lookup = {k.lower(): k for k in UT99_TEXTURE_ALIASES}
    poly_blocks = re.findall(r"Begin Polygon([^\r\n]*)\r?\n(.*?)\r?\n\s*End Polygon", text, flags=re.DOTALL)
    for p_idx, (header, body) in enumerate(poly_blocks):
        tex_m = re.search(r"Texture=([^\s]+)", header)
        if tex_m:
            tex_val = tex_m.group(1)
            if tex_val.lower() in alias_lookup and tex_val not in deprecated_textures:
                deprecated_textures.append(tex_val)

        norm_m = re.search(r"Normal\s+([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)", body)
        verts = [
            tuple(float(v) for v in m.groups())
            for m in re.finditer(r"Vertex\s+([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)", body)
        ]
        max_vertices_seen = max(max_vertices_seen, len(verts))
        if len(verts) < 3:
            geometry_issues.append(f"Polygon #{p_idx} has fewer than 3 vertices ({len(verts)}).")
            continue
        if len(verts) > 16:
            geometry_issues.append(
                f"Polygon #{p_idx} has {len(verts)} vertices (> 16 UE1 FPoly::MAX_VERTICES limit)."
            )

        for vi in range(len(verts)):
            v_a = verts[vi]
            v_b = verts[(vi + 1) % len(verts)]
            dist_sq = sum((v_a[k] - v_b[k]) ** 2 for k in range(3))
            if dist_sq < 1e-6:
                geometry_issues.append(
                    f"Polygon #{p_idx} contains a collapsed edge between vertex {vi} and {(vi + 1) % len(verts)}."
                )
                break

        if norm_m:
            nx, ny, nz = float(norm_m.group(1)), float(norm_m.group(2)), float(norm_m.group(3))
            n_mag = math.sqrt(nx * nx + ny * ny + nz * nz)
            if abs(n_mag - 1.0) > 0.05:
                geometry_issues.append(f"Polygon #{p_idx} normal is not unit length (|N|={n_mag:.4f}).")
            else:
                v0 = verts[0]
                for vi, v in enumerate(verts[1:], start=1):
                    plane_err = abs((v[0] - v0[0]) * nx + (v[1] - v0[1]) * ny + (v[2] - v0[2]) * nz)
                    if plane_err > 0.25:
                        geometry_issues.append(f"Polygon #{p_idx} vertex {vi} deviates from face plane by {plane_err:.3f} UU.")
                        break

                newell_n = _newell_normal(verts)
                if sum(abs(c) for c in newell_n) < 1e-6:
                    geometry_issues.append(f"Polygon #{p_idx} has zero/degenerate polygon area.")
                elif (newell_n[0] * nx + newell_n[1] * ny + newell_n[2] * nz) <= -1e-4:
                    geometry_issues.append(f"Polygon #{p_idx} vertex winding disagrees with declared Normal.")

                turn_sign = 0
                nv = len(verts)
                for vi in range(nv):
                    va, vb, vc = verts[vi], verts[(vi + 1) % nv], verts[(vi + 2) % nv]
                    ab = (vb[0] - va[0], vb[1] - va[1], vb[2] - va[2])
                    bc = (vc[0] - vb[0], vc[1] - vb[1], vc[2] - vb[2])
                    tx = ab[1] * bc[2] - ab[2] * bc[1]
                    ty = ab[2] * bc[0] - ab[0] * bc[2]
                    tz = ab[0] * bc[1] - ab[1] * bc[0]
                    turn = tx * nx + ty * ny + tz * nz
                    if abs(turn) > 1e-3:
                        cur_sign = 1 if turn > 0.0 else -1
                        if turn_sign == 0:
                            turn_sign = cur_sign
                        elif cur_sign != turn_sign:
                            geometry_issues.append(
                                f"Polygon #{p_idx} is non-convex (concave turn at vertex {(vi + 1) % nv})."
                            )
                            break

    # Closed-shell volume & half-edge manifold verification per solid Brush block
    actor_brush_blocks = re.findall(
        r"Begin Actor\s+Class=(?:Engine\.)?Brush([^\r\n]*)\r?\n(.*?)\r?\nEnd Actor",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if actor_brush_blocks:
        for b_idx, (a_hdr, a_body) in enumerate(actor_brush_blocks):
            csg_m = re.search(r"CsgOper\s*=\s*([A-Za-z0-9_]+)", a_body, flags=re.IGNORECASE)
            csg_op = csg_m.group(1) if csg_m else "CSG_Add"
            if csg_op == "CSG_Active":
                continue
            pflags_m = re.search(r"PolyFlags\s*=\s*(\d+)", a_body, flags=re.IGNORECASE)
            brush_flags = int(pflags_m.group(1)) if pflags_m else 0
            if (brush_flags & _NON_SOLID_MASK) != 0:
                continue

            b_polys = re.findall(r"Begin Polygon([^\r\n]*)\r?\n(.*?)\r?\n\s*End Polygon", a_body, flags=re.DOTALL)
            if not b_polys or len(b_polys) == 1:
                continue
            if len(b_polys) < 4:
                geometry_issues.append(
                    f"Solid Brush #{b_idx} ({csg_op}) has only {len(b_polys)} polygon(s); "
                    "at least 4 polygons are required for a closed 3D volume."
                )
                continue

            poly_verts_for_manifold: List[List[Tuple[float, float, float]]] = []
            for p_hdr, p_body in b_polys:
                p_verts = [
                    tuple(float(v) for v in m.groups())
                    for m in re.finditer(r"Vertex\s+([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)", p_body)
                ]
                if len(p_verts) >= 3:
                    poly_verts_for_manifold.append(p_verts)
            unpaired, _ = _check_brush_manifold(poly_verts_for_manifold)
            open_boundary_edges += unpaired
            if unpaired > 0:
                geometry_issues.append(
                    f"Solid Brush #{b_idx} ({csg_op}) is not watertight ({unpaired} open boundary half-edge(s))."
                )
    elif poly_blocks and 2 <= len(poly_blocks) < 4:
        geometry_issues.append(
            f"Standalone T3D PolyList has only {len(poly_blocks)} polygon(s); cannot form a closed 3D volume."
        )

    if deprecated_textures:
        suggestions.append(
            f"Run repair_t3d_file() to remap {len(deprecated_textures)} deprecated/missing UT99 texture(s): {', '.join(deprecated_textures[:5])}."
        )
    if geometry_issues:
        suggestions.append("Run repair_t3d_file() to prune collapsed vertices and re-normalize face normals before MAP REBUILD.")

    watertight = len(geometry_issues) == 0
    ok = watertight and len(deprecated_textures) == 0
    return {
        "ok": ok,
        "watertight": watertight,
        "file": str(path),
        "polygon_count": len(poly_blocks),
        "brush_count": brush_count,
        "actor_count": begin_actor_count,
        "max_vertices_seen": max_vertices_seen,
        "open_boundary_edges": open_boundary_edges,
        "deprecated_textures": deprecated_textures,
        "geometry_issues": geometry_issues,
        "suggestions": suggestions,
    }


def repair_t3d_file(t3d_path: Path) -> Dict[str, Any]:
    """
    Self-healing T3D repair pass:
    1. Remaps missing/ambiguous UT99 textures via _sanitize_ut99_texture_ref.
    2. Prunes consecutive duplicate/collapsed polygon vertices (prevents FPoly::Fix warnings).
    3. Re-normalizes non-unit face normals using Newell's method.
    """
    from .formula_engine import _sanitize_ut99_texture_ref

    path = Path(t3d_path)
    if not path.exists():
        return {"repaired": False, "changes": 0, "actions": [f"Missing file: {path}"]}

    original = path.read_text(encoding="utf-8", errors="replace")
    repaired_text = original
    changes = 0
    actions: List[str] = []

    def _tex_repl(match: re.Match[str]) -> str:
        nonlocal changes
        prefix, raw_tex = match.group(1), match.group(2)
        fixed = _sanitize_ut99_texture_ref(raw_tex)
        if fixed != raw_tex:
            changes += 1
            msg = f"Texture remap: {raw_tex} -> {fixed}"
            if msg not in actions:
                actions.append(msg)
        return f"{prefix}{fixed}"

    repaired_text = re.sub(r"(Texture=)([^\s]+)", _tex_repl, repaired_text)

    def _poly_repl(match: re.Match[str]) -> str:
        nonlocal changes
        full_block = match.group(0)
        lines = full_block.splitlines()
        vert_indices = [i for i, l in enumerate(lines) if l.strip().startswith("Vertex ")]
        if len(vert_indices) < 3:
            return full_block

        parsed_verts: List[Tuple[float, float, float]] = []
        for idx in vert_indices:
            vm = re.search(r"Vertex\s+([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)", lines[idx])
            if vm:
                parsed_verts.append((float(vm.group(1)), float(vm.group(2)), float(vm.group(3))))

        clean_verts: List[Tuple[float, float, float]] = []
        for v in parsed_verts:
            if not clean_verts or sum((v[k] - clean_verts[-1][k]) ** 2 for k in range(3)) >= 1e-6:
                clean_verts.append(v)
        if len(clean_verts) > 2 and sum((clean_verts[0][k] - clean_verts[-1][k]) ** 2 for k in range(3)) < 1e-6:
            clean_verts.pop()

        modified = False
        if len(clean_verts) >= 3 and len(clean_verts) != len(parsed_verts):
            modified = True
            changes += 1
            actions.append("Removed collapsed polygon vertex")

        norm_idx = next((i for i, l in enumerate(lines) if l.strip().startswith("Normal ")), None)
        if norm_idx is not None and len(clean_verts) >= 3:
            nm = re.search(r"Normal\s+([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)", lines[norm_idx])
            if nm:
                nx, ny, nz = float(nm.group(1)), float(nm.group(2)), float(nm.group(3))
                n_mag = math.sqrt(nx * nx + ny * ny + nz * nz)
                if abs(n_mag - 1.0) > 0.05:
                    ux, uy, uz = _newell_normal(clean_verts)
                    if (ux * ux + uy * uy + uz * uz) >= 1e-6:
                        indent = lines[norm_idx][: len(lines[norm_idx]) - len(lines[norm_idx].lstrip())]
                        lines[norm_idx] = f"{indent}Normal   {ux:+.6f},{uy:+.6f},{uz:+.6f}"
                        modified = True
                        changes += 1
                        actions.append("Re-normalized non-unit face normal")

        if not modified:
            return full_block

        if len(clean_verts) == len(parsed_verts) or not vert_indices:
            return "\n".join(lines)

        first_v = vert_indices[0]
        last_v = vert_indices[-1]
        v_indent = lines[first_v][: len(lines[first_v]) - len(lines[first_v].lstrip())]
        new_v_lines = [f"{v_indent}Vertex   {v[0]:+.6f},{v[1]:+.6f},{v[2]:+.6f}" for v in clean_verts]
        rebuilt = lines[:first_v] + new_v_lines + lines[last_v + 1 :]
        return "\n".join(rebuilt)

    repaired_text = re.sub(
        r"Begin Polygon[^\r\n]*\r?\n.*?\r?\n\s*End Polygon",
        _poly_repl,
        repaired_text,
        flags=re.DOTALL,
    )

    if changes > 0 and repaired_text != original:
        path.write_text(repaired_text, encoding="utf-8")

    return {"repaired": changes > 0, "changes": changes, "actions": actions, "file": str(path)}
