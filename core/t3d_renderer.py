"""
Zero-GPU Software Preview Renderer for Unreal T3D Scene Graphs.

Renders crisp orthographic (Top XY, Front XZ, Side YZ) and 3D Isometric views
directly from `T3DSceneGraph` using Pillow—enabling instant visual inspection
and headless CI verification without launching UnrealEd or requiring a GPU.
"""

from __future__ import annotations

import base64
import io
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw

from .t3d_inspector import BBox, BrushRecord, T3DSceneGraph, UT99_MAX_REACH_DIST

BG_COLOR = (13, 17, 23)
PANEL_BG = (19, 25, 34)
GRID_COLOR = (34, 44, 58)
AXIS_COLOR = (68, 86, 112)
BORDER_COLOR = (56, 72, 94)
TEXT_COLOR = (220, 230, 242)
SUBTEXT_COLOR = (145, 165, 190)

BRUSH_COLORS = {
    "CSG_Subtract": (64, 178, 224),
    "CSG_Add": (224, 164, 72),
    "Semisolid": (182, 128, 242),
    "CSG_Active": (220, 72, 72),
}


def _project_iso(x: float, y: float, z: float, cx: float, cy: float, cz: float) -> Tuple[float, float]:
    """Projects 3D Unreal coordinates into 2D isometric coordinates."""
    dx, dy, dz = x - cx, y - cy, z - cz
    # Standard 30-degree isometric projection
    iso_x = (dx - dy) * 0.8660254
    iso_y = (dx + dy) * 0.5 - dz
    return iso_x, iso_y


def _brush_color(brush: BrushRecord) -> Tuple[int, int, int]:
    if brush.is_semisolid:
        return BRUSH_COLORS["Semisolid"]
    return BRUSH_COLORS.get(brush.csg_oper, (160, 170, 185))


def _draw_panel(
    canvas: Image.Image,
    rect: Tuple[int, int, int, int],
    graph: T3DSceneGraph,
    mode: str,
    title: str,
    show_grid: bool = True,
) -> None:
    x0, y0, x1, y1 = rect
    pw = max(x1 - x0, 32)
    ph = max(y1 - y0, 32)
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=PANEL_BG, outline=BORDER_COLOR, width=1)
    draw.rectangle([x0, y0, x1 - 1, y0 + 24], fill=(24, 32, 44), outline=BORDER_COLOR, width=1)
    draw.text((x0 + 10, y0 + 6), title, fill=TEXT_COLOR)

    pad = 28
    vx0, vy0 = x0 + pad, y0 + 32
    vx1, vy1 = x1 - pad, y1 - pad
    vw = max(vx1 - vx0, 16)
    vh = max(vy1 - vy0, 16)

    if show_grid:
        steps = 6
        for s in range(1, steps):
            gx = vx0 + int((vw * s) / steps)
            gy = vy0 + int((vh * s) / steps)
            draw.line([(gx, vy0), (gx, vy1)], fill=GRID_COLOR, width=1)
            draw.line([(vx0, gy), (vx1, gy)], fill=GRID_COLOR, width=1)
        draw.rectangle([vx0, vy0, vx1, vy1], outline=AXIS_COLOR, width=1)

    brushes = graph.level_brushes()
    if not brushes and not graph.actors:
        draw.text((vx0 + 12, vy0 + vh // 2 - 6), "(empty scene)", fill=SUBTEXT_COLOR)
        return

    bbox: BBox = graph.world_bbox or (-512.0, -512.0, -256.0, 512.0, 512.0, 256.0)
    cx = (bbox[0] + bbox[3]) * 0.5
    cy = (bbox[1] + bbox[4]) * 0.5
    cz = (bbox[2] + bbox[5]) * 0.5

    def _to_2d(x: float, y: float, z: float) -> Tuple[float, float]:
        if mode == "top":
            return x, y
        if mode == "front":
            return x, -z
        if mode == "side":
            return y, -z
        return _project_iso(x, y, z, cx, cy, cz)

    # Collect 2D extents from brush vertices & actors
    pts_2d: List[Tuple[float, float]] = []
    for b in brushes:
        for poly in b.polygons:
            for wx, wy, wz in poly.get("world_vertices") or poly.get("vertices", []):
                pts_2d.append(_to_2d(wx, wy, wz))
        # Also include bbox corners for brushes without vertices
        bx0, by0, bz0, bx1, by1, bz1 = b.bbox
        for px in (bx0, bx1):
            for py in (by0, by1):
                for pz in (bz0, bz1):
                    pts_2d.append(_to_2d(px, py, pz))
    for a in graph.actors:
        pts_2d.append(_to_2d(*a.location))

    if not pts_2d:
        pts_2d = [_to_2d(bbox[0], bbox[1], bbox[2]), _to_2d(bbox[3], bbox[4], bbox[5])]

    min_u = min(p[0] for p in pts_2d)
    max_u = max(p[0] for p in pts_2d)
    min_v = min(p[1] for p in pts_2d)
    max_v = max(p[1] for p in pts_2d)
    span_u = max(max_u - min_u, 1.0)
    span_v = max(max_v - min_v, 1.0)
    scale = min(vw / span_u, vh / span_v) * 0.9
    mid_u = (min_u + max_u) * 0.5
    mid_v = (min_v + max_v) * 0.5
    pcx = (vx0 + vx1) * 0.5
    pcy = (vy0 + vy1) * 0.5

    def _screen(x: float, y: float, z: float) -> Tuple[int, int]:
        u, v = _to_2d(x, y, z)
        sx = int(round(pcx + (u - mid_u) * scale))
        sy = int(round(pcy + (v - mid_v) * scale))
        return sx, sy

    # Draw brushes (subtractive first, then solid additive, then semi-solid)
    order = {"CSG_Subtract": 0, "CSG_Add": 1}
    sorted_brushes = sorted(brushes, key=lambda b: (2 if b.is_semisolid else order.get(b.csg_oper, 1)))
    for b in sorted_brushes:
        col = _brush_color(b)
        if b.polygons:
            for poly in b.polygons:
                wverts = poly.get("world_vertices") or poly.get("vertices", [])
                if len(wverts) >= 2:
                    spts = [_screen(*wv) for wv in wverts]
                    spts.append(spts[0])
                    draw.line(spts, fill=col, width=1 if b.csg_oper == "CSG_Subtract" else 2)
        else:
            bx0, by0, bz0, bx1, by1, bz1 = b.bbox
            p0 = _screen(bx0, by0, bz0)
            p1 = _screen(bx1, by1, bz1)
            draw.rectangle([min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])], outline=col, width=1)

    # Draw PathNode reach lines
    pathnodes = graph.actors_of_class("PathNode")
    if len(pathnodes) >= 2:
        for i, pn in enumerate(pathnodes):
            # Connect to up to 2 nearest neighbors for clean lattice readability
            dists = sorted(
                ((math.dist(pn.location, other.location), other) for j, other in enumerate(pathnodes) if j != i),
                key=lambda item: item[0],
            )
            for dist, other in dists[:2]:
                p1 = _screen(*pn.location)
                p2 = _screen(*other.location)
                line_col = (46, 170, 120) if dist <= UT99_MAX_REACH_DIST else (220, 68, 68)
                draw.line([p1, p2], fill=line_col, width=1)

    # Draw actors
    for act in graph.actors:
        sx, sy = _screen(*act.location)
        sc = act.short_class.lower()
        if sc == "playerstart":
            draw.ellipse([sx - 5, sy - 5, sx + 5, sy + 5], fill=(64, 224, 112), outline=(220, 255, 220))
        elif sc == "pathnode":
            draw.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(64, 212, 255))
        elif sc == "light":
            draw.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(255, 232, 92))
        elif sc == "skyzoneinfo":
            draw.rectangle([sx - 4, sy - 4, sx + 4, sy + 4], fill=(112, 168, 255), outline=(255, 255, 255))
        else:
            draw.polygon([(sx, sy - 4), (sx + 4, sy), (sx, sy + 4), (sx - 4, sy)], fill=(255, 148, 64))

    # Scale bar / world extents footer
    ext = f"X:[{bbox[0]:.0f},{bbox[3]:.0f}] Y:[{bbox[1]:.0f},{bbox[4]:.0f}] Z:[{bbox[2]:.0f},{bbox[5]:.0f}]"
    draw.text((x0 + 10, y1 - 18), ext, fill=SUBTEXT_COLOR)


def render_t3d_preview(
    graph: T3DSceneGraph,
    view: str = "quad",
    size: int = 1024,
    show_grid: bool = True,
) -> Image.Image:
    """Renders a 4-view (`quad`) or single-view (`top|front|side|iso`) PNG Image from a T3DSceneGraph."""
    dim = max(256, min(int(size), 2048))
    mode = view.strip().lower()
    if mode not in ("quad", "top", "front", "side", "iso"):
        mode = "quad"

    img = Image.new("RGB", (dim, dim), BG_COLOR)
    if mode == "quad":
        half = dim // 2
        _draw_panel(img, (0, 0, half, half), graph, "top", "TOP (XY)", show_grid=show_grid)
        _draw_panel(img, (half, 0, dim, half), graph, "front", "FRONT (XZ)", show_grid=show_grid)
        _draw_panel(img, (0, half, half, dim), graph, "side", "SIDE (YZ)", show_grid=show_grid)
        _draw_panel(img, (half, half, dim, dim), graph, "iso", "ISOMETRIC 3D", show_grid=show_grid)
    else:
        titles = {
            "top": "TOP (XY)",
            "front": "FRONT (XZ)",
            "side": "SIDE (YZ)",
            "iso": "ISOMETRIC 3D",
        }
        _draw_panel(img, (0, 0, dim, dim), graph, mode, titles[mode], show_grid=show_grid)
    return img


def image_to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def image_to_base64_png(img: Image.Image) -> str:
    return base64.b64encode(image_to_png_bytes(img)).decode("utf-8")


def render_t3d_to_file(
    t3d_path: Path,
    out_path: Path,
    view: str = "quad",
    size: int = 1024,
    show_grid: bool = True,
) -> Dict[str, Any]:
    """Parses a T3D file, renders an offline preview PNG to disk, and returns metadata."""
    graph = T3DSceneGraph.from_file(Path(t3d_path))
    img = render_t3d_preview(graph, view=view, size=size, show_grid=show_grid)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out), format="PNG")
    return {
        "ok": True,
        "out_path": str(out),
        "view": view,
        "width": img.size[0],
        "height": img.size[1],
        "summary": graph.to_compact_summary(),
    }
