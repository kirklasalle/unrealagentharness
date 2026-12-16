"""
FormulaEngine v4: Fractal Heightfield Terrain & Architectural Detail Kit (MIT License).

Provides watertight, integer-snapped UT99/UE1 CSG geometry and interactive world actors:
  - Sculpted fractal heightfield terrain triangular-prism clusters (FPoly <= 4 verts)
  - True discrete stepped staircases with stringer balustrades
  - Classical column assemblies (plinth base + faceted shaft + flared capital)
  - Diegetic light fixtures (torch sconces, braziers, tech beacons) + bCorona=True lights
  - Watertight ZonePortal (PF_Portal=256) and volumetric god-ray sheets
  - Swimmable WaterZone assemblies (portal sheet + Engine.WaterZone ViewFog)
  - Kinetic Engine.Mover elevators & doors (+ LiftCenter / LiftExit AI navigation)
  - Spatial Engine.AmbientSound emitters
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple

from .formula_engine import (
    _generate_actor_t3d,
    _generate_brush_actor_t3d,
    _generate_brush_polylist_t3d,
    _make_outward_face,
    _sanitize_ut99_texture_ref,
)
from .ue1_constants import (
    EPolyFlags,
    GODRAY_SHEET_FLAGS,
    WATER_PORTAL_FLAGS,
    ZONE_PORTAL_FLAGS,
)

Rect2D = Tuple[float, float, float, float]  # (min_x, min_y, max_x, max_y)

PF_SEMISOLID = int(EPolyFlags.PF_SEMISOLID)
PF_NOT_SOLID = int(EPolyFlags.PF_NOT_SOLID)
PF_TRANSLUCENT = int(EPolyFlags.PF_TRANSLUCENT)
PF_TWO_SIDED = int(EPolyFlags.PF_TWO_SIDED)
PF_PORTAL = int(EPolyFlags.PF_PORTAL)


def _hash2d(ix: int, iy: int, seed: int) -> float:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0x7FFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
    n = n ^ (n >> 16)
    return (n / 2147483647.0) * 2.0 - 1.0


def _smoothstep(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def _value_noise_2d(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    fx = _smoothstep(x - ix)
    fy = _smoothstep(y - iy)
    v00 = _hash2d(ix, iy, seed)
    v10 = _hash2d(ix + 1, iy, seed)
    v01 = _hash2d(ix, iy + 1, seed)
    v11 = _hash2d(ix + 1, iy + 1, seed)
    nx0 = v00 + (v10 - v00) * fx
    nx1 = v01 + (v11 - v01) * fx
    return nx0 + (nx1 - nx0) * fy


def fbm_height_2d(
    x: float,
    y: float,
    seed: int = 1337,
    octaves: int = 3,
    base_freq: float = 1.0 / 512.0,
) -> float:
    """Deterministic 2D smoothstep fBm value noise in `[-1.0, 1.0]`."""
    total = 0.0
    amp = 1.0
    norm = 0.0
    freq = base_freq
    for idx in range(max(1, octaves)):
        total += _value_noise_2d(x * freq, y * freq, seed + idx * 97) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return max(-1.0, min(1.0, total / max(norm, 1e-6)))


def _rects_overlap(a: Rect2D, b: Rect2D) -> bool:
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def _format_polylist(faces: Sequence[Tuple[str, str, Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], List[Tuple[float, float, float]], int]], origin_world: Optional[Tuple[float, float, float]] = None) -> str:
    lines = ["Begin PolyList"]
    for name, tex, norm, texU, texV, verts, flag in faces:
        if origin_world is not None:
            v0 = verts[0]
            d = (
                (origin_world[0] - v0[0]) * norm[0]
                + (origin_world[1] - v0[1]) * norm[1]
                + (origin_world[2] - v0[2]) * norm[2]
            )
            orig = (
                origin_world[0] - d * norm[0],
                origin_world[1] - d * norm[1],
                origin_world[2] - d * norm[2],
            )
        else:
            orig = verts[0]
        lines.append(f"   Begin Polygon Item={name} Texture={tex} Flags={flag}")
        lines.append(f"      Origin   {orig[0]:+.6f},{orig[1]:+.6f},{orig[2]:+.6f}")
        lines.append(f"      Normal   {norm[0]:+.6f},{norm[1]:+.6f},{norm[2]:+.6f}")
        lines.append(f"      TextureU {texU[0]:+.6f},{texU[1]:+.6f},{texU[2]:+.6f}")
        lines.append(f"      TextureV {texV[0]:+.6f},{texV[1]:+.6f},{texV[2]:+.6f}")
        for vx, vy, vz in verts:
            lines.append(f"      Vertex   {vx:+.6f},{vy:+.6f},{vz:+.6f}")
        lines.append("   End Polygon")
    lines.append("End PolyList")
    return "\n".join(lines)


def _wrap_brush_actor(
    name: str,
    location: Tuple[float, float, float],
    polylist: str,
    csg_oper: str = "CSG_Add",
    poly_flags: int = 0,
) -> str:
    indented = "\n".join("        " + line for line in polylist.splitlines())
    pf_line = f"\n    PolyFlags={poly_flags}" if poly_flags else ""
    return (
        f"Begin Actor Class=Brush Name={name}\n"
        f"    CsgOper={csg_oper}{pf_line}\n"
        f"    Location=(X={location[0]:.6f},Y={location[1]:.6f},Z={location[2]:.6f})\n"
        f"    Begin Brush Name={name}_Model\n"
        f"{indented}\n"
        f"    End Brush\n"
        f"    Brush=Model'{name}_Model'\n"
        f"End Actor"
    )


def generate_heightfield_terrain_brushes(
    name_prefix: str,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    cols: int,
    rows: int,
    base_z: float,
    height_fn: Callable[[float, float], float],
    top_tex: str,
    side_tex: str,
    bottom_tex: Optional[str] = None,
    uv_scale: float = 2.0,
    exclusion_rects: Optional[Sequence[Rect2D]] = None,
    is_semisolid: bool = True,
    min_height_uu: float = 24.0,
) -> List[str]:
    """
    Generates watertight, integer-snapped triangular-prism heightfield terrain brushes.
    Each grid quad splits into 2 planar 5-face convex prisms (`<= 4` verts per face),
    automatically skipping any triangle overlapping `exclusion_rects` (fortresses,
    roads, PlayerStarts, rivers).
    """
    if cols < 1 or rows < 1:
        return []
    safe_top = _sanitize_ut99_texture_ref(top_tex)
    safe_side = _sanitize_ut99_texture_ref(side_tex)
    safe_bottom = _sanitize_ut99_texture_ref(bottom_tex or side_tex)
    exclusions = list(exclusion_rects or [])
    flag = PF_SEMISOLID if is_semisolid else 0
    snap_base_z = float(round(base_z))

    step_x = (x_max - x_min) / float(cols)
    step_y = (y_max - y_min) / float(rows)

    grid: List[List[Tuple[float, float, float]]] = []
    for r in range(rows + 1):
        row_pts: List[Tuple[float, float, float]] = []
        wy = float(round(y_min + r * step_y))
        for c in range(cols + 1):
            wx = float(round(x_min + c * step_x))
            wz = float(round(max(snap_base_z + 12.0, height_fn(wx, wy))))
            row_pts.append((wx, wy, wz))
        grid.append(row_pts)

    brushes: List[str] = []
    idx = 0
    for r in range(rows):
        for c in range(cols):
            p00 = grid[r][c]
            p10 = grid[r][c + 1]
            p11 = grid[r + 1][c + 1]
            p01 = grid[r + 1][c]

            for tri in ((p00, p10, p11), (p00, p11, p01)):
                t_rect: Rect2D = (
                    min(p[0] for p in tri),
                    min(p[1] for p in tri),
                    max(p[0] for p in tri),
                    max(p[1] for p in tri),
                )
                if any(_rects_overlap(t_rect, ex) for ex in exclusions):
                    continue
                if max(p[2] for p in tri) - snap_base_z < min_height_uu:
                    continue

                cx = float(round(sum(p[0] for p in tri) / 3.0))
                cy = float(round(sum(p[1] for p in tri) / 3.0))
                cz = snap_base_z

                top_local = [(p[0] - cx, p[1] - cy, p[2] - cz) for p in tri]
                bot_local = [(p[0] - cx, p[1] - cy, 0.0) for p in tri]

                # Guard against collinear XY vertices
                ax, ay = top_local[1][0] - top_local[0][0], top_local[1][1] - top_local[0][1]
                bx, by = top_local[2][0] - top_local[0][0], top_local[2][1] - top_local[0][1]
                if abs(ax * by - ay * bx) < 4.0:
                    continue

                avg_top_z = sum(v[2] for v in top_local) / 3.0
                ref = (0.0, 0.0, avg_top_z * 0.45)

                faces = [
                    _make_outward_face(
                        "Bottom", safe_bottom,
                        [bot_local[0], bot_local[2], bot_local[1]],
                        flag, ref, uv_scale_u=uv_scale, uv_scale_v=uv_scale,
                    ),
                    _make_outward_face(
                        "Top", safe_top,
                        [top_local[0], top_local[1], top_local[2]],
                        flag, ref, uv_scale_u=uv_scale, uv_scale_v=uv_scale,
                    ),
                ]
                for ei in range(3):
                    ej = (ei + 1) % 3
                    faces.append(_make_outward_face(
                        f"Skirt_{ei}", safe_side,
                        [bot_local[ei], bot_local[ej], top_local[ej], top_local[ei]],
                        flag, ref, uv_scale_u=uv_scale, uv_scale_v=uv_scale,
                    ))

                polylist = _format_polylist(faces, origin_world=(-cx, -cy, -cz))
                brushes.append(_wrap_brush_actor(
                    f"{name_prefix}_{idx}",
                    (cx, cy, cz),
                    polylist,
                    csg_oper="CSG_Add",
                    poly_flags=flag,
                ))
                idx += 1

    return brushes


def generate_stepped_stairs_brushes(
    name_prefix: str,
    location: Tuple[float, float, float],
    dimensions: Tuple[float, float, float],
    direction: str = "E",
    step_count: int = 8,
    tread_tex: str = "NaliCast.Floor.steps",
    riser_tex: str = "NaliCast.Wall.CasWAL",
    stringer_tex: Optional[str] = None,
    is_semisolid: bool = True,
) -> List[str]:
    """
    Generates a discrete stepped staircase made of grounded `step_count` box prisms
    ascending toward `direction` (`E`, `W`, `N`, `S`), plus optional side stringer rails.
    """
    dx, dy, dz = float(dimensions[0]), float(dimensions[1]), float(dimensions[2])
    lx, ly, lz = float(location[0]), float(location[1]), float(location[2])
    steps = max(2, int(step_count))
    d = direction.strip().upper()
    base_z = lz - dz * 0.5
    step_h = dz / float(steps)

    safe_tread = _sanitize_ut99_texture_ref(tread_tex)
    safe_riser = _sanitize_ut99_texture_ref(riser_tex)
    brushes: List[str] = []

    for i in range(steps):
        frac_end = (i + 1) / float(steps)
        h_i = float(round(step_h * (i + 1)))
        cz = float(round(base_z + h_i * 0.5))

        if d in ("E", "X+"):
            tread_w = dx / float(steps)
            cx = float(round((lx - dx * 0.5) + tread_w * (i + 0.5)))
            cy = ly
            dims_i = (float(max(4, round(tread_w))), float(max(8, round(dy))), float(max(4, h_i)))
        elif d in ("W", "X-"):
            tread_w = dx / float(steps)
            cx = float(round((lx + dx * 0.5) - tread_w * (i + 0.5)))
            cy = ly
            dims_i = (float(max(4, round(tread_w))), float(max(8, round(dy))), float(max(4, h_i)))
        elif d in ("N", "Y+"):
            tread_w = dy / float(steps)
            cx = lx
            cy = float(round((ly - dy * 0.5) + tread_w * (i + 0.5)))
            dims_i = (float(max(8, round(dx))), float(max(4, round(tread_w))), float(max(4, h_i)))
        else:  # "S" / "Y-"
            tread_w = dy / float(steps)
            cx = lx
            cy = float(round((ly + dy * 0.5) - tread_w * (i + 0.5)))
            dims_i = (float(max(8, round(dx))), float(max(4, round(tread_w))), float(max(4, h_i)))

        brushes.append(_generate_brush_actor_t3d(
            f"{name_prefix}_Step{i}",
            (cx, cy, cz),
            dims_i,
            csg_oper="CSG_Add",
            shape="Box",
            floor_tex=safe_riser,
            wall_tex=safe_riser,
            ceil_tex=safe_tread,
            dais_tex=safe_tread,
            is_semisolid=is_semisolid,
        ))

    if stringer_tex:
        safe_str = _sanitize_ut99_texture_ref(stringer_tex)
        if d in ("E", "W", "X+", "X-"):
            rail_shape = "Ramp_E" if d in ("E", "X+") else "Ramp_W"
            for side_idx, sy in enumerate((ly - dy * 0.5 - 12.0, ly + dy * 0.5 + 12.0)):
                brushes.append(_generate_brush_actor_t3d(
                    f"{name_prefix}_Stringer{side_idx}",
                    (lx, float(round(sy)), float(round(lz + 8.0))),
                    (dx, 24.0, dz + 16.0),
                    csg_oper="CSG_Add",
                    shape=rail_shape,
                    floor_tex=safe_str,
                    wall_tex=safe_str,
                    ceil_tex=safe_str,
                    is_semisolid=True,
                ))
        else:
            rail_shape = "Ramp_N" if d in ("N", "Y+") else "Ramp_S"
            for side_idx, sx in enumerate((lx - dx * 0.5 - 12.0, lx + dx * 0.5 + 12.0)):
                brushes.append(_generate_brush_actor_t3d(
                    f"{name_prefix}_Stringer{side_idx}",
                    (float(round(sx)), ly, float(round(lz + 8.0))),
                    (24.0, dy, dz + 16.0),
                    csg_oper="CSG_Add",
                    shape=rail_shape,
                    floor_tex=safe_str,
                    wall_tex=safe_str,
                    ceil_tex=safe_str,
                    is_semisolid=True,
                ))

    return brushes


def generate_classical_column_brushes(
    name_prefix: str,
    base_center: Tuple[float, float, float],
    total_height: float,
    radius: float,
    shaft_tex: str,
    trim_tex: str,
    sides: int = 8,
    is_semisolid: bool = True,
) -> List[str]:
    """Generates a 3-part classical column (molded plinth base + faceted shaft + beveled capital)."""
    bx, by, bz = float(base_center[0]), float(base_center[1]), float(base_center[2])
    h = max(64.0, float(total_height))
    r = max(16.0, float(radius))
    plinth_h = float(round(h * 0.12))
    cap_h = float(round(h * 0.14))
    shaft_h = float(max(16.0, round(h - plinth_h - cap_h)))

    safe_shaft = _sanitize_ut99_texture_ref(shaft_tex)
    safe_trim = _sanitize_ut99_texture_ref(trim_tex)
    col_sides = min(max(6, sides), 8)

    plinth = _generate_brush_actor_t3d(
        f"{name_prefix}_Plinth",
        (bx, by, bz + plinth_h * 0.5),
        (r * 2.4, r * 2.4, plinth_h),
        csg_oper="CSG_Add",
        shape="BeveledBox",
        floor_tex=safe_trim,
        wall_tex=safe_trim,
        ceil_tex=safe_trim,
        is_semisolid=is_semisolid,
    )
    shaft = _generate_brush_actor_t3d(
        f"{name_prefix}_Shaft",
        (bx, by, bz + plinth_h + shaft_h * 0.5),
        (r * 2.0, r * 2.0, shaft_h),
        csg_oper="CSG_Add",
        shape="Cylinder",
        sides=col_sides,
        floor_tex=safe_trim,
        wall_tex=safe_shaft,
        ceil_tex=safe_trim,
        is_semisolid=is_semisolid,
    )
    capital = _generate_brush_actor_t3d(
        f"{name_prefix}_Capital",
        (bx, by, bz + plinth_h + shaft_h + cap_h * 0.5),
        (r * 2.6, r * 2.6, cap_h),
        csg_oper="CSG_Add",
        shape="BeveledBox",
        floor_tex=safe_trim,
        wall_tex=safe_trim,
        ceil_tex=safe_trim,
        is_semisolid=is_semisolid,
    )
    return [plinth, shaft, capital]


def generate_diegetic_light_fixture(
    name_prefix: str,
    location: Tuple[float, float, float],
    fixture_style: str = "torch_sconce",
    light_hue: int = 24,
    light_sat: int = 190,
    light_brightness: int = 210,
    light_radius: int = 72,
    corona: bool = True,
    fixture_tex: str = "NaliCast.Trim.METWALL",
    light_offset: Tuple[float, float, float] = (0.0, 0.0, 28.0),
) -> Tuple[List[str], List[str]]:
    """
    Returns `(brush_blocks, actor_blocks)` pairing a physical light housing brush
    with an `Engine.Light` actor (`bCorona=True` by default) so lights have visible sources.
    """
    lx, ly, lz = float(location[0]), float(location[1]), float(location[2])
    safe_tex = _sanitize_ut99_texture_ref(fixture_tex)
    style = fixture_style.strip().lower()

    if style == "brazier":
        dims = (48.0, 48.0, 40.0)
        shape = "Octagon"
    elif style == "tech_beacon":
        dims = (32.0, 32.0, 48.0)
        shape = "BeveledBox"
    else:
        dims = (24.0, 24.0, 48.0)
        shape = "TrimStrip"

    fixture_brush = _generate_brush_actor_t3d(
        f"{name_prefix}_Fixture",
        (lx, ly, lz),
        dims,
        csg_oper="CSG_Add",
        shape=shape,
        sides=8,
        floor_tex=safe_tex,
        wall_tex=safe_tex,
        ceil_tex=safe_tex,
        is_semisolid=True,
    )

    light_pos = (
        lx + float(light_offset[0]),
        ly + float(light_offset[1]),
        lz + float(light_offset[2]),
    )
    props = {
        "LightBrightness": int(light_brightness),
        "LightHue": int(light_hue),
        "LightSaturation": int(light_sat),
        "LightRadius": int(light_radius),
    }
    if corona:
        props["bCorona"] = "True"
        props["DrawScale"] = "0.450000"

    light_actor = _generate_actor_t3d("Engine.Light", f"{name_prefix}_Light", light_pos, props)
    return [fixture_brush], [light_actor]


def generate_zone_portal_sheet(
    name: str,
    location: Tuple[float, float, float],
    dimensions: Tuple[float, float, float],
    axis: str = "X",
    texture: str = "NaliCast.Trim.METWALL",
    flags: int = ZONE_PORTAL_FLAGS,
) -> str:
    """
    Generates a watertight 4.0-UU-thin `ZonePortal` sheet brush oriented perpendicular to `axis`.
    `flags` defaults to `ZONE_PORTAL_FLAGS` (`PF_Portal=67108864 | PF_NotSolid=8 | PF_Invisible=1`).
    """
    ax = axis.strip().upper()
    dx, dy, dz = float(dimensions[0]), float(dimensions[1]), float(dimensions[2])
    if ax == "X":
        sheet_dims = (4.0, max(16.0, dy), max(16.0, dz))
    elif ax == "Y":
        sheet_dims = (max(16.0, dx), 4.0, max(16.0, dz))
    else:
        sheet_dims = (max(16.0, dx), max(16.0, dy), 4.0)

    safe_tex = _sanitize_ut99_texture_ref(texture)
    return _generate_brush_actor_t3d(
        name,
        location,
        sheet_dims,
        csg_oper="CSG_Add",
        shape="Box",
        floor_tex=safe_tex,
        wall_tex=safe_tex,
        ceil_tex=safe_tex,
        ceil_flags=flags,
        floor_flags=flags,
        wall_flags=flags,
        poly_flags=flags,
    )


def generate_water_zone_assembly(
    name_prefix: str,
    surface_location: Tuple[float, float, float],
    surface_dims: Tuple[float, float, float],
    water_tex: str = "GenFluid.Water.Water1",
    zone_location: Optional[Tuple[float, float, float]] = None,
    fog_rgb: Tuple[float, float, float] = (0.08, 0.24, 0.34),
    ambient_brightness: int = 44,
    ambient_hue: int = 145,
    ambient_sat: int = 165,
) -> Tuple[List[str], List[str]]:
    """
    Generates a swimmable UT99 WaterZone portal sheet (`WATER_PORTAL_FLAGS`:
    `PF_Portal=67108864 | PF_NotSolid=8 | PF_Translucent=4`) paired with an
    `Engine.WaterZone` actor configured with `bWaterZone=True` and underwater `ViewFog`.
    """
    portal_flags = WATER_PORTAL_FLAGS
    portal = generate_zone_portal_sheet(
        f"{name_prefix}_Portal",
        surface_location,
        surface_dims,
        axis="Z",
        texture=water_tex,
        flags=portal_flags,
    )
    z_loc = zone_location or (surface_location[0], surface_location[1], surface_location[2] - 48.0)
    water_zone = _generate_actor_t3d(
        "Engine.WaterZone",
        f"{name_prefix}_Zone",
        z_loc,
        {
            "bWaterZone": "True",
            "bFogZone": "True",
            "ViewFog": f"(X={fog_rgb[0]:.6f},Y={fog_rgb[1]:.6f},Z={fog_rgb[2]:.6f})",
            "AmbientBrightness": int(ambient_brightness),
            "AmbientHue": int(ambient_hue),
            "AmbientSaturation": int(ambient_sat),
        },
    )
    return [portal], [water_zone]


def generate_mover_assembly(
    name_prefix: str,
    location: Tuple[float, float, float],
    dimensions: Tuple[float, float, float],
    key_offset: Tuple[float, float, float] = (0.0, 0.0, 256.0),
    move_time: float = 2.5,
    stay_open_time: float = 3.0,
    floor_tex: str = "UTtech1.Floor.rClfFlr2",
    wall_tex: str = "UTtech1.Trim.bmTrim",
    trim_tex: Optional[str] = None,
    initial_state: str = "StandOpenTimed",
    include_lift_nav: bool = True,
) -> Tuple[List[str], List[str]]:
    """
    Generates an `Engine.Mover` brush actor with 2 keyframes (`KeyPos(0)`, `KeyPos(1)`)
    plus optional `Engine.LiftCenter` and `Engine.LiftExit` bot navigation markers.
    """
    lx, ly, lz = float(location[0]), float(location[1]), float(location[2])
    kx, ky, kz = float(key_offset[0]), float(key_offset[1]), float(key_offset[2])
    polylist = _generate_brush_polylist_t3d(
        dimensions,
        shape="BeveledBox",
        floor_tex=floor_tex,
        wall_tex=wall_tex,
        ceil_tex=floor_tex,
        dais_tex=floor_tex,
        trim_tex=trim_tex or wall_tex,
    )
    indented = "\n".join("        " + line for line in polylist.splitlines())
    mover_actor = (
        f"Begin Actor Class=Engine.Mover Name={name_prefix}\n"
        f"    Location=(X={lx:.6f},Y={ly:.6f},Z={lz:.6f})\n"
        f"    BasePos=(X={lx:.6f},Y={ly:.6f},Z={lz:.6f})\n"
        f"    NumKeys=2\n"
        f"    KeyPos(0)=(X=0.000000,Y=0.000000,Z=0.000000)\n"
        f"    KeyPos(1)=(X={kx:.6f},Y={ky:.6f},Z={kz:.6f})\n"
        f"    MoveTime={float(move_time):.6f}\n"
        f"    StayOpenTime={float(stay_open_time):.6f}\n"
        f"    InitialState={initial_state}\n"
        f"    MoverEncroachType=ME_ReturnWhenEncroach\n"
        f"    Tag={name_prefix}\n"
        f"    Begin Brush Name={name_prefix}_Model\n"
        f"{indented}\n"
        f"    End Brush\n"
        f"    Brush=Model'{name_prefix}_Model'\n"
        f"End Actor"
    )

    nav_actors: List[str] = []
    if include_lift_nav:
        half_z = float(dimensions[2]) * 0.5
        nav_actors.append(_generate_actor_t3d(
            "Engine.LiftCenter",
            f"{name_prefix}_LiftCenter",
            (lx, ly, lz + half_z + 40.0),
            {"LiftTag": name_prefix},
        ))
        nav_actors.append(_generate_actor_t3d(
            "Engine.LiftExit",
            f"{name_prefix}_LiftExitLow",
            (lx - float(dimensions[0]) * 0.5 - 64.0, ly, lz + half_z + 40.0),
            {"LiftTag": name_prefix},
        ))
        nav_actors.append(_generate_actor_t3d(
            "Engine.LiftExit",
            f"{name_prefix}_LiftExitHigh",
            (lx + kx + float(dimensions[0]) * 0.5 + 64.0, ly + ky, lz + kz + half_z + 40.0),
            {"LiftTag": name_prefix},
        ))

    return [mover_actor], nav_actors


def generate_volumetric_godray_sheet(
    name: str,
    location: Tuple[float, float, float],
    dimensions: Tuple[float, float, float] = (24.0, 256.0, 512.0),
    texture: str = "ShaneDay.FLARE10",
    rotation: Optional[Tuple[int, int, int]] = (0, 0, 2400),
) -> str:
    """
    Generates a translucent non-solid volumetric light-shaft sheet (`GODRAY_SHEET_FLAGS = 12`:
    `PF_Translucent | PF_NotSolid`). Built as a watertight thin box prism so 3D-Printer checks
    never report degenerate planes.
    """
    flags = GODRAY_SHEET_FLAGS
    safe_tex = _sanitize_ut99_texture_ref(texture)
    return _generate_brush_actor_t3d(
        name,
        location,
        (max(4.0, float(dimensions[0])), max(16.0, float(dimensions[1])), max(16.0, float(dimensions[2]))),
        csg_oper="CSG_Add",
        shape="Box",
        floor_tex=safe_tex,
        wall_tex=safe_tex,
        ceil_tex=safe_tex,
        ceil_flags=flags,
        floor_flags=flags,
        wall_flags=flags,
        is_semisolid=False,
        poly_flags=flags,
        rotation=rotation,
    )


def generate_ambient_sound_actor(
    name: str,
    location: Tuple[float, float, float],
    sound_ref: str = "Ambient.Water.water1",
    sound_radius: int = 64,
    sound_volume: int = 160,
    sound_pitch: int = 64,
) -> str:
    """Generates an `Engine.AmbientSound` spatial audio emitter."""
    return _generate_actor_t3d(
        "Engine.AmbientSound",
        name,
        location,
        {
            "AmbientSound": f"Sound'{sound_ref}'",
            "SoundRadius": int(sound_radius),
            "SoundVolume": int(sound_volume),
            "SoundPitch": int(sound_pitch),
        },
    )
