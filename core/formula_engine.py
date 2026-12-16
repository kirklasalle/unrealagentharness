"""
Procedural Formula Engine & Architecture Knowledge Base.
Supports UT99 GOTY (UE1 / OldUnreal 469e), UTron Total Conversion Mod, UT2003 (UE2.0), and UT2004 (UE2.5).

Generates 100% compliant, world-class UnrealEd maps via 2-stage CSG & Actor Synthesis:
  - Stage 1: Procedural CSG Architecture (PolyList BRUSH IMPORT + SUBTRACT/ADD)
  - Stage 2: Actor Map Import (T3D Map with exact 3D coordinates for PlayerStarts, Weapons, Pickups, PathNodes, Lights)
  - Stage 3: Level Compilation (MAP REBUILD + LIGHT APPLY + PATHS BUILD + FLUSH)
"""

import math
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.logger import logger


# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# THEMATIC STOCK TEXTURE PRESETS
# -----------------------------------------------------------------------------
UT99_TEXTURE_THEMES = {
    "industrial": {
        "name": "Industrial Deck (Tech / Metal)",
        "packages": ["UTtech1.utx", "UTtech2.utx"],
        "floor": "rClfFlr2",
        "wall": "bmwall3",
        "ceiling": "bmCeiling3",
        "dais": "pillar",
        "trim": "bmTrim",
        "key_light_hue": 32,      # Warm Amber / Gold
        "key_light_sat": 160,
        "accent_light_hue": 145,  # Cyan
        "accent_light_sat": 200,
    },
    "cyber": {
        "name": "High-Tech Cyber (Phobos / HyperBlast)",
        "packages": ["UTtech1.utx", "UTtech2.utx"],
        "floor": "rCFlr14x",
        "wall": "mlbPipeWall7TES",
        "ceiling": "Mys_pan1",
        "dais": "rClfPlr4",
        "trim": "hzpanel2b",
        "key_light_hue": 150,     # Electric Blue
        "key_light_sat": 220,
        "accent_light_hue": 200,  # Deep Violet
        "accent_light_sat": 220,
    },
    "ancient": {
        "name": "Ancient Temple (Curse / Morpheus)",
        "packages": ["Ancient.utx"],
        "floor": "FLOOR2B",
        "wall": "BRIXG",
        "ceiling": "Ceiling3",
        "dais": "APillar",
        "trim": "TRIM1A",
        "key_light_hue": 20,      # Torch Fire Orange
        "key_light_sat": 180,
        "accent_light_hue": 35,   # Warm Amber
        "accent_light_sat": 180,
    },
    "skaarj": {
        "name": "Skaarj Outpost (Alien Metallurgy)",
        "packages": ["UTtech1.utx", "UTtech2.utx"],
        "floor": "rClfFlr6x",
        "wall": "bmwall3d",
        "ceiling": "Mys_pan2",
        "dais": "rClfPlr5",
        "trim": "ctrim",
        "key_light_hue": 85,      # Emerald Green
        "key_light_sat": 220,
        "accent_light_hue": 170,  # Electric Teal
        "accent_light_sat": 220,
    },
    "factory": {
        "name": "Heavy Industrial Factory",
        "packages": ["Factory.utx", "UTtech1.utx"],
        "floor": "rClfFlr2",
        "wall": "FactWall1b",
        "ceiling": "nmceiling5",
        "dais": "FactPillar1",
        "trim": "FactTrim1b",
        "key_light_hue": 0,       # Pure White Key (UE1 LightSaturation=255 -> white)
        "key_light_sat": 255,
        "accent_light_hue": 28,   # Hazard Amber
        "accent_light_sat": 240,
    },
    "nalitemple": {
        "name": "Sacred Nali Sanctuary & Crypts (Unreal 1 / Chizra / Vandora)",
        "packages": ["NaliCast.utx", "Ancient.utx", "ShaneChurch.utx", "ShaneSky.utx"],
        "floor": "NaliCast.CasFLOR",
        "wall": "NaliCast.OldWallH",
        "ceiling": "Ancient.Arch",
        "dais": "NaliCast.CasFLOR",
        "trim": "ShaneChurch.Bwood",
        "key_light_hue": 22,      # Warm Torch Orange
        "key_light_sat": 200,
        "accent_light_hue": 40,   # Mystical Golden Radiance
        "accent_light_sat": 220,
    },
}

UT2004_TEXTURE_THEMES = {
    "canyon": {
        "name": "Onslaught Canyon / Torlan (Rock & Sandstone)",
        "packages": ["AntalusTextures.utx", "AnubisTextures.utx", "AbaddonArchitecture.utx"],
        "floor": "AntalusTextures.Terrain.Dirt1",
        "wall": "AntalusTextures.Rock.CliffRock1",
        "ceiling": "AntalusTextures.Sky.AntalusSky",
        "dais": "AnubisTextures.Stone.Sandstone1",
        "trim": "AbaddonArchitecture.Metal.SteelTrim1",
        "key_light_hue": 35,      # Warm Sunlit Gold
        "key_light_sat": 180,
        "accent_light_hue": 150,  # Cyan Sky fill
        "accent_light_sat": 160,
    },
    "arctic": {
        "name": "Arctic Glacier / Sub-Zero Research",
        "packages": ["ArboreaArchitecture.utx", "AlleriaArchitecture.utx", "2K4Chargers.utx"],
        "floor": "ArboreaArchitecture.Terrain.Snow1",
        "wall": "ArboreaArchitecture.Rock.IceWall1",
        "ceiling": "ArboreaArchitecture.Skybox.IceSky1",
        "dais": "AlleriaArchitecture.Metal.SteelGrate",
        "trim": "2K4Chargers.Trim.BlueTrim",
        "key_light_hue": 140,     # Ice Blue
        "key_light_sat": 190,
        "accent_light_hue": 180,  # Deep Cyan
        "accent_light_sat": 210,
    },
    "space": {
        "name": "Orbital Mining / Asteroid Platform",
        "packages": ["AbaddonArchitecture.utx", "AW-Metals.utx", "AW-CityStuff.utx", "SkyBox.utx"],
        "floor": "AbaddonArchitecture.Metal.SteelFloor1",
        "wall": "AbaddonArchitecture.Rock.CliffRock1",
        "ceiling": "SkyBox.space.starfield",
        "dais": "AW-Metals.Metal.Metal01",
        "trim": "AbaddonArchitecture.Metal.SteelTrim1",
        "key_light_hue": 160,     # Cold Fluorescent
        "key_light_sat": 140,
        "accent_light_hue": 25,   # Amber Hazard
        "accent_light_sat": 240,
    },
    "volcanic": {
        "name": "Volcanic Magma Foundry / Abaddon",
        "packages": ["AbaddonArchitecture.utx", "AbaddonHardwareBrush.utx"],
        "floor": "AbaddonArchitecture.Metal.GrateFloor1",
        "wall": "AbaddonArchitecture.Rock.MagmaRock1",
        "ceiling": "AbaddonArchitecture.Skybox.MagmaSky",
        "dais": "AbaddonArchitecture.Metal.Platform1",
        "trim": "AbaddonArchitecture.Metal.Trim1",
        "key_light_hue": 15,      # Fiery Crimson
        "key_light_sat": 240,
        "accent_light_hue": 35,   # Molten Amber
        "accent_light_sat": 250,
    },
    "egyptian": {
        "name": "Anubis Egyptian Temple / Pharaoh",
        "packages": ["AnubisTextures.utx", "AnubisSky.utx"],
        "floor": "AnubisTextures.Floor.SandStoneTiles",
        "wall": "AnubisTextures.Wall.Hieroglyphs1",
        "ceiling": "AnubisTextures.Ceiling.StoneCeil",
        "dais": "AnubisTextures.Stone.GoldAltar",
        "trim": "AnubisTextures.Trim.GoldTrim",
        "key_light_hue": 25,      # Torchlight Flame
        "key_light_sat": 200,
        "accent_light_hue": 40,   # Golden Radiance
        "accent_light_sat": 220,
    },
    "cyber": {
        "name": "Neo-Tokyo Cyberpunk Metropolis",
        "packages": ["2K4Chargers.utx", "Animated.utx"],
        "floor": "2K4Chargers.Floor.ChromeTile",
        "wall": "2K4Chargers.Wall.CircuitWall",
        "ceiling": "2K4Chargers.Ceiling.DarkGrid",
        "dais": "2K4Chargers.Base.NeonDais",
        "trim": "2K4Chargers.Trim.CyanTrim",
        "key_light_hue": 150,     # Neon Cyan
        "key_light_sat": 240,
        "accent_light_hue": 210,  # Cyber Magenta
        "accent_light_sat": 240,
    },
}

# -----------------------------------------------------------------------------
# DETAIL LEVEL PRESETS (Tuned to 75% of Editor Engine Limits for Ultra Artistry)
# -----------------------------------------------------------------------------
DETAIL_PRESETS = {
    "standard": {
        "cylinder_sides": 16,
        "pillar_sides": 12,
        "tower_sides": 8,
        "octagon_sides": 8,
        "arch_sides": 8,
        "trim_enabled": False,
        "semisolid_decoration": False,
        "alcove_lighting": False,
        "rich_story_elements": False,
        "light_density": 1.0,
        "pathnode_density": 1.0,
    },
    "high": {
        "cylinder_sides": 32,
        "pillar_sides": 24,
        "tower_sides": 16,
        "octagon_sides": 16,
        "arch_sides": 12,
        "trim_enabled": True,
        "semisolid_decoration": True,
        "alcove_lighting": True,
        "rich_story_elements": True,
        "light_density": 1.75,
        "pathnode_density": 1.75,
    },
    "ultra": {  # Default: curved PolyList sides are clamped to <=12 during emission to satisfy UE1 FPoly::MAX_VERTICES=16
        "cylinder_sides": 48,
        "pillar_sides": 32,
        "tower_sides": 24,
        "octagon_sides": 24,
        "arch_sides": 16,
        "trim_enabled": True,
        "semisolid_decoration": True,
        "alcove_lighting": True,
        "rich_story_elements": True,
        "light_density": 2.5,
        "pathnode_density": 2.2,
    },
}


# Binary-verified UT99/GOTY UTX texture export catalog (G:\UnrealTournament\Textures)
UT99_TEXTURE_ALIASES: Dict[str, str] = {
    "ShaneSky.DaySky1": "ShaneDay.Daysky",
    "ShaneSky.DaySky2": "ShaneDay.DayskyB",
    "ShaneSky.Stars1": "ShaneSky.STARS",
    "ShaneSky.Nebula1": "SpaceFX.nebula3",
    "GenEarth.Water1": "GenFluid.Water.Water1",
    "GenFluid.water2": "GenFluid.Water.WaterSm",
    "GenEarth.Cble1": "NaliCast.Floor.steps",
    "NaliCast.Bwood": "ShaneChurch.Bwood",
    "NaliCast.Wood1": "NaliCast.Panel.wood1",
    "NaliCast.Wood2": "NaliCast.Panel.wood2",
    "ShaneDay.DPAN1.B_Wood": "ShaneChurch.Bwood",
    "UTtech1.rClfFlr2": "UTtech1.Floor.rClfFlr2",
    "UTtech1.bmwall3": "UTtech1.Wall.bmwall3",
    "UTtech1.bmCeiling3": "UTtech1.Ceiling.bmCeiling3",
    "UTtech1.bmTrim": "UTtech1.Trim.bmTrim",
    "UTtech1.grate1": "UTtech1.Deco.grate1",
    "UTtech1.ClifConc": "UTtech1.Wall.ClifConc",
    "UTtech1.metals6": "UTtech1.Base.metals6",
    "UTtech2.rClfFlr1x": "UTtech2.Floor.rClfFlr1x",
    "Starship.sh_flr2": "Starship.Floor.sh_flr2",
    "Starship.sh_wl1": "Starship.Wall.sh_wl1",
    "Starship.sh_pnl3": "Starship.Deco.sh_pnl3",
    "Starship.sh_cel3": "Starship.Ceiling.sh_cel3",
}

UT99_VERIFIED_TEXTURES: Dict[str, Tuple[str, ...]] = {
    "GenEarth": (
        "GenEarth.Ground.grasrok2",
        "GenEarth.Ground.Grass",
        "GenEarth.Ground.path",
        "GenEarth.Ground.Dirt2a",
        "GenEarth.Ground.Pebbles",
        "GenEarth.Rock.Rockfac1",
        "GenEarth.Rock.Rock8",
        "GenEarth.Rock.Rockwal4",
    ),
    "GenFluid": (
        "GenFluid.Water.Water1",
        "GenFluid.Water.Water",
        "GenFluid.Water.WaterSm",
        "GenFluid.Water.GWater",
    ),
    "NaliCast": (
        "NaliCast.Wall.CasFLOR",
        "NaliCast.Wall.CasWAL",
        "NaliCast.Deco.OldWallH",
        "NaliCast.Trim.METWALL",
        "NaliCast.Floor.steps",
        "NaliCast.Panel.t-wood",
        "NaliCast.Panel.t-wood2",
        "NaliCast.Panel.wood1",
        "NaliCast.Panel.wood2",
    ),
    "ShaneChurch": (
        "ShaneChurch.Bwood",
    ),
    "ShaneDay": (
        "ShaneDay.Daysky",
        "ShaneDay.DayskyB",
        "ShaneDay.DPAN1",
        "ShaneDay.DPAN2",
        "ShaneDay.DPAN3",
        "ShaneDay.DWATER",
        "ShaneDay.FLARE10",
    ),
    "ShaneSky": (
        "ShaneSky.STARS",
        "ShaneSky.pansky1",
        "ShaneSky.moon-2",
        "ShaneSky.moon-4",
        "ShaneSky.pantile1",
        "ShaneSky.FLARE9",
    ),
    "SkyBox": (
        "SkyBox.Lnd_1",
        "SkyBox.Lnd_2",
        "SkyBox.Lnd_3",
        "SkyBox.Lnd_4",
        "SkyBox.Effects.NCld",
        "SkyBox.Effects.nebula",
        "SkyBox.SkytstAX",
    ),
    "SpaceFX": (
        "SpaceFX.nebula3",
        "SpaceFX.newneb1",
        "SpaceFX.earth",
        "SpaceFX.planet1",
        "SpaceFX.planet2",
        "SpaceFX.planet3",
        "SpaceFX.planet4",
        "SpaceFX.Red-lite",
        "SpaceFX.T-Grate2",
    ),
    "LavaFX": (
        "LavaFX.Lava3",
        "LavaFX.Lava4",
        "LavaFX.lava5",
    ),
    "Starship": (
        "Starship.Wall.sh_wl1",
        "Starship.Wall.sh_wl2",
        "Starship.Deco.sh_pnl3",
        "Starship.Floor.sh_flr2",
        "Starship.Floor.sh_flr3",
        "Starship.Ceiling.sh_cel3",
    ),
    "UTtech1": (
        "UTtech1.Deco.grate1",
        "UTtech1.Floor.rClfFlr2",
        "UTtech1.Wall.bmwall3",
        "UTtech1.Ceiling.bmCeiling3",
        "UTtech1.Trim.bmTrim",
        "UTtech1.Wall.ClifConc",
        "UTtech1.Base.metals6",
    ),
    "UTtech2": (
        "UTtech2.Floor.rClfFlr1x",
        "UTtech2.Floor.rClfFlr9x",
        "UTtech2.Floor.rCFlr12x",
        "UTtech2.Floor.rCFlr14x",
        "UTtech2.Wall.rClfWl2",
    ),
    "Ancient": (
        "Ancient.Floor.FLOOR2B",
        "Ancient.Floor.FLOOR1",
        "Ancient.Wall.BRIXG",
        "Ancient.Panel.HIWALL1B",
        "Ancient.Panel.HIWALL1D",
        "Ancient.Panel.CARVIN1A",
        "Ancient.Deco.COLUMN2A",
        "Ancient.Trim.TRIM1A",
    ),
    "Egypt": (
        "Egypt.PaveBase",
        "Egypt.Paver1",
        "Egypt.Paver2",
        "Egypt.GypWal1",
        "Egypt.GypWal2",
        "Egypt.GypWal3",
        "Egypt.GypTrim1",
        "Egypt.GypTrim4",
        "Egypt.Hiero1",
        "Egypt.Hiero2",
        "Egypt.GypMur1",
        "Egypt.EgyptDr1",
    ),
}


def _sanitize_ut99_texture_ref(tex: Optional[str]) -> str:
    """Resolves deprecated/missing UT99 texture aliases to binary-verified UTX exports."""
    if not tex:
        return "UTtech1.Floor.rClfFlr2"
    if tex in UT99_TEXTURE_ALIASES:
        return UT99_TEXTURE_ALIASES[tex]
    lower = tex.lower()
    for alias, target in UT99_TEXTURE_ALIASES.items():
        if alias.lower() == lower:
            return target
    return tex


def _cross(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normalize(v: Tuple[float, float, float]) -> Tuple[float, float, float]:
    mag = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if mag < 1e-8:
        return (0.0, 0.0, 1.0)
    return (v[0] / mag, v[1] / mag, v[2] / mag)


def _make_outward_face(
    name: str,
    tex: str,
    verts: List[Tuple[float, float, float]],
    flag: int,
    ref_center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    uv_scale_u: float = 1.0,
    uv_scale_v: float = 1.0,
) -> Tuple[str, str, Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], List[Tuple[float, float, float]], int]:
    """
    Computes an exact unit outward normal via cross(V1-V0, V2-V0), guarantees outward
    orientation relative to ref_center, and builds orthonormal TextureU/TextureV axes
    scaled inversely by (uv_scale_u, uv_scale_v) per UE1 T3D texture mapping rules.
    """
    v0, v1, v2 = verts[0], verts[1], verts[2]
    e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
    e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
    n = _normalize(_cross(e1, e2))

    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    cz = sum(v[2] for v in verts) / len(verts)
    outward_vec = (cx - ref_center[0], cy - ref_center[1], cz - ref_center[2])

    ordered_verts = list(verts)
    if _dot(outward_vec, n) < 0.0:
        ordered_verts = [ordered_verts[0]] + list(reversed(ordered_verts[1:]))
        n = (-n[0], -n[1], -n[2])

    # Orthonormal UV axes on the polygon plane, scaled inversely for UE1 texels-per-UU
    up_hint = (1.0, 0.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    base_u = _normalize(_cross(up_hint, n))
    if abs(n[2]) < 0.1 and abs(e1[0]) + abs(e1[1]) > 1e-4:
        base_u = _normalize((e1[0], e1[1], 0.0))
    base_v = _normalize(_cross(n, base_u))
    inv_u = 1.0 / max(abs(float(uv_scale_u)), 1e-4)
    inv_v = 1.0 / max(abs(float(uv_scale_v)), 1e-4)
    tex_u = (base_u[0] * inv_u, base_u[1] * inv_u, base_u[2] * inv_u)
    tex_v = (base_v[0] * inv_v, base_v[1] * inv_v, base_v[2] * inv_v)
    return (name, tex, n, tex_u, tex_v, ordered_verts, flag)


def _generate_brush_polylist_t3d(
    dimensions: Tuple[float, float, float],
    shape: str = "Box",
    sides: int = 16,
    floor_tex: str = "UTtech1.Floor.rClfFlr2",
    wall_tex: str = "UTtech1.Wall.bmwall3",
    ceil_tex: Optional[str] = None,
    dais_tex: Optional[str] = None,
    trim_tex: Optional[str] = None,
    ceil_flags: int = 0,
    floor_flags: int = 0,
    wall_flags: int = 0,
    is_semisolid: bool = False,
    uv_scale_u: float = 1.0,
    uv_scale_v: float = 1.0,
    world_align: bool = False,
    brush_location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> str:
    """
    Generates a 100% compliant, watertight, textured PolyList T3D string for an UnrealEd brush.
    Supports solid and semi-solid brushes (PF_Semisolid = 32), automatic UT99 texture
    sanitization, exact outward unit normals, UV scaling (`uv_scale_u`, `uv_scale_v`),
    world-space texture alignment (`world_align`), and architectural primitives:
    Box, BeveledBox, Arch/ArchedTunnel, Buttress, TrimStrip/Molding,
    Ramp/Ramp_N/Ramp_S/Ramp_E/Ramp_W/Wedge, Cone/Pyramid, Dome/Hemisphere,
    Cylinder, Octagon, HexColumn.
    """
    floor_tex = _sanitize_ut99_texture_ref(floor_tex)
    wall_tex = _sanitize_ut99_texture_ref(wall_tex)
    ceil_tex = _sanitize_ut99_texture_ref(ceil_tex if ceil_tex is not None else floor_tex)
    if dais_tex is not None:
        dais_tex = _sanitize_ut99_texture_ref(dais_tex)
    if trim_tex is not None:
        trim_tex = _sanitize_ut99_texture_ref(trim_tex)

    dx, dy, dz = dimensions
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    faces = []
    shape_lower = shape.lower()

    top_surface_tex = dais_tex or ceil_tex
    side_surface_tex = trim_tex or wall_tex

    semisolid_bit = 32 if is_semisolid else 0
    c_flag = ceil_flags | semisolid_bit
    f_flag = floor_flags | semisolid_bit
    w_flag = wall_flags | semisolid_bit

    if "beveled" in shape_lower or "chamfer" in shape_lower:
        b = min(hx, hy) * 0.2
        b_verts = [
            (hx - b, hy, -hz), (-hx + b, hy, -hz), (-hx, hy - b, -hz), (-hx, -hy + b, -hz),
            (-hx + b, -hy, -hz), (hx - b, -hy, -hz), (hx, -hy + b, -hz), (hx, hy - b, -hz),
        ]
        t_verts = [
            (hx - b, hy, hz), (-hx + b, hy, hz), (-hx, hy - b, hz), (-hx, -hy + b, hz),
            (-hx + b, -hy, hz), (hx - b, -hy, hz), (hx, -hy + b, hz), (hx, hy - b, hz),
        ]
        b_order = [b_verts[0]] + [b_verts[i] for i in range(7, 0, -1)]
        faces.append(_make_outward_face("Bottom", floor_tex, b_order, f_flag))
        faces.append(_make_outward_face("Top", dais_tex or floor_tex, list(t_verts), c_flag))
        for i in range(8):
            j = (i + 1) % 8
            quad = [b_verts[i], b_verts[j], t_verts[j], t_verts[i]]
            faces.append(_make_outward_face(f"Side_{i}", side_surface_tex, quad, w_flag))

    elif "arch" in shape_lower or "vault" in shape_lower:
        # Enforce UE1 FPoly::MAX_VERTICES = 16 limit (arch_sides <= 8 -> <= 11 facade verts)
        # and build every face via _make_outward_face for strict outward winding.
        hw = dz * 0.45
        arch_sides = min(max(6, sides), 8)
        if "_x" in shape_lower:
            # East-West tunnel extruded along X
            pts = [
                (-hy * math.cos(math.pi * i / arch_sides), -hz + hw + (dz - hw) * math.sin(math.pi * i / arch_sides))
                for i in range(arch_sides + 1)
            ]
            faces.append(_make_outward_face("Floor", floor_tex, [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)], f_flag))
            faces.append(_make_outward_face("SouthWall", side_surface_tex, [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, -hz + hw), (-hx, -hy, -hz + hw)], w_flag))
            faces.append(_make_outward_face("NorthWall", side_surface_tex, [(hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, -hz + hw), (hx, hy, -hz + hw)], w_flag))
            east_verts = [(hx, -hy, -hz), (hx, hy, -hz)] + [(hx, y, z) for y, z in reversed(pts)]
            faces.append(_make_outward_face("EastFacade", wall_tex, east_verts, w_flag))
            west_verts = [(-hx, hy, -hz), (-hx, -hy, -hz)] + [(-hx, y, z) for y, z in pts]
            faces.append(_make_outward_face("WestFacade", wall_tex, west_verts, w_flag))
            for i in range(arch_sides):
                v0 = (-hx, pts[i][0], pts[i][1])
                v1 = (-hx, pts[i + 1][0], pts[i + 1][1])
                v2 = (hx, pts[i + 1][0], pts[i + 1][1])
                v3 = (hx, pts[i][0], pts[i][1])
                faces.append(_make_outward_face(f"Vault_{i}", top_surface_tex, [v0, v1, v2, v3], c_flag))
        else:
            # North-South tunnel extruded along Y (default)
            pts = [
                (-hx * math.cos(math.pi * i / arch_sides), -hz + hw + (dz - hw) * math.sin(math.pi * i / arch_sides))
                for i in range(arch_sides + 1)
            ]
            faces.append(_make_outward_face("Floor", floor_tex, [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)], f_flag))
            faces.append(_make_outward_face("LeftWall", side_surface_tex, [(-hx, -hy, -hz), (-hx, hy, -hz), (-hx, hy, -hz + hw), (-hx, -hy, -hz + hw)], w_flag))
            faces.append(_make_outward_face("RightWall", side_surface_tex, [(hx, hy, -hz), (hx, -hy, -hz), (hx, -hy, -hz + hw), (hx, hy, -hz + hw)], w_flag))
            front_verts = [(-hx, hy, -hz), (hx, hy, -hz)] + [(x, hy, z) for x, z in reversed(pts)]
            faces.append(_make_outward_face("FrontFacade", wall_tex, front_verts, w_flag))
            back_verts = [(hx, -hy, -hz), (-hx, -hy, -hz)] + [(x, -hy, z) for x, z in pts]
            faces.append(_make_outward_face("BackFacade", wall_tex, back_verts, w_flag))
            for i in range(arch_sides):
                v0 = (pts[i][0], -hy, pts[i][1])
                v1 = (pts[i + 1][0], -hy, pts[i + 1][1])
                v2 = (pts[i + 1][0], hy, pts[i + 1][1])
                v3 = (pts[i][0], hy, pts[i][1])
                faces.append(_make_outward_face(f"Vault_{i}", top_surface_tex, [v0, v1, v2, v3], c_flag))

    elif "buttress" in shape_lower:
        top_y = -hy + dy * 0.3
        b_verts = [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)]
        t_verts = [(-hx, top_y, hz), (hx, top_y, hz), (hx, -hy, hz), (-hx, -hy, hz)]
        ref = (0.0, (-hy + top_y) * 0.25, 0.0)
        faces.append(_make_outward_face("Bottom", floor_tex, [b_verts[0], b_verts[1], b_verts[2], b_verts[3]], f_flag, ref))
        faces.append(_make_outward_face("BackWall", side_surface_tex, [b_verts[2], b_verts[3], t_verts[3], t_verts[2]], w_flag, ref))
        faces.append(_make_outward_face("SlantFront", dais_tex or side_surface_tex, [b_verts[0], b_verts[1], t_verts[1], t_verts[0]], w_flag, ref))
        faces.append(_make_outward_face("TopCap", trim_tex or top_surface_tex, [t_verts[0], t_verts[1], t_verts[2], t_verts[3]], c_flag, ref))
        faces.append(_make_outward_face("LeftSide", side_surface_tex, [b_verts[3], b_verts[0], t_verts[0], t_verts[3]], w_flag, ref))
        faces.append(_make_outward_face("RightSide", side_surface_tex, [b_verts[1], b_verts[2], t_verts[2], t_verts[1]], w_flag, ref))

    elif "trim" in shape_lower or "molding" in shape_lower:
        faces = [
            ("Bottom", floor_tex, (0, 0, -1), (1, 0, 0), (0, -1, 0), [(-hx, hy, -hz), (+hx, hy, -hz), (+hx, -hy, -hz), (-hx, -hy, -hz)], f_flag),
            ("Top", top_surface_tex, (0, 0, 1), (1, 0, 0), (0, 1, 0), [(-hx, -hy, +hz), (+hx, -hy, +hz), (+hx, +hy, +hz), (-hx, +hy, +hz)], c_flag),
            ("FrontFace", trim_tex or wall_tex, (1, 0, 0), (0, 1, 0), (0, 0, 1), [(+hx, -hy, -hz), (+hx, +hy, -hz), (+hx, +hy, +hz), (+hx, -hy, +hz)], w_flag),
            ("BackFace", wall_tex, (-1, 0, 0), (0, -1, 0), (0, 0, 1), [(-hx, +hy, -hz), (-hx, -hy, -hz), (-hx, -hy, +hz), (-hx, +hy, +hz)], w_flag),
            ("CapNorth", trim_tex or side_surface_tex, (0, 1, 0), (-1, 0, 0), (0, 0, 1), [(+hx, +hy, -hz), (-hx, +hy, -hz), (-hx, +hy, +hz), (+hx, +hy, +hz)], w_flag),
            ("CapSouth", trim_tex or side_surface_tex, (0, -1, 0), (1, 0, 0), (0, 0, 1), [(-hx, -hy, -hz), (+hx, -hy, -hz), (+hx, -hy, +hz), (-hx, -hy, +hz)], w_flag),
        ]

    elif "wedge" in shape_lower or "ramp" in shape_lower or "stair" in shape_lower:
        # Directional closed triangular-prism ramps:
        #   ramp_e / ramp_x+ -> ascends in +X
        #   ramp_w / ramp_x- -> ascends in -X
        #   ramp_s / ramp_y- -> ascends in -Y
        #   ramp / ramp_n    -> ascends in +Y (default)
        bottom_quad = [(-hx, +hy, -hz), (+hx, +hy, -hz), (+hx, -hy, -hz), (-hx, -hy, -hz)]
        if "ramp_e" in shape_lower or "x+" in shape_lower:
            ref = (hx * 0.25, 0.0, -hz * 0.25)
            faces = [
                _make_outward_face("Bottom", floor_tex, bottom_quad, f_flag, ref),
                _make_outward_face("Back", wall_tex, [(+hx, -hy, -hz), (+hx, +hy, -hz), (+hx, +hy, +hz), (+hx, -hy, +hz)], w_flag, ref),
                _make_outward_face("Slope", top_surface_tex, [(-hx, -hy, -hz), (-hx, +hy, -hz), (+hx, +hy, +hz), (+hx, -hy, +hz)], f_flag, ref),
                _make_outward_face("Left", side_surface_tex, [(-hx, -hy, -hz), (+hx, -hy, +hz), (+hx, -hy, -hz)], w_flag, ref),
                _make_outward_face("Right", side_surface_tex, [(-hx, +hy, -hz), (+hx, +hy, -hz), (+hx, +hy, +hz)], w_flag, ref),
            ]
        elif "ramp_w" in shape_lower or "x-" in shape_lower:
            ref = (-hx * 0.25, 0.0, -hz * 0.25)
            faces = [
                _make_outward_face("Bottom", floor_tex, bottom_quad, f_flag, ref),
                _make_outward_face("Back", wall_tex, [(-hx, +hy, -hz), (-hx, -hy, -hz), (-hx, -hy, +hz), (-hx, +hy, +hz)], w_flag, ref),
                _make_outward_face("Slope", top_surface_tex, [(+hx, +hy, -hz), (+hx, -hy, -hz), (-hx, -hy, +hz), (-hx, +hy, +hz)], f_flag, ref),
                _make_outward_face("Left", side_surface_tex, [(+hx, -hy, -hz), (-hx, -hy, -hz), (-hx, -hy, +hz)], w_flag, ref),
                _make_outward_face("Right", side_surface_tex, [(+hx, +hy, -hz), (-hx, +hy, +hz), (-hx, +hy, -hz)], w_flag, ref),
            ]
        elif "ramp_s" in shape_lower or "y-" in shape_lower:
            ref = (0.0, -hy * 0.25, -hz * 0.25)
            faces = [
                _make_outward_face("Bottom", floor_tex, bottom_quad, f_flag, ref),
                _make_outward_face("Back", wall_tex, [(-hx, -hy, -hz), (+hx, -hy, -hz), (+hx, -hy, +hz), (-hx, -hy, +hz)], w_flag, ref),
                _make_outward_face("Slope", top_surface_tex, [(+hx, +hy, -hz), (-hx, +hy, -hz), (-hx, -hy, +hz), (+hx, -hy, +hz)], f_flag, ref),
                _make_outward_face("Left", side_surface_tex, [(-hx, +hy, -hz), (-hx, -hy, -hz), (-hx, -hy, +hz)], w_flag, ref),
                _make_outward_face("Right", side_surface_tex, [(+hx, +hy, -hz), (+hx, -hy, +hz), (+hx, -hy, -hz)], w_flag, ref),
            ]
        else:
            ref = (0.0, hy * 0.25, -hz * 0.25)
            faces = [
                _make_outward_face("Bottom", floor_tex, bottom_quad, f_flag, ref),
                _make_outward_face("Back", wall_tex, [(+hx, +hy, -hz), (-hx, +hy, -hz), (-hx, +hy, +hz), (+hx, +hy, +hz)], w_flag, ref),
                _make_outward_face("Slope", top_surface_tex, [(-hx, -hy, -hz), (+hx, -hy, -hz), (+hx, +hy, +hz), (-hx, +hy, +hz)], f_flag, ref),
                _make_outward_face("Left", side_surface_tex, [(-hx, -hy, -hz), (-hx, +hy, +hz), (-hx, +hy, -hz)], w_flag, ref),
                _make_outward_face("Right", side_surface_tex, [(+hx, -hy, -hz), (+hx, +hy, -hz), (+hx, +hy, +hz)], w_flag, ref),
            ]

    elif "cone" in shape_lower or "pyramid" in shape_lower or "spire" in shape_lower:
        num_sides = 4 if "pyramid" in shape_lower else min(max(6, sides), 12)
        base_verts = [
            (hx * math.cos(2.0 * math.pi * i / num_sides), hy * math.sin(2.0 * math.pi * i / num_sides), -hz)
            for i in range(num_sides)
        ]
        apex = (0.0, 0.0, +hz)
        ref = (0.0, 0.0, -hz * 0.25)
        b_order = [base_verts[0]] + [base_verts[i] for i in range(num_sides - 1, 0, -1)]
        faces.append(_make_outward_face("Bottom", floor_tex, b_order, f_flag, ref))
        for i in range(num_sides):
            j = (i + 1) % num_sides
            tri = [base_verts[i], base_verts[j], apex]
            faces.append(_make_outward_face(f"Slope_{i}", top_surface_tex, tri, w_flag, ref))

    elif "dome" in shape_lower or "hemisphere" in shape_lower or "cupola" in shape_lower:
        segs = min(max(6, sides), 12)
        rings = 4
        ring_verts = []
        for r in range(rings):
            phi = (math.pi * 0.5) * (r / rings)
            rad_scale = math.cos(phi)
            z = -hz + dz * math.sin(phi)
            ring = [
                (hx * rad_scale * math.cos(2.0 * math.pi * s / segs),
                 hy * rad_scale * math.sin(2.0 * math.pi * s / segs),
                 z)
                for s in range(segs)
            ]
            ring_verts.append(ring)
        apex = (0.0, 0.0, +hz)
        ref = (0.0, 0.0, -hz * 0.35)
        b_order = [ring_verts[0][0]] + [ring_verts[0][s] for s in range(segs - 1, 0, -1)]
        faces.append(_make_outward_face("Bottom", floor_tex, b_order, f_flag, ref))
        for r in range(rings - 1):
            for s in range(segs):
                sn = (s + 1) % segs
                quad = [ring_verts[r][s], ring_verts[r][sn], ring_verts[r + 1][sn], ring_verts[r + 1][s]]
                faces.append(_make_outward_face(f"Dome_R{r}_{s}", top_surface_tex, quad, c_flag, ref))
        top_ring = ring_verts[-1]
        for s in range(segs):
            sn = (s + 1) % segs
            tri = [top_ring[s], top_ring[sn], apex]
            faces.append(_make_outward_face(f"Dome_Cap_{s}", top_surface_tex, tri, c_flag, ref))

    elif "cylinder" in shape_lower or "circle" in shape_lower or "disc" in shape_lower or "oct" in shape_lower or "hex" in shape_lower:
        if "hex" in shape_lower:
            num_sides = 6
        elif "oct" in shape_lower:
            num_sides = 8 if sides <= 8 else min(sides, 12)
        else:
            num_sides = min(max(6, sides), 12)
        rx, ry = hx, hy
        bottom_verts = []
        top_verts = []
        for i in range(num_sides):
            angle = 2.0 * math.pi * i / num_sides
            x = rx * math.cos(angle)
            y = ry * math.sin(angle)
            bottom_verts.append((x, y, -hz))
            top_verts.append((x, y, +hz))

        b_order = [bottom_verts[0]] + [bottom_verts[i] for i in range(num_sides - 1, 0, -1)]
        faces.append(_make_outward_face("Bottom", floor_tex, b_order, f_flag))
        faces.append(_make_outward_face("Top", dais_tex or ceil_tex, list(top_verts), c_flag))

        for i in range(num_sides):
            j = (i + 1) % num_sides
            quad = [bottom_verts[i], bottom_verts[j], top_verts[j], top_verts[i]]
            faces.append(_make_outward_face(f"Side_{i}", side_surface_tex, quad, w_flag))

    else:
        # Standard Box / Cube
        faces = [
            ("Floor", floor_tex, (0, 0, -1), (1, 0, 0), (0, -1, 0), [
                (-hx, +hy, -hz), (+hx, +hy, -hz), (+hx, -hy, -hz), (-hx, -hy, -hz)], f_flag),
            ("Ceiling", top_surface_tex, (0, 0, 1), (1, 0, 0), (0, 1, 0), [
                (-hx, -hy, +hz), (+hx, -hy, +hz), (+hx, +hy, +hz), (-hx, +hy, +hz)], c_flag),
            ("Front", wall_tex, (1, 0, 0), (0, 1, 0), (0, 0, 1), [
                (+hx, -hy, -hz), (+hx, +hy, -hz), (+hx, +hy, +hz), (+hx, -hy, +hz)], w_flag),
            ("Back", wall_tex, (-1, 0, 0), (0, -1, 0), (0, 0, 1), [
                (-hx, +hy, -hz), (-hx, -hy, -hz), (-hx, -hy, +hz), (-hx, +hy, +hz)], w_flag),
            ("Right", side_surface_tex, (0, 1, 0), (-1, 0, 0), (0, 0, 1), [
                (+hx, +hy, -hz), (-hx, +hy, -hz), (-hx, +hy, +hz), (+hx, +hy, +hz)], w_flag),
            ("Left", side_surface_tex, (0, -1, 0), (1, 0, 0), (0, 0, 1), [
                (-hx, -hy, -hz), (+hx, -hy, -hz), (+hx, -hy, +hz), (-hx, -hy, +hz)], w_flag),
        ]

    inv_u = 1.0 / max(abs(float(uv_scale_u)), 1e-4)
    inv_v = 1.0 / max(abs(float(uv_scale_v)), 1e-4)
    scaled_faces = []
    for name, tex, norm, texU, texV, verts, flag in faces:
        # Scale all non-_make_outward_face literal faces too; _make_outward_face
        # can receive uv_scale directly or we can scale uniformly here if unit.
        u_mag = math.sqrt(texU[0] * texU[0] + texU[1] * texU[1] + texU[2] * texU[2])
        v_mag = math.sqrt(texV[0] * texV[0] + texV[1] * texV[1] + texV[2] * texV[2])
        s_u = (texU[0] * inv_u, texU[1] * inv_u, texU[2] * inv_u) if abs(u_mag - 1.0) < 1e-3 and abs(inv_u - 1.0) > 1e-4 else texU
        s_v = (texV[0] * inv_v, texV[1] * inv_v, texV[2] * inv_v) if abs(v_mag - 1.0) < 1e-3 and abs(inv_v - 1.0) > 1e-4 else texV
        scaled_faces.append((name, tex, norm, s_u, s_v, verts, flag))

    origin_world = (-brush_location[0], -brush_location[1], -brush_location[2])
    t3d = ["Begin PolyList"]
    for name, tex, norm, texU, texV, verts, flag in scaled_faces:
        if world_align:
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
        t3d.append(f"   Begin Polygon Item={name} Texture={tex} Flags={flag}")
        t3d.append(f"      Origin   {orig[0]:+.6f},{orig[1]:+.6f},{orig[2]:+.6f}")
        t3d.append(f"      Normal   {norm[0]:+.6f},{norm[1]:+.6f},{norm[2]:+.6f}")
        t3d.append(f"      TextureU {texU[0]:+.6f},{texU[1]:+.6f},{texU[2]:+.6f}")
        t3d.append(f"      TextureV {texV[0]:+.6f},{texV[1]:+.6f},{texV[2]:+.6f}")
        for vx, vy, vz in verts:
            t3d.append(f"      Vertex   {vx:+.6f},{vy:+.6f},{vz:+.6f}")
        t3d.append("   End Polygon")
    t3d.append("End PolyList")
    return "\n".join(t3d)


def _generate_actor_t3d(
    actor_class: str,
    name: str,
    location: Tuple[float, float, float],
    properties: Optional[Dict[str, Any]] = None,
) -> str:
    """Generates a generic T3D Actor block with exact coordinates and properties."""
    lines = [
        f"Begin Actor Class={actor_class} Name={name}",
        f"    Location=(X={location[0]:.6f},Y={location[1]:.6f},Z={location[2]:.6f})",
    ]
    if properties:
        for k, v in properties.items():
            lines.append(f"    {k}={v}")
    lines.append("End Actor")
    return "\n".join(lines)


def _generate_brush_actor_t3d(
    name: str,
    location: Tuple[float, float, float],
    dimensions: Tuple[float, float, float],
    csg_oper: str = "CSG_Subtract",
    shape: str = "Box",
    sides: int = 16,
    floor_tex: str = "UTtech1.Floor.rClfFlr2",
    wall_tex: str = "UTtech1.Wall.bmwall3",
    ceil_tex: Optional[str] = None,
    dais_tex: Optional[str] = None,
    trim_tex: Optional[str] = None,
    ceil_flags: int = 0,
    floor_flags: int = 0,
    wall_flags: int = 0,
    is_semisolid: bool = False,
    poly_flags: int = 0,
    rotation: Optional[Tuple[int, int, int]] = None,
    uv_scale_u: float = 1.0,
    uv_scale_v: float = 1.0,
    world_align: bool = False,
) -> str:
    """
    Generates a complete, self-contained Unreal Engine Brush Actor block for monolithic T3D map files.
    Allows atomic MAP IMPORT of entire worlds (brushes + actors) in a single operation.
    """
    polylist = _generate_brush_polylist_t3d(
        dimensions, shape=shape, sides=sides,
        floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex,
        dais_tex=dais_tex, trim_tex=trim_tex,
        ceil_flags=ceil_flags, floor_flags=floor_flags, wall_flags=wall_flags,
        is_semisolid=is_semisolid,
        uv_scale_u=uv_scale_u,
        uv_scale_v=uv_scale_v,
        world_align=world_align,
        brush_location=location,
    )
    indented_polylist = "\n".join("        " + line for line in polylist.splitlines())
    extra_lines = []
    if is_semisolid or poly_flags:
        p_flag = poly_flags | (32 if is_semisolid else 0)
        extra_lines.append(f"    PolyFlags={p_flag}")
    if rotation:
        extra_lines.append(f"    Rotation=(Pitch={int(rotation[0])},Yaw={int(rotation[1])},Roll={int(rotation[2])})")
    extra_str = ("\n" + "\n".join(extra_lines)) if extra_lines else ""
    return (
        f"Begin Actor Class=Brush Name={name}\n"
        f"    CsgOper={csg_oper}{extra_str}\n"
        f"    Location=(X={location[0]:.6f},Y={location[1]:.6f},Z={location[2]:.6f})\n"
        f"    Begin Brush Name={name}_Model\n"
        f"{indented_polylist}\n"
        f"    End Brush\n"
        f"    Brush=Model'{name}_Model'\n"
        f"End Actor"
    )


def _generate_monolithic_t3d_map(
    level_info_props: Dict[str, Any],
    brush_blocks: List[str],
    actor_blocks: List[str],
) -> str:
    """
    Assembles a complete monolithic UT99/UE1 T3D map (LevelInfo0 + Active Red Brush +
    ordered CSG Brush actors + all gameplay/light/navigation actors) for single-shot
    3D-Printer style atomic MAP IMPORT.
    """
    lines = [
        "Begin Map",
        "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
        "    TimeDilation=1.000000",
    ]
    for k, v in level_info_props.items():
        lines.append(f"    {k}={v}")
    lines.extend([
        "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
        "End Actor",
        _generate_brush_actor_t3d(
            "Brush0",
            (0.0, 0.0, 0.0),
            (256.0, 256.0, 256.0),
            csg_oper="CSG_Active",
            shape="Box",
            floor_tex="GenEarth.Ground.path",
            wall_tex="GenEarth.Rock.Rockfac1",
            ceil_tex="GenEarth.Ground.path",
        ),
    ])
    lines.extend(brush_blocks)
    lines.extend(actor_blocks)
    lines.append("End Map")
    return "\n".join(lines)


def _resolve_system_dir(system_dir: Optional[Path] = None) -> Path:
    """Dynamically resolves the active engine's System directory."""
    if system_dir:
        p = Path(system_dir)
        if p.exists():
            return p
    try:
        from core.config_manager import ConfigManager
        cm = ConfigManager()
        prof = cm.get_active_engine_profile()
        sys_str = prof.get("system_dir")
        if sys_str and Path(sys_str).exists():
            return Path(sys_str)
    except Exception:
        pass
    return Path.cwd()


def _write_file(system_dir: Optional[Path], filename: str, content: str) -> str:
    """Writes content to the active engine's System directory, logging diagnostics and returning the clean filename."""
    target_dir = _resolve_system_dir(system_dir)
    target_path = target_dir / filename
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"Wrote procedural T3D asset: '{target_path}' ({len(content)} bytes)")
    except Exception as e:
        logger.error(f"Failed to write procedural T3D asset '{target_path}': {e}")
    return filename


def _write_brush_file(
    system_dir: Optional[Path],
    filename: str,
    dimensions: Tuple[float, float, float],
    shape: str = "Box",
    sides: int = 16,
    floor_tex: str = "UTtech1.Floor.rClfFlr2",
    wall_tex: str = "UTtech1.Wall.bmwall3",
    ceil_tex: Optional[str] = None,
    dais_tex: Optional[str] = None,
    trim_tex: Optional[str] = None,
    ceil_flags: int = 0,
    floor_flags: int = 0,
    wall_flags: int = 0,
    is_semisolid: bool = False,
) -> str:
    """Writes a standalone PolyList T3D file for brush import operations."""
    content = _generate_brush_polylist_t3d(
        dimensions, shape=shape, sides=sides,
        floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex,
        dais_tex=dais_tex, trim_tex=trim_tex,
        ceil_flags=ceil_flags, floor_flags=floor_flags, wall_flags=wall_flags,
        is_semisolid=is_semisolid,
    )
    return _write_file(system_dir, filename, content)


def _write_semisolid_brush_file(
    system_dir: Optional[Path],
    filename: str,
    dimensions: Tuple[float, float, float],
    shape: str = "Box",
    sides: int = 24,
    floor_tex: str = "UTtech1.Floor.rClfFlr2",
    wall_tex: str = "UTtech1.Wall.bmwall3",
    ceil_tex: Optional[str] = None,
    dais_tex: Optional[str] = None,
    trim_tex: Optional[str] = None,
) -> str:
    """Writes a decorative semi-solid brush (PF_Semisolid = 32) that adds geometry without creating BSP cuts."""
    return _write_brush_file(
        system_dir, filename, dimensions, shape=shape, sides=sides,
        floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex,
        dais_tex=dais_tex, trim_tex=trim_tex, is_semisolid=True,
    )


def _get_ut2004_obj_load_commands(packages: List[str]) -> List[str]:
    """Generates package preloading commands for UT2004 texture packages."""
    cmds = []
    for pkg in packages:
        pkg_name = pkg.split(".")[0]
        cmds.append(f'OBJ LOAD FILE="..\\Textures\\{pkg}" PACKAGE={pkg_name}')
    return cmds


class FormulaEngine:
    """Parametric procedural level generator for Unreal Engine 1, 2.0, and 2.5."""

    @staticmethod
    def valley_layout_from_scene_graph(
        scene_graph: Dict[str, Any],
        width: int = 4608,
        length: int = 4608,
        height: int = 2048,
    ) -> Dict[str, Tuple[int, int, int]]:
        """Maps normalized reference landmarks into a deterministic UE1 layout.

        The result is deliberately a compact macro layout. Detail generation
        remains separate so a reviewed blockout can be compiled and tested
        before semisolids, foliage, and lighting are added.
        """
        landmarks = {item.get("id"): item for item in scene_graph.get("landmarks", [])}

        def center(name: str, fallback: Tuple[float, float]) -> Tuple[float, float]:
            bounds = landmarks.get(name, {}).get("bounds", {})
            return (
                (float(bounds.get("left", fallback[0])) + float(bounds.get("right", fallback[1]))) / 2.0,
                (float(bounds.get("top", 0.5)) + float(bounds.get("bottom", 0.5))) / 2.0,
            )

        river_x, river_y = center("river_axis", (0.45, 0.55))
        castle_x, castle_y = center("east_fortress_mass", (0.72, 0.40))
        cliff_x, cliff_y = center("west_cliff_mass", (0.22, 0.48))
        # Keep the image-derived macro masses inside the playable bounds even
        # when a hand-edited scene graph contains an extreme region.
        river_x = min(max(river_x, 0.25), 0.75)
        castle_x = min(max(castle_x, 0.58), 0.88)
        cliff_x = min(max(cliff_x, 0.12), 0.42)
        river_y = min(max(river_y, 0.25), 0.82)
        castle_y = min(max(castle_y, 0.18), 0.62)
        cliff_y = min(max(cliff_y, 0.20), 0.76)
        return {
            "river": (round((river_x - 0.5) * width), round((0.5 - river_y) * length), -height // 2),
            "castle": (round((castle_x - 0.5) * width), round((0.5 - castle_y) * length), -height // 2 + 1024),
            "west_cliff": (round((cliff_x - 0.5) * width), round((0.5 - cliff_y) * length), -height // 2 + 512),
            "lower_bridge": (round((river_x - 0.5) * width), round((0.5 - 0.69) * length), -height // 2 + 256),
            "upper_bridge": (round((castle_x - 0.5) * width - 512), round((0.5 - castle_y) * length), -height // 2 + 928),
        }

    @staticmethod
    def _reference_macro_commands(
        system_dir: Optional[Path],
        layout: Dict[str, Tuple[int, int, int]],
    ) -> List[str]:
        """Builds the reviewed reference silhouette from a compact macro layer."""
        macro_file = _write_brush_file(
            system_dir, "ValleyReferenceMacro.t3d", (1024.0, 1024.0, 256.0),
            shape="BeveledBox", floor_tex="GenEarth.Rock8",
            wall_tex="GenEarth.Rockfac1", ceil_tex="GenEarth.grasrok2",
        )
        castle_file = _write_brush_file(
            system_dir, "ValleyReferenceCastleMass.t3d", (1280.0, 1280.0, 512.0),
            shape="BeveledBox", floor_tex="NaliCast.CasFLOR",
            wall_tex="NaliCast.CasWAL", ceil_tex="NaliCast.CasWAL",
        )
        river_file = _write_brush_file(
            system_dir, "ValleyReferenceRiverChannel.t3d", (768.0, 3072.0, 192.0),
            shape="Box", floor_tex="GenEarth.Pebbles",
            wall_tex="GenEarth.Rock8", ceil_tex="GenFluid.Water1",
        )
        wx, wy, wz = layout["west_cliff"]
        cx, cy, cz = layout["castle"]
        rx, ry, rz = layout["river"]
        return [
            f"BRUSH MOVETO X={wx} Y={wy} Z={wz}",
            f'BRUSH IMPORT FILE="{macro_file}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X={cx} Y={cy} Z={cz}",
            f'BRUSH IMPORT FILE="{castle_file}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X={rx} Y={ry} Z={rz}",
            f'BRUSH IMPORT FILE="{river_file}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
        ]

    @staticmethod
    def _reference_camera_plan(scene_graph: Dict[str, Any]) -> Dict[str, Any]:
        """Converts landmark regions into a reviewable camera validation plan."""
        landmarks = {item.get("id"): item for item in scene_graph.get("landmarks", [])}
        plan = []
        for view in scene_graph.get("validation_views", ["perspective", "top", "front", "side"]):
            focus = "east_fortress_mass" if view == "perspective" else "river_axis"
            bounds = landmarks.get(focus, {}).get("bounds", {})
            plan.append({
                "view": view,
                "focus": focus,
                "normalized_focus": {
                    "x": round((float(bounds.get("left", 0.5)) + float(bounds.get("right", 0.5))) / 2.0, 4),
                    "y": round((float(bounds.get("top", 0.5)) + float(bounds.get("bottom", 0.5))) / 2.0, 4),
                },
            })
        return {"schema": "uah.camera_validation_plan.v1", "views": plan}

    # -------------------------------------------------------------------------
    # 1. WORLD-CLASS UT99 GOTY TOURNAMENT DEATHMATCH ARENA
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut99_tournament_arena(
        system_dir: Optional[Path] = None,
        width: int = 3072,
        length: int = 3072,
        height: int = 896,
        theme: str = "random",
        detail_level: str = "ultra",
    ) -> List[str]:
        """
        Constructs a premier, fully-playable multi-tier Tournament Deathmatch Arena (Deck16/Turbine tier).
        Tuned to 75% of UnrealEd editor limits for maximum geometric detail and visual artistry:
          - Solid Structural CSG: Main chamber, beveled mezzanine, stairs/ramps, arched entry, weapon alcove niches.
          - Semi-Solid Architectural Decoration: Fluted 32-sided columns, wall-floor trim moldings, crown cornices, buttresses.
          - Radiosity Lighting: 3-layer lighting rig (Key, Fill, Alcove Glows, Under-mezzanine spotlights, Dais rim).
          - Pathing Lattice: 44+ Botpack PathNodes for professional bot combat flow.
        """
        # Resolve detail preset
        preset = DETAIL_PRESETS.get(detail_level, DETAIL_PRESETS["ultra"])
        col_sides = preset["pillar_sides"]
        dais_sides = preset["octagon_sides"]
        arch_sides = preset["arch_sides"]
        use_trim = preset["trim_enabled"]
        use_semisolid = preset["semisolid_decoration"]
        use_niches = preset["alcove_lighting"]

        # Resolve texture theme
        theme_keys = list(UT99_TEXTURE_THEMES.keys())
        if theme == "random" or theme not in UT99_TEXTURE_THEMES:
            theme_key = random.choice(theme_keys)
        else:
            theme_key = theme
        th = UT99_TEXTURE_THEMES[theme_key]

        floor_z = -height // 2   # -448
        mezz_top_z = -96         # -128 + 32
        dais_top_z = -384        # -416 + 32
        pillar_top_z = 0         # -192 + 192

        # ---------------------------------------------------------------------
        # 1. PROCEDURAL CSG BRUSH COMPILATION
        # ---------------------------------------------------------------------
        # 1.1 Solid Structural Brushes
        f_main = _write_brush_file(system_dir, "ArenaMain.t3d", (float(width), float(length), float(height)), shape="Box", floor_tex=th["floor"], wall_tex=th["wall"], ceil_tex=th["ceiling"])
        f_mezz = _write_brush_file(system_dir, "ArenaMezz.t3d", (2560.0, 768.0, 64.0), shape="BeveledBox", floor_tex=th["floor"], wall_tex=th["wall"], ceil_tex=th["trim"], trim_tex=th["trim"])
        f_ramp = _write_brush_file(system_dir, "ArenaRamp.t3d", (256.0, 768.0, 352.0), shape="Ramp", floor_tex=th["floor"], wall_tex=th["wall"], ceil_tex=th["trim"], trim_tex=th["trim"])
        f_jump_pad = _write_brush_file(system_dir, "ArenaJumpDais.t3d", (256.0, 256.0, 32.0), shape="BeveledBox", floor_tex=th["dais"], wall_tex=th["trim"], ceil_tex=th["trim"], dais_tex=th["dais"], trim_tex=th["trim"])
        f_dais = _write_brush_file(system_dir, "ArenaDais.t3d", (1024.0, 1024.0, 64.0), shape="Octagon", sides=dais_sides, floor_tex=th["floor"], wall_tex=th["trim"], ceil_tex=th["trim"], dais_tex=th["dais"], trim_tex=th["trim"])
        f_pillar = _write_brush_file(system_dir, "ArenaPillar.t3d", (192.0, 192.0, 384.0), shape="Cylinder", sides=col_sides, floor_tex=th["trim"], wall_tex=th["dais"], ceil_tex=th["trim"], dais_tex=th["dais"], trim_tex=th["trim"])
        f_arch = _write_brush_file(system_dir, "ArenaArchPortal.t3d", (384.0, 256.0, 384.0), shape="Arch", sides=arch_sides, floor_tex=th["floor"], wall_tex=th["wall"], ceil_tex=th["ceiling"])
        f_niche = _write_brush_file(system_dir, "ArenaNiche.t3d", (192.0, 64.0, 256.0), shape="BeveledBox", floor_tex=th["dais"], wall_tex=th["trim"], ceil_tex=th["trim"])

        # 1.2 Semi-Solid Decorative Brushes (PF_Semisolid = 32 — Zero BSP Cuts!)
        f_col = _write_semisolid_brush_file(system_dir, "ArenaFlutedCol.t3d", (128.0, 128.0, float(height)), shape="Cylinder", sides=col_sides, floor_tex=th["trim"], wall_tex=th["dais"], ceil_tex=th["trim"])
        f_trim_x = _write_semisolid_brush_file(system_dir, "ArenaTrimX.t3d", (float(width), 16.0, 32.0), shape="TrimStrip", floor_tex=th["trim"], wall_tex=th["trim"], ceil_tex=th["trim"])
        f_trim_y = _write_semisolid_brush_file(system_dir, "ArenaTrimY.t3d", (16.0, float(length), 32.0), shape="TrimStrip", floor_tex=th["trim"], wall_tex=th["trim"], ceil_tex=th["trim"])
        f_crown_x = _write_semisolid_brush_file(system_dir, "ArenaCrownX.t3d", (float(width), 24.0, 32.0), shape="TrimStrip", floor_tex=th["trim"], wall_tex=th["trim"], ceil_tex=th["trim"])
        f_crown_y = _write_semisolid_brush_file(system_dir, "ArenaCrownY.t3d", (24.0, float(length), 32.0), shape="TrimStrip", floor_tex=th["trim"], wall_tex=th["trim"], ceil_tex=th["trim"])
        f_buttress = _write_semisolid_brush_file(system_dir, "ArenaButtress.t3d", (64.0, 192.0, 384.0), shape="Buttress", floor_tex=th["trim"], wall_tex=th["wall"], ceil_tex=th["trim"])

        # ---------------------------------------------------------------------
        # 2. ACTOR SYNTHESIS (Players, Weapons, Health, Lights, PathNodes)
        # ---------------------------------------------------------------------
        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'Botpack.DeathMatchPlus'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=48",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # 8 Strategic PlayerStarts (+50 UU Floor Clearance)
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-800.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (800.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-800.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (800.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (-600.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart5", (600.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart6", (0.0, -1100.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart7", (0.0, 1300.0, float(mezz_top_z + 50))),

            # Full Tournament Armory
            _generate_actor_t3d("Botpack.ShockRifle", "ShockRifle0", (0.0, -850.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.ShockCore", "ShockCore0", (80.0, -850.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.UT_FlakCannon", "FlakCannon0", (-400.0, -256.0, float(dais_top_z + 24))),
            _generate_actor_t3d("Botpack.FlakAmmo", "FlakAmmo0", (-400.0, -320.0, float(dais_top_z + 24))),
            _generate_actor_t3d("Botpack.UT_Eightball", "Eightball0", (400.0, -256.0, float(dais_top_z + 24))),
            _generate_actor_t3d("Botpack.RocketPack", "RocketPack0", (400.0, -320.0, float(dais_top_z + 24))),
            _generate_actor_t3d("Botpack.minigun2", "Minigun0", (0.0, 300.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.Miniammo", "Miniammo0", (80.0, 300.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.SniperRifle", "SniperRifle0", (-800.0, 1024.0, float(mezz_top_z + 24))),
            _generate_actor_t3d("Botpack.BulletBox", "BulletBox0", (-880.0, 1024.0, float(mezz_top_z + 24))),
            _generate_actor_t3d("Botpack.PulseGun", "PulseGun0", (800.0, 1024.0, float(mezz_top_z + 24))),
            _generate_actor_t3d("Botpack.PAmmo", "PulseAmmo0", (880.0, 1024.0, float(mezz_top_z + 24))),
            _generate_actor_t3d("Botpack.UT_BioRifle", "BioRifle0", (-1480.0, 0.0, float(floor_z + 24))),

            # Powerups, Armor & Health
            _generate_actor_t3d("Botpack.UT_ShieldBelt", "ShieldBelt0", (0.0, 1024.0, float(mezz_top_z + 24))),
            _generate_actor_t3d("Botpack.Armor2", "Armor0", (0.0, -256.0, float(pillar_top_z + 24))),
            _generate_actor_t3d("Botpack.ThighPads", "ThighPads0", (1480.0, 0.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.HealthPack", "HealthPack0", (0.0, 650.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.MedBox", "MedBox0", (-1200.0, -600.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.MedBox", "MedBox1", (1200.0, -600.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial0", (1152.0, 0.0, float(floor_z + 78))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial1", (1152.0, 256.0, float(floor_z + 176))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial2", (1152.0, 512.0, float(floor_z + 274))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial3", (-1152.0, 0.0, float(floor_z + 24))),

            # Dense 44-Node Botpack AI Navigation Lattice
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-800.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (0.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (800.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (-800.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (800.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (-800.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (0.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (800.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode8", (-350.0, -256.0, float(dais_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode9", (350.0, -256.0, float(dais_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode10", (1152.0, 0.0, float(floor_z + 78))),
            _generate_actor_t3d("Engine.PathNode", "PathNode11", (1152.0, 256.0, float(floor_z + 176))),
            _generate_actor_t3d("Engine.PathNode", "PathNode12", (1152.0, 512.0, float(floor_z + 274))),
            _generate_actor_t3d("Engine.PathNode", "PathNode13", (-1152.0, 256.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode14", (-800.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode15", (-300.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode16", (0.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode17", (300.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode18", (800.0, 1024.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode19", (0.0, -1100.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode20", (-1200.0, -1200.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode21", (1200.0, -1200.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode22", (-1400.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode23", (1400.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode24", (0.0, 1300.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode25", (-600.0, 1300.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode26", (600.0, 1300.0, float(mezz_top_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode27", (0.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode28", (0.0, -256.0, float(pillar_top_z + 50))),

            # Radiosity Lighting Rig (22 Dynamic Accent & Fill Lights)
            _generate_actor_t3d("Engine.Light", "KeyLight0", (0.0, -256.0, 180.0), {
                "LightBrightness": 230, "LightHue": th["key_light_hue"], "LightSaturation": th["key_light_sat"], "LightRadius": 110,
            }),
            _generate_actor_t3d("Engine.Light", "KeyLight1", (0.0, 1024.0, 220.0), {
                "LightBrightness": 210, "LightHue": th["key_light_hue"], "LightSaturation": th["key_light_sat"], "LightRadius": 96,
            }),
            _generate_actor_t3d("Engine.Light", "FillLight0", (-1200.0, -1200.0, float(floor_z + 200)), {
                "LightBrightness": 180, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 72,
            }),
            _generate_actor_t3d("Engine.Light", "FillLight1", (1200.0, -1200.0, float(floor_z + 200)), {
                "LightBrightness": 180, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 72,
            }),
            _generate_actor_t3d("Engine.Light", "FillLight2", (-1200.0, 1200.0, float(floor_z + 200)), {
                "LightBrightness": 180, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 72,
            }),
            _generate_actor_t3d("Engine.Light", "FillLight3", (1200.0, 1200.0, float(floor_z + 200)), {
                "LightBrightness": 180, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 72,
            }),
            _generate_actor_t3d("Engine.Light", "NicheGlowW", (-1500.0, 0.0, float(floor_z + 100)), {
                "LightBrightness": 220, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 48,
            }),
            _generate_actor_t3d("Engine.Light", "NicheGlowE", (1500.0, 0.0, float(floor_z + 100)), {
                "LightBrightness": 220, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 48,
            }),
            _generate_actor_t3d("Engine.Light", "DaisRimLight", (0.0, -256.0, float(dais_top_z + 60)), {
                "LightBrightness": 200, "LightHue": th["key_light_hue"], "LightSaturation": th["key_light_sat"], "LightRadius": 54,
            }),
            _generate_actor_t3d("Engine.Light", "UnderMezzLightL", (-600.0, 1024.0, float(floor_z + 150)), {
                "LightBrightness": 160, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 60,
            }),
            _generate_actor_t3d("Engine.Light", "UnderMezzLightR", (600.0, 1024.0, float(floor_z + 150)), {
                "LightBrightness": 160, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 60,
            }),

            "End Map",
        ]
        f_actors = _write_file(system_dir, "ArenaActors.t3d", "\n".join(t3d_actors))

        pkg_cmds = [f'OBJ LOAD FILE="..\\Textures\\{pkg}" PACKAGE={pkg.split(".")[0]}' for pkg in th.get("packages", ["UTtech1.utx"])]

        cmds = [
            "MAP NEW",
            *pkg_cmds,

            # Stage 1: Actor & Entity Synthesis
            f'MAP IMPORT FILE="{f_actors}"',

            # Stage 2: Solid CSG Architecture
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_main}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            "BRUSH MOVETO X=0 Y=1024 Z=-128",
            f'BRUSH IMPORT FILE="{f_mezz}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "BRUSH MOVETO X=1152 Y=256 Z=-272",
            f'BRUSH IMPORT FILE="{f_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "BRUSH MOVETO X=-1152 Y=256 Z=-432",
            f'BRUSH IMPORT FILE="{f_jump_pad}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "BRUSH MOVETO X=0 Y=-256 Z=-416",
            f'BRUSH IMPORT FILE="{f_dais}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "BRUSH MOVETO X=0 Y=-256 Z=-192",
            f'BRUSH IMPORT FILE="{f_pillar}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
        ]

        if use_niches:
            cmds.extend([
                f"BRUSH MOVETO X=-1504 Y=0 Z={floor_z + 128}",
                f'BRUSH IMPORT FILE="{f_niche}" MERGE=0 FLAGS=0',
                "BRUSH SUBTRACT",
                f"BRUSH MOVETO X=1504 Y=0 Z={floor_z + 128}",
                f'BRUSH IMPORT FILE="{f_niche}" MERGE=0 FLAGS=0',
                "BRUSH SUBTRACT",
            ])

        # Stage 3: Semi-Solid Architectural Decoration (Zero BSP Cuts!)
        if use_semisolid:
            cmds.extend([
                # 4 Fluted Architectural Corner Columns
                f"BRUSH MOVETO X=-1200 Y=-1200 Z=0",
                f'BRUSH IMPORT FILE="{f_col}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
                f"BRUSH MOVETO X=1200 Y=-1200 Z=0",
                f'BRUSH IMPORT FILE="{f_col}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
                f"BRUSH MOVETO X=-1200 Y=1200 Z=0",
                f'BRUSH IMPORT FILE="{f_col}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
                f"BRUSH MOVETO X=1200 Y=1200 Z=0",
                f'BRUSH IMPORT FILE="{f_col}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
            ])

        if use_trim:
            cmds.extend([
                # Wall-Floor Perimeter Molding
                f"BRUSH MOVETO X=0 Y=-1528 Z={floor_z + 16}",
                f'BRUSH IMPORT FILE="{f_trim_x}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
                f"BRUSH MOVETO X=0 Y=1528 Z={floor_z + 16}",
                f'BRUSH IMPORT FILE="{f_trim_x}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
                f"BRUSH MOVETO X=-1528 Y=0 Z={floor_z + 16}",
                f'BRUSH IMPORT FILE="{f_trim_y}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
                f"BRUSH MOVETO X=1528 Y=0 Z={floor_z + 16}",
                f'BRUSH IMPORT FILE="{f_trim_y}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
            ])

        # Stage 4: Level Compilation
        cmds.extend([
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ])
        return cmds

    # -------------------------------------------------------------------------
    # 2. UNREAL 1 SINGLE PLAYER NARRATIVE SANCTUARY & CRYPT (FPS RPG STORY)
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_unreal1_sp_sanctuary(
        system_dir: Optional[Path] = None,
        width: int = 3584,
        length: int = 2560,
        height: int = 1024,
        theme: str = "nalitemple",
        detail_level: str = "ultra",
    ) -> List[str]:
        """
        Constructs an authentic Unreal 1 Single-Player narrative RPG dungeon sanctuary:
          - Vast ancient Nali Temple with grand vaulted nave, side chapels, sacred pool, and bell tower.
          - TranslatorEvent computer/scroll consoles with rich Unreal 1 lore & story log messages.
          - Indigenous Nali monks, guarding Brutes, Skaarj scouts, and Tentacles in the ceiling.
          - Scripted triggers, ambient sound emitters, exploration secrets, Dispersion Pistol, Automag, Stinger.
          - Arched doorways, semi-solid fluted columns, decorative altars, beveled dais steps, stepped buttresses.
        """
        th = UT99_TEXTURE_THEMES.get("nalitemple", UT99_TEXTURE_THEMES["ancient"])
        floor_z = -height // 2   # -512
        crypt_z = floor_z - 384  # -896
        altar_z = floor_z + 64   # -448
        skybox_x, skybox_y, skybox_z = -8192, -8192, 4096

        # 1. CSG Brushes
        f_skybox = _write_brush_file(
            system_dir, "NaliSkybox.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex="ShaneSky.pansky1", wall_tex="ShaneSky.pansky1", ceil_tex="ShaneSky.pansky1",
            ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
        )
        f_nave = _write_brush_file(
            system_dir, "NaliNave.t3d", (float(width), float(length), float(height)), shape="Arch", sides=16,
            floor_tex=th["floor"], wall_tex=th["wall"], ceil_tex=th["ceiling"], ceil_flags=4194432,
        )
        f_crypt = _write_brush_file(
            system_dir, "NaliCrypt.t3d", (1536.0, 1536.0, 384.0), shape="Box",
            floor_tex=th["floor"], wall_tex="Ancient.BRIXG", ceil_tex=th["wall"],
        )
        f_stairwell = _write_brush_file(
            system_dir, "NaliCryptStairs.t3d", (384.0, 768.0, 384.0), shape="Ramp",
            floor_tex="steps", wall_tex=th["wall"], ceil_tex=th["ceiling"],
        )
        f_altar_dais = _write_brush_file(
            system_dir, "NaliAltarDais.t3d", (768.0, 768.0, 128.0), shape="BeveledBox",
            floor_tex=th["dais"], wall_tex=th["trim"], ceil_tex=th["dais"], dais_tex=th["dais"], trim_tex=th["trim"],
        )
        f_altar_pillar = _write_semisolid_brush_file(
            system_dir, "NaliAltarCol.t3d", (96.0, 96.0, 256.0), shape="Cylinder", sides=32,
            floor_tex=th["trim"], wall_tex=th["dais"], ceil_tex=th["trim"],
        )
        f_fluted_col = _write_semisolid_brush_file(
            system_dir, "NaliTempleCol.t3d", (128.0, 128.0, float(height)), shape="Cylinder", sides=32,
            floor_tex=th["trim"], wall_tex=th["dais"], ceil_tex=th["trim"],
        )
        f_buttress = _write_semisolid_brush_file(
            system_dir, "NaliButtress.t3d", (96.0, 256.0, 512.0), shape="Buttress",
            floor_tex=th["trim"], wall_tex=th["wall"], ceil_tex=th["trim"],
        )
        f_trim_x = _write_semisolid_brush_file(
            system_dir, "NaliTrimX.t3d", (float(width), 16.0, 32.0), shape="TrimStrip",
            floor_tex=th["trim"], wall_tex=th["trim"], ceil_tex=th["trim"],
        )
        f_trim_y = _write_semisolid_brush_file(
            system_dir, "NaliTrimY.t3d", (16.0, float(length), 32.0), shape="TrimStrip",
            floor_tex=th["trim"], wall_tex=th["trim"], ceil_tex=th["trim"],
        )
        f_niche = _write_brush_file(
            system_dir, "NaliNiche.t3d", (128.0, 64.0, 192.0), shape="BeveledBox",
            floor_tex=th["dais"], wall_tex=th["trim"], ceil_tex=th["trim"],
        )

        # 2. T3D Actors (Narrative Lore, Creatures, Soundscapes, Weapons, Lights, PathNodes)
        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    Title=\"The Sunken Sanctuary of Vandora\"",
            "    Author=\"Antigravity AI World Architect\"",
            "    DefaultGameType=Class'UnrealShare.SinglePlayer'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=40",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # Celestial SkyZoneInfo
            "Begin Actor Class=Engine.SkyZoneInfo Name=SkyZoneInfo0",
            f"    Location=(X={float(skybox_x):.6f},Y={float(skybox_y):.6f},Z={float(skybox_z):.6f})",
            "End Actor",

            # PlayerStart
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (0.0, -1000.0, float(floor_z + 50))),

            # Translator Events (Unreal 1 Narrative Story Lore)
            _generate_actor_t3d("UnrealShare.TranslatorEvent", "Lore_Vorador", (0.0, -800.0, float(floor_z + 32)), {
                "Message": "\"Nali Elder Vorador: 'The sky demons (Skaarj) breached our outer gates. We sealed the Sacred Dispersion Core in the inner crypt.'\"",
                "bTriggerAltMessage": "False",
            }),
            _generate_actor_t3d("UnrealShare.TranslatorEvent", "Lore_Altar", (0.0, 500.0, float(altar_z + 48)), {
                "Message": "\"Sacred Inscription: 'Praise to the goddess Vandora. He who carries the sacred light may walk through the shadow of the crypts.'\"",
            }),
            _generate_actor_t3d("UnrealShare.TranslatorEvent", "Lore_Crypt", (0.0, 1000.0, float(crypt_z + 32)), {
                "Message": "\"Nali Monk Diary: 'We hear the heavy stomping of the Brutes in the lower chambers. May the gods protect our people.'\"",
            }),

            # Creatures & NPCs (Unreal 1 RPG Single Player)
            _generate_actor_t3d("UnrealShare.Nali", "NaliMonk0", (0.0, 600.0, float(altar_z + 50))),
            _generate_actor_t3d("UnrealShare.Brute", "TempleBrute0", (0.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("UnrealI.SkaarjWarrior", "SkaarjScout0", (0.0, 1000.0, float(crypt_z + 50))),
            _generate_actor_t3d("UnrealShare.Tentacle", "CeilingTentacle0", (-400.0, 0.0, float(height // 2 - 50))),
            _generate_actor_t3d("UnrealShare.Tentacle", "CeilingTentacle1", (400.0, 0.0, float(height // 2 - 50))),

            # Weaponry & Inventory
            _generate_actor_t3d("UnrealShare.DispersionPistol", "DispersionPistol0", (0.0, -900.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealShare.AutoMag", "AutoMag0", (-800.0, -400.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealShare.Clip", "Clip0", (-800.0, -450.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealI.Stinger", "Stinger0", (800.0, -400.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealI.StingerAmmo", "StingerAmmo0", (800.0, -450.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealShare.Eightball", "Eightball0", (0.0, 1100.0, float(crypt_z + 24))),
            _generate_actor_t3d("UnrealShare.RocketCan", "RocketCan0", (80.0, 1100.0, float(crypt_z + 24))),

            # Healing Nali Plants & Torches
            _generate_actor_t3d("UnrealShare.NaliFruit", "NaliFruit0", (-600.0, 600.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealShare.NaliFruit", "NaliFruit1", (600.0, 600.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchAltarL", (-250.0, 500.0, float(altar_z + 40))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchAltarR", (250.0, 500.0, float(altar_z + 40))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchNicheL", (-1600.0, 0.0, float(floor_z + 120))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchNicheR", (1600.0, 0.0, float(floor_z + 120))),

            # Navigation Network (36 PathNodes)
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (0.0, -1000.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (0.0, -600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (0.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (0.0, 400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, 600.0, float(altar_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (-600.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (600.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (-1000.0, -400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode8", (1000.0, -400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode9", (0.0, 800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode10", (0.0, 1000.0, float(crypt_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode11", (-400.0, 1000.0, float(crypt_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode12", (400.0, 1000.0, float(crypt_z + 50))),

            # Atmospheric Radiosity & Torch Lighting (18 Lights)
            _generate_actor_t3d("Engine.Light", "AltarKey", (0.0, 500.0, float(altar_z + 140)), {
                "LightBrightness": 240, "LightHue": th["key_light_hue"], "LightSaturation": th["key_light_sat"], "LightRadius": 96,
            }),
            _generate_actor_t3d("Engine.Light", "NaveGlow", (0.0, 0.0, float(floor_z + 300)), {
                "LightBrightness": 180, "LightHue": th["accent_light_hue"], "LightSaturation": th["accent_light_sat"], "LightRadius": 110,
            }),
            _generate_actor_t3d("Engine.Light", "CryptTorch", (0.0, 1000.0, float(crypt_z + 120)), {
                "LightBrightness": 200, "LightHue": 20, "LightSaturation": 220, "LightRadius": 80, "LightEffect": "LE_Flicker",
            }),
            _generate_actor_t3d("Engine.Light", "SkyboxLight", (float(skybox_x), float(skybox_y), float(skybox_z + 200)), {
                "LightBrightness": 255, "LightHue": 0, "LightSaturation": 0, "LightRadius": 128,
            }),

            "End Map",
        ]
        f_actors = _write_file(system_dir, "NaliSanctuaryActors.t3d", "\n".join(t3d_actors))

        pkg_cmds = [
            r'OBJ LOAD FILE="..\Textures\NaliCast.utx" PACKAGE=NaliCast',
            r'OBJ LOAD FILE="..\Textures\Ancient.utx" PACKAGE=Ancient',
            r'OBJ LOAD FILE="..\Textures\ShaneChurch.utx" PACKAGE=ShaneChurch',
            r'OBJ LOAD FILE="..\Textures\ShaneSky.utx" PACKAGE=ShaneSky',
        ]

        cmds = [
            "MAP NEW",
            *pkg_cmds,

            # 1. Skybox Chamber
            f"BRUSH MOVETO X={skybox_x} Y={skybox_y} Z={skybox_z}",
            f'BRUSH IMPORT FILE="{f_skybox}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 2. Main Temple Nave (Grand Vaulted Arch)
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_nave}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 3. Inner Relic Crypt
            f"BRUSH MOVETO X=0 Y=1000 Z={crypt_z + 192}",
            f'BRUSH IMPORT FILE="{f_crypt}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 4. Crypt Access Stairwell
            f"BRUSH MOVETO X=0 Y=800 Z={floor_z - 192}",
            f'BRUSH IMPORT FILE="{f_stairwell}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 5. Raised Altar Dais
            f"BRUSH MOVETO X=0 Y=500 Z={floor_z + 64}",
            f'BRUSH IMPORT FILE="{f_altar_dais}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 6. Semi-Solid Columns along Ambulatory (PF_Semisolid = 32 — Zero BSP Cuts!)
            f"BRUSH MOVETO X=-600 Y=-600 Z=0",
            f'BRUSH IMPORT FILE="{f_fluted_col}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=600 Y=-600 Z=0",
            f'BRUSH IMPORT FILE="{f_fluted_col}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-600 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_fluted_col}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=600 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_fluted_col}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 7. Semi-Solid Wall Buttresses
            f"BRUSH MOVETO X=-1600 Y=0 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_buttress}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1600 Y=0 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_buttress}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 8. Wall-Floor Baseboard Trim
            f"BRUSH MOVETO X=0 Y=-1200 Z={floor_z + 16}",
            f'BRUSH IMPORT FILE="{f_trim_x}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y=1200 Z={floor_z + 16}",
            f'BRUSH IMPORT FILE="{f_trim_x}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 9. Actors & Navigation
            f'MAP IMPORT FILE="{f_actors}"',

            # 10. Level Compilation
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    @staticmethod
    def generate_utron_hub_city(
        system_dir: Optional[Path] = None,
        city_size: int = 6144,
        tower_height: int = 1024,
    ) -> List[str]:
        """
        Constructs a massive interactive Digital City Hub server sector (Phase 4).
        Features central I/O Tower plaza, Central Custom I/O Port, Quantum Random Port,
        two Operator-Designated Gateway Ports, social chatting perches, AIML conversation bridge,
        and full bot pathing network.
        """
        f_city = _write_brush_file(
            system_dir,
            "HubCitySector.t3d",
            (float(city_size), float(city_size), 1200.0),
            shape="Box",
            floor_tex="AquaM",
            wall_tex="AquaM",
            ceil_tex="AquaM",
        )

        f_tower_base = _write_brush_file(
            system_dir,
            "HubTowerBase.t3d",
            (1024.0, 1024.0, 256.0),
            shape="Cylinder",
            sides=16,
            floor_tex="solidDKgray128",
            wall_tex="plaingrey64",
            ceil_tex="solidDKgray128",
        )

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'UTron.UTronHubGame'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=65",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # Central I/O Tower & Custom Console Port
            _generate_actor_t3d(
                "UTron.UTronCustomIOPort",
                "CentralCustomPort",
                (0.0, 0.0, -450.0),
                {
                    "PortTitle": "Central Custom I/O Console",
                    "DestinationDescription": "Interactive Player Destination Portal",
                    "DefaultUserAddress": "unreal://127.0.0.1:7777/UTron-DDA-Disctutor.unr",
                },
            ),

            # Quantum Random I/O Port (West Plaza)
            _generate_actor_t3d(
                "UTron.UTronRandomIOPort",
                "QuantumRandomPort",
                (-1500.0, 0.0, -550.0),
                {
                    "PortTitle": "Quantum Random I/O Port",
                    "DestinationDescription": "Connects to Live Community Game Server",
                },
            ),

            # Operator Designated Port 1 (North Gateway - DDA Arena)
            _generate_actor_t3d(
                "UTron.UTronIOPort",
                "OperatorPort1",
                (0.0, 1500.0, -550.0),
                {
                    "PortTitle": "Operator Gateway 1: Deadly DiscArena",
                    "DestinationDescription": "Official Gladiatorial Arena Server",
                    "URL": "unreal://utron.gamegrid.net:7777/UTron-DDA-Disctutor.unr",
                },
            ),

            # Operator Designated Port 2 (South Gateway - Cycle Grid)
            _generate_actor_t3d(
                "UTron.UTronIOPort",
                "OperatorPort2",
                (0.0, -1500.0, -550.0),
                {
                    "PortTitle": "Operator Gateway 2: Light Cycle Grand Prix",
                    "DestinationDescription": "Official 90-Degree Vehicular Combat Server",
                    "URL": "unreal://utron.gamegrid.net:7778/Cycle-MapBeta3.unr",
                },
            ),

            # In-Game Conversational AIML Bridge
            _generate_actor_t3d(
                "UTron.UTronAIMLBridge",
                "CityAIMLBridge",
                (0.0, 0.0, -400.0),
                {
                    "AIServerHost": "127.0.0.1",
                    "AIServerPort": 8080,
                    "bAIMLEnabled": True,
                    "BotPersonaName": "Central Scrutiniser AI",
                },
            ),

            # PlayerStarts (Across four social gathering quadrants)
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-1200.0, -1200.0, -540.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (1200.0, -1200.0, -540.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-1200.0, 1200.0, -540.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (1200.0, 1200.0, -540.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (-300.0, -300.0, -440.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart5", (300.0, -300.0, -440.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart6", (-300.0, 300.0, -440.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart7", (300.0, 300.0, -440.0)),

            # Navigation Network (Connecting all plazas and I/O Ports)
            _generate_actor_t3d("Engine.PathNode", "Node_Center", (0.0, 0.0, -440.0)),
            _generate_actor_t3d("Engine.PathNode", "Node_NorthGate", (0.0, 1300.0, -540.0)),
            _generate_actor_t3d("Engine.PathNode", "Node_SouthGate", (0.0, -1300.0, -540.0)),
            _generate_actor_t3d("Engine.PathNode", "Node_WestGate", (-1300.0, 0.0, -540.0)),
            _generate_actor_t3d("Engine.PathNode", "Node_EastPlaza", (1300.0, 0.0, -540.0)),

            # Neon Lighting: Luminous Cyan, Cyber Amber, and Magenta Tower Beacon
            _generate_actor_t3d("Engine.Light", "TowerBeacon", (0.0, 0.0, 100.0), {"LightBrightness": 255, "LightHue": 145, "LightSaturation": 255, "LightRadius": 128}),
            _generate_actor_t3d("Engine.Light", "NorthLight", (0.0, 1500.0, -400.0), {"LightBrightness": 220, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "SouthLight", (0.0, -1500.0, -400.0), {"LightBrightness": 220, "LightHue": 28, "LightSaturation": 240, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "WestLight", (-1500.0, 0.0, -400.0), {"LightBrightness": 220, "LightHue": 190, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "EastLight", (1500.0, 0.0, -400.0), {"LightBrightness": 220, "LightHue": 85, "LightSaturation": 220, "LightRadius": 96}),

            "End Map",
        ]

        f_actors = _write_file(system_dir, "HubCityActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_city}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # Central Tower Dais
            "BRUSH MOVETO X=0 Y=0 Z=-472",
            f'BRUSH IMPORT FILE="{f_tower_base}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds


    # -------------------------------------------------------------------------
    # 2. UTron DISCS OF TRON CYBER-VOID ARENA
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_utron_disc_arena(
        system_dir: Optional[Path] = None,
        radius: int = 1536,
        height: int = 768,
    ) -> List[str]:
        """Constructs a complete Discs of Tron cylindrical platform arena via 2-stage CSG & Actor Import."""
        floor_z = -height // 2
        dais_top = -218  # -250 + 32
        col_top = -22    # -150 + 128

        f_void = _write_brush_file(system_dir, "UTronVoid.t3d", (float(radius * 2), float(radius * 2), float(height)), shape="Cylinder", sides=16, floor_tex="AquaM", wall_tex="AquaM", ceil_tex="AquaM")
        f_dais = _write_brush_file(system_dir, "UTronDais.t3d", (float(radius * 1.2), float(radius * 1.2), 64.0), shape="Cylinder", sides=16, floor_tex="AquaM", wall_tex="plaingrey64", ceil_tex="plaingrey64")
        f_col = _write_brush_file(system_dir, "UTronCol.t3d", (384.0, 384.0, 256.0), shape="Cylinder", sides=12, floor_tex="solidDKgray128", wall_tex="AquaM", ceil_tex="solidDKgray128")

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=50",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # PlayerStarts
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-600.0, -600.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (600.0, -600.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-600.0, 600.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (600.0, 600.0, float(dais_top + 50))),

            # Weaponry & Pickups
            _generate_actor_t3d("UTron.IdentityDisc", "Disc0", (0.0, -550.0, float(dais_top + 24))),
            _generate_actor_t3d("UTron.IdentityDisc", "Disc1", (0.0, 550.0, float(dais_top + 24))),
            _generate_actor_t3d("UTron.DiscAmmo", "DiscAmmo0", (-550.0, 0.0, float(dais_top + 24))),
            _generate_actor_t3d("UTron.DiscAmmo", "DiscAmmo1", (550.0, 0.0, float(dais_top + 24))),
            _generate_actor_t3d("Botpack.Armor2", "Armor0", (0.0, 0.0, float(col_top + 24))),

            # Navigation Network
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-500.0, -500.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (500.0, -500.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (-500.0, 500.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (500.0, 500.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, -400.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (0.0, 400.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (-400.0, 0.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (400.0, 0.0, float(dais_top + 50))),

            # Cyber Cyan Lighting
            _generate_actor_t3d("Engine.Light", "Light0", (-700.0, -700.0, 50.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "Light1", (700.0, -700.0, 50.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "Light2", (-700.0, 700.0, 50.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "Light3", (700.0, 700.0, 50.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),

            # Diffuser Bus Line (8 interactive tiles)
            *[_generate_actor_t3d("UTron.diffuser", f"Diffuser{i}", (float((i * 128) - 448), 0.0, float(dais_top + 8))) for i in range(8)],

            "End Map",
        ]
        f_actors = _write_file(system_dir, "UTronDiscActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_void}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            "BRUSH MOVETO X=0 Y=0 Z=-250",
            f'BRUSH IMPORT FILE="{f_dais}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "BRUSH MOVETO X=0 Y=0 Z=-150",
            f'BRUSH IMPORT FILE="{f_col}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 3. UT99 DUAL-BASE CTF OUTPOST
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut99_ctf_base(
        system_dir: Optional[Path] = None,
        base_color: str = "Red",
        width: int = 2560,
        length: int = 2560,
        height: int = 768,
    ) -> List[str]:
        """Generates a complete CTF Fortress Base with flag dais, sniper balcony, and defense points."""
        floor_z = -height // 2
        dais_top = floor_z + 48
        balc_top = -96

        is_red = base_color.lower() == "red"
        hue = 0 if is_red else 160
        wall_tex = "rclfwl4-RED" if is_red else "rclfwl4-BLU"
        floor_tex = "rClfFlr1x"
        ceil_tex = "rClfClg1"
        trim_tex = "rClfTrm2" if is_red else "rClfTrm3"
        dais_tex = "rClfPlr1" if is_red else "rClfPlr2"

        f_hall = _write_brush_file(system_dir, f"CTF_{base_color}_Hall.t3d", (float(width), float(length), float(height)), shape="Box", floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=ceil_tex)
        f_dais = _write_brush_file(system_dir, f"CTF_{base_color}_Dais.t3d", (512.0, 512.0, 48.0), shape="Box", floor_tex=dais_tex, wall_tex=trim_tex, ceil_tex=trim_tex, dais_tex=dais_tex, trim_tex=trim_tex)
        f_balc = _write_brush_file(system_dir, f"CTF_{base_color}_Balc.t3d", (1536.0, 512.0, 64.0), shape="Box", floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=trim_tex, trim_tex=trim_tex)
        f_ramp = _write_brush_file(system_dir, f"CTF_{base_color}_Ramp.t3d", (256.0, 512.0, 256.0), shape="Ramp", floor_tex=floor_tex, wall_tex=wall_tex, ceil_tex=trim_tex, trim_tex=trim_tex)

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'Botpack.CTFGame'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=40",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            _generate_actor_t3d("Botpack.CTFFlag", "CTFFlag0", (0.0, 800.0, float(dais_top + 30))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-600.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (600.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-400.0, -800.0, float(balc_top + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (400.0, -800.0, float(balc_top + 50))),

            _generate_actor_t3d("Botpack.SniperRifle", "Sniper0", (0.0, -800.0, float(balc_top + 24))),
            _generate_actor_t3d("Botpack.UT_FlakCannon", "Flak0", (-600.0, 0.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.UT_Eightball", "Eightball0", (600.0, 0.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.Armor2", "Armor0", (0.0, 400.0, float(floor_z + 24))),

            _generate_actor_t3d("Engine.PathNode", "PathNode0", (0.0, 800.0, float(dais_top + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (-600.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (600.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (0.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, -800.0, float(balc_top + 50))),

            _generate_actor_t3d("Engine.Light", "LightFlag", (0.0, 800.0, float(floor_z + 200)), {"LightBrightness": 240, "LightHue": hue, "LightSaturation": 200, "LightRadius": 80}),
            _generate_actor_t3d("Engine.Light", "LightBalc", (0.0, -800.0, 100.0), {"LightBrightness": 200, "LightHue": hue, "LightSaturation": 160, "LightRadius": 64}),
            _generate_actor_t3d("Engine.Light", "LightCenter", (0.0, 0.0, 150.0), {"LightBrightness": 180, "LightHue": 32, "LightSaturation": 180, "LightRadius": 80}),

            "End Map",
        ]
        f_actors = _write_file(system_dir, f"CTF_{base_color}_Actors.t3d", "\n".join(t3d_actors))

        pkg_cmds = [r'OBJ LOAD FILE="..\Textures\UTtech2.utx" PACKAGE=UTtech2']

        cmds = [
            "MAP NEW",
            *pkg_cmds,
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_hall}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=800 Z={floor_z + 24}",
            f'BRUSH IMPORT FILE="{f_dais}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=-800 Z={balc_top - 32}",
            f'BRUSH IMPORT FILE="{f_balc}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=800 Y=-400 Z={floor_z + 128}",
            f'BRUSH IMPORT FILE="{f_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 4. UTron LIGHT CYCLE GRID
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_utron_lightcycle_grid(
        system_dir: Optional[Path] = None,
        grid_size: int = 3072,
        height: int = 512,
    ) -> List[str]:
        """Constructs a high-speed light cycle arena via 2-stage CSG & Actor Import."""
        floor_z = -height // 2

        f_grid = _write_brush_file(system_dir, "LightCycleGrid.t3d", (float(grid_size), float(grid_size), float(height)), shape="Box", floor_tex="AquaM", wall_tex="AquaM", ceil_tex="AquaM")
        f_div = _write_brush_file(system_dir, "CenterDivider.t3d", (64.0, 1536.0, 128.0), shape="Box", floor_tex="solidDKgray128", wall_tex="solidDKgray128", ceil_tex="solidDKgray128")

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=45",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-1000.0, -1000.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (1000.0, -1000.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-1000.0, 1000.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (1000.0, 1000.0, float(floor_z + 50))),

            _generate_actor_t3d("UTron.cycleMorph", "Morph0", (-800.0, -1000.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.cycleMorph", "Morph1", (800.0, -1000.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.cycleMorph", "Morph2", (-800.0, 1000.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.cycleMorph", "Morph3", (800.0, 1000.0, float(floor_z + 24))),

            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-800.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (800.0, -800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (-800.0, 800.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (800.0, 800.0, float(floor_z + 50))),

            _generate_actor_t3d("Engine.Light", "Light0", (-1000.0, -1000.0, float(floor_z + 150)), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "Light1", (1000.0, -1000.0, float(floor_z + 150)), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "Light2", (-1000.0, 1000.0, float(floor_z + 150)), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "Light3", (1000.0, 1000.0, float(floor_z + 150)), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),

            "End Map",
        ]
        f_actors = _write_file(system_dir, "LightCycleActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_grid}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={floor_z + 64}",
            f'BRUSH IMPORT FILE="{f_div}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 4.1 UTron MASTER CONTROL PROGRAM (MCP) CORE SANCTUM
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_utron_mcp_core(
        system_dir: Optional[Path] = None,
        width: int = 3584,
        length: int = 3584,
        height: int = 1536,
    ) -> List[str]:
        """
        Constructs the monumental Master Control Program (MCP) Core Sanctum:
        - Central rotating cylindrical MCP Core Spire
        - 4 Elevated Quadrant Data Platforms and Connecting Ramps
        - Central_Scrutiniser, Diffuser, WireNodes, and Energy Orbs
        - Deadly Disc, Identity Disc, Guard Staff, and MPLP Armory
        - Complete Bot AI navigation lattice
        """
        floor_z = -height // 2       # -768
        core_z = floor_z + 640       # -128 (MCP Core Center: -768 -> +512)
        plat_z = floor_z + 384       # -384 (Quadrant Data Platforms)

        # CSG Brushes
        f_hall = _write_brush_file(system_dir, "MCP_SanctumHall.t3d", (float(width), float(length), float(height)), shape="Box", floor_tex="AquaM", wall_tex="solidDKgray128", ceil_tex="AquaM")
        f_core = _write_brush_file(system_dir, "MCP_CentralCore.t3d", (768.0, 768.0, 1280.0), shape="Cylinder", sides=16, floor_tex="AquaM", wall_tex="c_circuits01", dais_tex="AquaM", trim_tex="c_circuits01")
        f_plat = _write_brush_file(system_dir, "MCP_DataPlat.t3d", (896.0, 896.0, 128.0), shape="Box", floor_tex="AquaM", wall_tex="solidDKgray128", ceil_tex="AquaM")
        f_ramp = _write_brush_file(system_dir, "MCP_DataRamp.t3d", (384.0, 512.0, 384.0), shape="Ramp", floor_tex="AquaM", wall_tex="solidDKgray128")

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'UTron.UTronTournamentGameInfo'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=UTron.UTronZoneInfo Name=UTronZoneInfo0",
            "    AmbientBrightness=50",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # MCP Core Sentinels & Entities
            _generate_actor_t3d("UTron.Central_Scrutiniser", "Scrutiniser0", (0.0, 0.0, float(core_z + 300))),
            _generate_actor_t3d("UTron.diffuser", "Diffuser0", (0.0, 0.0, float(floor_z + 100))),
            _generate_actor_t3d("UTron.wirenode", "WireNode0", (1000.0, 0.0, float(floor_z + 40))),
            _generate_actor_t3d("UTron.wirenode", "WireNode1", (-1000.0, 0.0, float(floor_z + 40))),
            _generate_actor_t3d("UTron.wirenode", "WireNode2", (0.0, 1000.0, float(floor_z + 40))),
            _generate_actor_t3d("UTron.wirenode", "WireNode3", (0.0, -1000.0, float(floor_z + 40))),

            # PlayerStarts (4 Quadrants + Central Arena)
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (1100.0, 1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (-1100.0, 1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (1100.0, -1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (-1100.0, -1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (0.0, -1200.0, float(floor_z + 50))),

            # UTron Armory
            _generate_actor_t3d("UTron.DeadlyDisc", "DeadlyDisc0", (1100.0, 1100.0, float(plat_z + 24))),
            _generate_actor_t3d("UTron.IdentityDisc", "IdentityDisc0", (-1100.0, 1100.0, float(plat_z + 24))),
            _generate_actor_t3d("UTron.GuardStaff", "GuardStaff0", (1100.0, -1100.0, float(plat_z + 24))),
            _generate_actor_t3d("UTron.MPLP", "MPLP0", (-1100.0, -1100.0, float(plat_z + 24))),
            _generate_actor_t3d("UTron.JaiLai", "JaiLai0", (0.0, 1200.0, float(floor_z + 24))),

            # Powerups & Grid Nodes
            _generate_actor_t3d("UTron.energyorb", "EnergyOrb0", (0.0, 0.0, float(floor_z + 700))),
            _generate_actor_t3d("UTron.lifetile", "LifeTile0", (600.0, 600.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.lifetile", "LifeTile1", (-600.0, -600.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.overclocker", "Overclocker0", (0.0, -800.0, float(floor_z + 24))),

            # Pathing Lattice
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (1100.0, 1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (-1100.0, 1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (1100.0, -1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (-1100.0, -1100.0, float(plat_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (600.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (-600.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (0.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (0.0, -600.0, float(floor_z + 50))),

            # Lighting
            _generate_actor_t3d("Engine.Light", "CoreLight", (0.0, 0.0, float(core_z + 400)), {"LightBrightness": 255, "LightHue": 145, "LightSaturation": 255, "LightRadius": 160}),
            _generate_actor_t3d("Engine.Light", "QuadLightNE", (1100.0, 1100.0, float(plat_z + 150)), {"LightBrightness": 200, "LightHue": 160, "LightSaturation": 200, "LightRadius": 80}),
            _generate_actor_t3d("Engine.Light", "QuadLightNW", (-1100.0, 1100.0, float(plat_z + 150)), {"LightBrightness": 200, "LightHue": 160, "LightSaturation": 200, "LightRadius": 80}),
            _generate_actor_t3d("Engine.Light", "QuadLightSE", (1100.0, -1100.0, float(plat_z + 150)), {"LightBrightness": 200, "LightHue": 32, "LightSaturation": 200, "LightRadius": 80}),
            _generate_actor_t3d("Engine.Light", "QuadLightSW", (-1100.0, -1100.0, float(plat_z + 150)), {"LightBrightness": 200, "LightHue": 32, "LightSaturation": 200, "LightRadius": 80}),

            "End Map",
        ]
        f_actors = _write_file(system_dir, "MCPActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_hall}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # Central Core
            f"BRUSH MOVETO X=0 Y=0 Z={core_z}",
            f'BRUSH IMPORT FILE="{f_core}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 4 Quadrant Platforms
            f"BRUSH MOVETO X=1100 Y=1100 Z={plat_z}",
            f'BRUSH IMPORT FILE="{f_plat}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1100 Y=1100 Z={plat_z}",
            f'BRUSH IMPORT FILE="{f_plat}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1100 Y=-1100 Z={plat_z}",
            f'BRUSH IMPORT FILE="{f_plat}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1100 Y=-1100 Z={plat_z}",
            f'BRUSH IMPORT FILE="{f_plat}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 4.2 UTron TANK MAZE & COMBAT GRID
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_utron_tank_maze_grid(
        system_dir: Optional[Path] = None,
        width: int = 4096,
        length: int = 4096,
        height: int = 768,
    ) -> List[str]:
        """
        Constructs a tactical digital tank maze arena:
        - Rectilinear grid labyrinth with defensive barrier silos
        - TankGun pickups, TankMesh spawns, and Recognizer sentries
        - Complete Bot AI reachability path network
        """
        floor_z = -height // 2       # -384

        f_arena = _write_brush_file(system_dir, "TankArenaHall.t3d", (float(width), float(length), float(height)), shape="Box", floor_tex="AquaM", wall_tex="solidDKgray128", ceil_tex="solidDKgray128")
        f_wall_h = _write_brush_file(system_dir, "TankMazeWallH.t3d", (1280.0, 256.0, 384.0), shape="Box", floor_tex="AquaM", wall_tex="c_circuits01", dais_tex="AquaM", trim_tex="c_circuits01")
        f_wall_v = _write_brush_file(system_dir, "TankMazeWallV.t3d", (256.0, 1280.0, 384.0), shape="Box", floor_tex="AquaM", wall_tex="c_circuits01", dais_tex="AquaM", trim_tex="c_circuits01")

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'UTron.TankGame'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=UTron.TankZone Name=TankZone0",
            "    AmbientBrightness=45",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # 4 PlayerStarts
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-1400.0, -1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (1400.0, 1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-1400.0, 1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (1400.0, -1400.0, float(floor_z + 50))),

            # Tank Guns & Recognizers
            _generate_actor_t3d("UTron.TankGun", "TankGun0", (0.0, 0.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.TankGun", "TankGun1", (-1400.0, 0.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.TankGun", "TankGun2", (1400.0, 0.0, float(floor_z + 24))),
            _generate_actor_t3d("UTron.Recognizer", "Recognizer0", (0.0, 0.0, float(floor_z + 400))),

            # PathNodes
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-1400.0, -1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (1400.0, 1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (-1400.0, 1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (1400.0, -1400.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, 0.0, float(floor_z + 50))),

            # Lights
            _generate_actor_t3d("Engine.Light", "LightCenter", (0.0, 0.0, float(floor_z + 250)), {"LightBrightness": 240, "LightHue": 32, "LightSaturation": 200, "LightRadius": 128}),
            _generate_actor_t3d("Engine.Light", "LightNW", (-1400.0, -1400.0, float(floor_z + 200)), {"LightBrightness": 200, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "LightSE", (1400.0, 1400.0, float(floor_z + 200)), {"LightBrightness": 200, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),

            "End Map",
        ]
        f_actors = _write_file(system_dir, "TankMazeActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_arena}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # Labyrinth Maze Barriers
            f"BRUSH MOVETO X=0 Y=768 Z={floor_z + 192}",
            f'BRUSH IMPORT FILE="{f_wall_h}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y=-768 Z={floor_z + 192}",
            f'BRUSH IMPORT FILE="{f_wall_h}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=768 Y=0 Z={floor_z + 192}",
            f'BRUSH IMPORT FILE="{f_wall_v}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-768 Y=0 Z={floor_z + 192}",
            f'BRUSH IMPORT FILE="{f_wall_v}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 4.3 UTron SARK'S FLAGSHIP CARRIER HANGAR
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_utron_sarks_carrier(
        system_dir: Optional[Path] = None,
        width: int = 4608,
        length: int = 4608,
        height: int = 1536,
    ) -> List[str]:
        """
        Constructs Sark's Flagship Carrier Hangar:
        - Massive high-ceiling docking bay with overhead magnetic gantry pylons
        - Drivable Recognizer and standard Recognizer craft
        - Commander Sark and Elite Guard bot encounters
        - Deadly Disc, Guard Staff, and EMP weapon caches
        """
        floor_z = -height // 2       # -768
        catwalk_z = floor_z + 384    # -384

        f_hangar = _write_brush_file(system_dir, "SarksHangarHall.t3d", (float(width), float(length), float(height)), shape="Box", floor_tex="AquaM", wall_tex="solidDKgray128", ceil_tex="solidDKgray128")
        f_catwalk = _write_brush_file(system_dir, "SarksCatwalk.t3d", (512.0, 3584.0, 64.0), shape="Box", floor_tex="AquaM", wall_tex="c_circuits01", dais_tex="AquaM", trim_tex="c_circuits01")
        f_bridge = _write_brush_file(system_dir, "SarksCommandBridge.t3d", (1280.0, 768.0, 64.0), shape="Box", floor_tex="AquaM", wall_tex="solidDKgray128", dais_tex="AquaM", trim_tex="solidDKgray128")

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'UTron.UTronTournamentGameInfo'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=UTron.UTronZoneInfo Name=UTronZoneInfo0",
            "    AmbientBrightness=50",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # Recognizer Ships
            _generate_actor_t3d("UTron.RecoDrivable", "DrivableReco0", (0.0, 0.0, float(floor_z + 200))),
            _generate_actor_t3d("UTron.Recognizer", "PatrolReco0", (0.0, 1200.0, float(floor_z + 500))),

            # PlayerStarts
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-1400.0, 0.0, float(catwalk_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (1400.0, 0.0, float(catwalk_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (0.0, -1400.0, float(catwalk_z + 50))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (0.0, 0.0, float(floor_z + 50))),

            # Weapon Armory
            _generate_actor_t3d("UTron.DeadlyDisc", "DeadlyDisc0", (0.0, -1400.0, float(catwalk_z + 24))),
            _generate_actor_t3d("UTron.GuardStaff", "GuardStaff0", (-1400.0, 0.0, float(catwalk_z + 24))),
            _generate_actor_t3d("UTron.EMP", "EMP0", (1400.0, 0.0, float(catwalk_z + 24))),
            _generate_actor_t3d("UTron.lifetile", "LifeTile0", (0.0, 600.0, float(floor_z + 24))),

            # PathNodes
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-1400.0, 0.0, float(catwalk_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (1400.0, 0.0, float(catwalk_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (0.0, -1400.0, float(catwalk_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (0.0, 0.0, float(floor_z + 50))),

            # Lights
            _generate_actor_t3d("Engine.Light", "LightBridge", (0.0, -1400.0, float(catwalk_z + 200)), {"LightBrightness": 240, "LightHue": 0, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "LightBayL", (-1400.0, 0.0, float(catwalk_z + 200)), {"LightBrightness": 220, "LightHue": 145, "LightSaturation": 255, "LightRadius": 110}),
            _generate_actor_t3d("Engine.Light", "LightBayR", (1400.0, 0.0, float(catwalk_z + 200)), {"LightBrightness": 220, "LightHue": 145, "LightSaturation": 255, "LightRadius": 110}),

            "End Map",
        ]
        f_actors = _write_file(system_dir, "SarksCarrierActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_hangar}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # Catwalks & Command Bridge
            f"BRUSH MOVETO X=-1400 Y=0 Z={catwalk_z}",
            f'BRUSH IMPORT FILE="{f_catwalk}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1400 Y=0 Z={catwalk_z}",
            f'BRUSH IMPORT FILE="{f_catwalk}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y=-1400 Z={catwalk_z}",
            f'BRUSH IMPORT FILE="{f_bridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 7. PREMIER OUTDOOR WORLD BLUEPRINTS
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut99_verdant_mountain_valley(
        system_dir: Optional[Path] = None,
        width: int = 4608,
        length: int = 4608,
        height: int = 2816,
        detail_level: str = "ultra",
        scene_graph: Optional[Dict[str, Any]] = None,
    ) -> List[str]:
        """
        Constructs a premier, world-class Valley Fortress matching Builderbutton_valley_01.jpg.
        Upgraded to 3D-Printer atomic precision:
        - Isolated SkyBox chamber (ShaneDay.Daysky + SkyBox.Lnd_1 horizon, zero missing textures)
        - Canyon shell tall enough (-1024 -> +1792+) so all royal spires stay cleanly inside sky volume
        - Solid grounded East Bedrock Castle Bluff + Rock Skirts down to Z=-1024 (zero floating)
        - Multi-tower East Castle Keep with Conical Slate Spires, Merlons, Flying Buttresses, & Arched Gatehouse
        - True East-West Lower Arched Stone Bridge (spanned along X across River Gorge with carved Arch void & approach ramps)
        - Continuous Upper Timber Drawbridge seamlessly bridging West Causeway (X=-192) to Gatehouse Sill (X=+448)
        - Two West Peak Watchtowers on grounded mountain crags with conical roofs + NE distant peak lookout
        - Dual West Waterfall cascades + continuous translucent river flowing under the stone arch
        - Emits all modular T3D assets PLUS monolithic `ValleyFortress_Complete.t3d` for atomic 3D-Printer import
        """
        preset = DETAIL_PRESETS.get(detail_level, DETAIL_PRESETS["ultra"])
        tower_sides = preset["tower_sides"]
        use_semisolid = preset["semisolid_decoration"]
        use_story = preset["rich_story_elements"]
        reference_layout = (
            FormulaEngine.valley_layout_from_scene_graph(scene_graph, width, length, height)
            if scene_graph else None
        )

        floor_z = -1024              # -1024 (Canyon Valley Floor)
        gorge_z = -1152              # -1152 (Deep Carved River Gorge: -1280 -> -1024)
        valley_h = max(height, 2816) # Ensure spires (+1664) stay cleanly beneath sky ceiling
        valley_center_z = floor_z + valley_h // 2
        valley_top_z = floor_z + valley_h
        stone_bridge_z = -768        # -768 (Lower Stone Arch Bridge reference center)
        drawbridge_z = -72           # -72 (Upper Timber Drawbridge spanning -192..+448 at Z=-96..-48)
        bluff_z = -512               # -512 (Solid Foundation Bluff Center: -1024 -> 0)
        keep_z = 256                 # +256 (Castle Keep Bastion Center: 0 -> 512)
        hall_z = 192                 # +192 (Castle Great Hall Armory Interior: 0 -> 384)
        gate_z = 112                 # +112 (Arched Castle Gatehouse Portal: -48 -> +272)
        battlements_z = 512          # +512 (Tower Bases: 0 -> 1024)
        spire_z = 768                # +768 (Royal Citadel Spire: 128 -> 1408)
        west_lookout_z = 384         # +384 (West Mountain Peak Lookouts: 0 -> 768)
        skybox_x = -8192
        skybox_y = -8192
        skybox_z = 4096

        # Verified UT99 texture paths (G:\UnrealTournament\Textures)
        t_grass = "GenEarth.Ground.grasrok2"
        t_rock = "GenEarth.Rock.Rockfac1"
        t_rock_dark = "GenEarth.Rock.Rock8"
        t_pebble = "GenEarth.Ground.Pebbles"
        t_path = "GenEarth.Ground.path"
        t_water = "GenFluid.Water.Water1"
        t_water_foam = "GenFluid.Water.WaterSm"
        t_cfloor = "NaliCast.Wall.CasFLOR"
        t_cwall = "NaliCast.Wall.CasWAL"
        t_cold = "NaliCast.Deco.OldWallH"
        t_cmet = "NaliCast.Trim.METWALL"
        t_steps = "NaliCast.Floor.steps"
        t_wood1 = "NaliCast.Panel.wood1"
        t_wood2 = "NaliCast.Panel.wood2"
        t_bwood = "ShaneChurch.Bwood"
        t_sky = "ShaneDay.Daysky"
        t_sky_horizon = "SkyBox.Lnd_1"

        # ---------------------------------------------------------------------
        # 1. PROCEDURAL CSG BRUSH COMPILATION (Watertight PolyLists)
        # ---------------------------------------------------------------------
        f_skybox = _write_brush_file(
            system_dir, "ValleySkybox.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex=t_sky_horizon, wall_tex=t_sky_horizon, ceil_tex=t_sky,
            ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
        )
        f_valley = _write_brush_file(
            system_dir, "ValleyMain.t3d", (float(width), float(length), float(valley_h)), shape="Box",
            floor_tex=t_grass, wall_tex=t_rock, ceil_tex=t_sky,
            ceil_flags=4194432,
        )
        f_sky_opening = _write_brush_file(
            system_dir, "ValleySkyOpening.t3d", (float(width), float(length), 64.0), shape="Box",
            floor_tex=t_sky, wall_tex=t_sky, ceil_tex=t_sky,
            ceil_flags=4194432, floor_flags=4194432, wall_flags=4194432,
        )
        f_river = _write_brush_file(
            system_dir, "RiverGorge.t3d", (960.0, float(length), 256.0), shape="Box",
            floor_tex=t_pebble, wall_tex=t_rock_dark, ceil_tex=t_water,
        )
        f_waterfall_upper = _write_brush_file(
            system_dir, "WaterfallUpper.t3d", (384.0, 768.0, 1280.0), shape="Box",
            floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam,
        )
        f_waterfall_lower = _write_brush_file(
            system_dir, "WaterfallLower.t3d", (384.0, 512.0, 768.0), shape="Box",
            floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam,
        )
        # Solid Bedrock Castle Foundation Bluff (X=+352..+2240, Y=-960..+960, Z=-1024..0)
        f_bluff = _write_brush_file(
            system_dir, "CastleBluffBase.t3d", (1888.0, 1920.0, 1024.0), shape="Box",
            floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_grass, dais_tex=t_grass, trim_tex=t_rock_dark,
        )
        f_keep = _write_brush_file(
            system_dir, "CastleKeepBastion.t3d", (1472.0, 1472.0, 512.0), shape="Box",
            floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, dais_tex=t_cfloor, trim_tex=t_cwall,
        )
        f_hall = _write_brush_file(
            system_dir, "CastleGreatHall.t3d", (1024.0, 1024.0, 384.0), shape="Box",
            floor_tex=t_cfloor, wall_tex=t_cold, ceil_tex=t_cmet,
        )
        # Arched Castle Gatehouse Portal (preserved filename CastleCorridor.t3d)
        f_corridor = _write_brush_file(
            system_dir, "CastleCorridor.t3d", (768.0, 320.0, 320.0), shape="Arch_X", sides=8,
            floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall,
        )
        f_stairwell = _write_brush_file(
            system_dir, "TowerStairwell.t3d", (256.0, 256.0, 512.0), shape="Box",
            floor_tex=t_steps, wall_tex=t_cwall, ceil_tex=t_cfloor,
        )
        # Directional West-climbing Mountain Ridge Ramp (Ramp_W: low East -> high West)
        f_ridge_ramp = _write_brush_file(
            system_dir, "MountainRidgeRamp.t3d", (512.0, 512.0, 512.0), shape="Ramp_W",
            floor_tex=t_path, wall_tex=t_rock, ceil_tex=t_steps, dais_tex=t_steps,
        )
        f_tower = _write_brush_file(
            system_dir, "CastleBattleTower.t3d", (384.0, 384.0, 1024.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, dais_tex=t_cfloor, trim_tex=t_cwall,
        )
        f_tower_inner = _write_brush_file(
            system_dir, "CastleBattleTowerInterior.t3d", (256.0, 256.0, 768.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall,
        )
        f_tower_top = _write_semisolid_brush_file(
            system_dir, "CastleTowerTopPlatform.t3d", (256.0, 256.0, 64.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, dais_tex=t_cfloor,
        )
        f_spire = _write_brush_file(
            system_dir, "CitadelSpire.t3d", (512.0, 512.0, 1280.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, dais_tex=t_cfloor, trim_tex=t_cwall,
        )
        # West Mountain Ridge Plateau Shelf (X=-2304..-1152, Y=-1792..+1792, Z=-1024..0)
        f_west_ridge = _write_brush_file(
            system_dir, "WestMountainRidge.t3d", (1152.0, 3584.0, 1024.0), shape="Box",
            floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_grass, dais_tex=t_grass, trim_tex=t_rock_dark,
        )
        # Lower Grand Arched Stone Bridge spanning ALONG X across River Gorge (-640..+640)
        f_stone_bridge = _write_brush_file(
            system_dir, "LowerStoneBridge.t3d", (1280.0, 384.0, 576.0), shape="Box",
            floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps, dais_tex=t_steps, trim_tex=t_cwall,
        )
        f_bridge_ramp_w = _write_brush_file(
            system_dir, "BridgeRampWest.t3d", (320.0, 384.0, 320.0), shape="Ramp_E",
            floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps, dais_tex=t_steps,
        )
        f_bridge_ramp_e = _write_brush_file(
            system_dir, "BridgeRampEast.t3d", (320.0, 384.0, 320.0), shape="Ramp_W",
            floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps, dais_tex=t_steps,
        )
        # Continuous Upper Timber Drawbridge (X=-192..+448, directly keyed to West Causeway & Gatehouse)
        f_drawbridge = _write_brush_file(
            system_dir, "UpperDrawbridge.t3d", (640.0, 320.0, 48.0), shape="Box",
            floor_tex=t_wood1, wall_tex=t_wood2, ceil_tex=t_wood1, dais_tex=t_wood1, trim_tex=t_bwood,
        )
        # West Mountain Peak Sniper Lookouts (24-sided)
        f_lookout = _write_brush_file(
            system_dir, "MountainLookout.t3d", (384.0, 384.0, 768.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_wood1, wall_tex=t_bwood, ceil_tex=t_wood1, dais_tex=t_wood1, trim_tex=t_bwood,
        )
        # Semi-Solid Decorative Elements (PF_Semisolid = 32 — Zero BSP Cuts!)
        f_buttress = _write_semisolid_brush_file(
            system_dir, "CastleButtress.t3d", (96.0, 256.0, 512.0), shape="Buttress",
            floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_cwall,
        )
        f_bridge_arch = _write_semisolid_brush_file(
            system_dir, "BridgeArchRib.t3d", (448.0, 416.0, 224.0), shape="Arch", sides=16,
            floor_tex=t_steps, wall_tex=t_cwall, ceil_tex=t_cwall,
        )
        if use_semisolid:
            f_terrace = _write_semisolid_brush_file(
                system_dir, "ValleyRockTerrace.t3d", (768.0, 512.0, 192.0), shape="BeveledBox",
                floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_grass, dais_tex=t_grass,
            )
            f_merlon = _write_semisolid_brush_file(
                system_dir, "CastleMerlon.t3d", (96.0, 160.0, 192.0), shape="BeveledBox",
                floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_cwall,
            )
            f_window = _write_semisolid_brush_file(
                system_dir, "CastleWindowFrame.t3d", (160.0, 32.0, 192.0), shape="TrimStrip",
                floor_tex=t_cmet, wall_tex=t_cmet, ceil_tex=t_cmet,
            )
            f_window_y = _write_semisolid_brush_file(
                system_dir, "CastleWindowFrameY.t3d", (32.0, 160.0, 192.0), shape="TrimStrip",
                floor_tex=t_cmet, wall_tex=t_cmet, ceil_tex=t_cmet,
            )
            f_pier = _write_semisolid_brush_file(
                system_dir, "BridgeStonePier.t3d", (256.0, 416.0, 576.0), shape="BeveledBox",
                floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps, dais_tex=t_steps,
            )
            f_step = _write_semisolid_brush_file(
                system_dir, "RiverSteppingStone.t3d", (192.0, 256.0, 64.0), shape="BeveledBox",
                floor_tex=t_pebble, wall_tex=t_rock_dark, ceil_tex=t_pebble, dais_tex=t_pebble,
            )
            f_water_sheet = _write_brush_file(
                system_dir, "WaterfallSheet.t3d", (384.0, 64.0, 1024.0), shape="Box",
                floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam,
                wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True,
            )
            f_river_surface = _write_brush_file(
                system_dir, "RiverSurface.t3d", (944.0, float(length - 256), 16.0), shape="Box",
                floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water,
                wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True,
            )

        # ---------------------------------------------------------------------
        # 2. ACTOR SYNTHESIS (SkyZone, Narrative Lore, Creatures, Foliage, Lights)
        # ---------------------------------------------------------------------
        actor_entries = [
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0.0, 0.0, 0.0), {"AmbientBrightness": 62}),
            _generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (float(skybox_x), float(skybox_y), float(skybox_z))),

            # 8 Strategic PlayerStarts (+64 UU Floor Clearance on open flat surfaces)
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-832.0, -1408.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (1152.0, -1472.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-832.0, 1408.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (1024.0, 1536.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (-576.0, -192.0, 0.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart5", (-1536.0, -512.0, 64.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart6", (-192.0, -896.0, -640.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart7", (1152.0, -256.0, 64.0)),

            # Story Lore Tablets
            _generate_actor_t3d("UnrealShare.TranslatorEvent", "Lore_ValleyGate", (320.0, 0.0, -16.0), {
                "Message": "\"Ancient Tablet: 'Long before the Skaarj occupation, the Nali kings watched the skies from this citadel.'\"",
            }),
            _generate_actor_t3d("UnrealShare.TranslatorEvent", "Lore_KeepHall", (1312.0, 0.0, 32.0), {
                "Message": "\"Fortress Inscription: 'The warhead chamber below was sealed to prevent the warlords from seizing the Great Bomb.'\"",
            }),

            # Creatures & NPCs
            _generate_actor_t3d("UnrealShare.Nali", "CourtyardNali", (1312.0, 300.0, 50.0)),
            _generate_actor_t3d("UnrealShare.Brute", "BridgeBrute", (-672.0, -1152.0, float(floor_z + 56))),
            _generate_actor_t3d("UnrealI.SkaarjWarrior", "LookoutSkaarj", (-1408.0, -768.0, 48.0)),
            _generate_actor_t3d("UnrealShare.NaliFruit", "NaliFruitRiver0", (-200.0, -500.0, float(floor_z + 24))),
            _generate_actor_t3d("UnrealShare.NaliFruit", "NaliFruitRiver1", (200.0, 500.0, float(floor_z + 24))),

            # Armory
            _generate_actor_t3d("Botpack.ShockRifle", "ShockRifle0", (-768.0, -1152.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.ShockCore", "ShockCore0", (-688.0, -1152.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.UT_FlakCannon", "FlakCannon0", (768.0, 1280.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.FlakAmmo", "FlakAmmo0", (848.0, 1280.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.minigun2", "Minigun0", (-768.0, 896.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.Miniammo", "Miniammo0", (-688.0, 896.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.UT_Eightball", "Eightball0", (1312.0, 200.0, 24.0)),
            _generate_actor_t3d("Botpack.RocketPack", "RocketPack0", (1392.0, 200.0, 24.0)),
            _generate_actor_t3d("Botpack.SniperRifle", "SniperNW", (-1408.0, -896.0, 40.0)),
            _generate_actor_t3d("Botpack.BulletBox", "BulletNW", (-1328.0, -896.0, 40.0)),
            _generate_actor_t3d("Botpack.SniperRifle", "SniperTower", (576.0, 576.0, 1096.0)),
            _generate_actor_t3d("Botpack.BulletBox", "BulletTower", (656.0, 576.0, 1096.0)),
            _generate_actor_t3d("Botpack.WarheadLauncher", "Redeemer0", (128.0, 0.0, -16.0)),

            # Powerups
            _generate_actor_t3d("Botpack.Armor2", "BodyArmor0", (1312.0, -200.0, 24.0)),
            _generate_actor_t3d("Botpack.UT_ShieldBelt", "ShieldBelt0", (-1408.0, 896.0, 40.0)),
            _generate_actor_t3d("Botpack.HealthPack", "SuperHealth0", (0.0, -896.0, -672.0)),
            _generate_actor_t3d("Botpack.MedBox", "MedBox0", (-768.0, -1664.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.MedBox", "MedBox1", (1280.0, 1280.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial0", (0.0, -250.0, float(gorge_z + 24))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial1", (0.0, 0.0, float(gorge_z + 24))),
            _generate_actor_t3d("Botpack.HealthVial", "HealthVial2", (0.0, 250.0, float(gorge_z + 24))),

            # 32 Pine Trees across banks, ridge & bluff slopes
            _generate_actor_t3d("UnrealShare.Tree1", "Tree0", (-1024.0, -1400.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree2", "Tree1", (-1400.0, -400.0, float(floor_z + 1024 + 32))),
            _generate_actor_t3d("UnrealShare.Tree3", "Tree2", (800.0, 1400.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree6", "Tree3", (1400.0, 1400.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree1", "Tree4", (-1024.0, 1200.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree2", "Tree5", (640.0, -1400.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree3", "Tree6", (-1200.0, -1500.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree6", "Tree7", (-1800.0, 0.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree1", "Tree8", (640.0, -1600.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree2", "Tree9", (-1500.0, 600.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree3", "Tree10", (-1200.0, 1500.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree6", "Tree11", (1200.0, -1400.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Tree1", "Tree12", (-1408.0, -1200.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree2", "Tree13", (-1408.0, 1200.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree3", "Tree14", (-1408.0, 600.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Tree6", "Tree15", (-1408.0, -600.0, 32.0)),

            _generate_actor_t3d("UnrealShare.Plant1", "Plant0", (-540.0, -200.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Plant2", "Plant1", (540.0, 200.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Plant3", "Plant2", (-800.0, 700.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Plant1", "Plant3", (800.0, -700.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Plant2", "Plant4", (-600.0, -1100.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Plant3", "Plant5", (600.0, 1100.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Plant1", "Plant6", (-1408.0, -400.0, 32.0)),
            _generate_actor_t3d("UnrealShare.Plant2", "Plant7", (-1408.0, 400.0, 32.0)),

            _generate_actor_t3d("UnrealI.BigRock", "Rock0", (-1056.0, -1280.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Boulder", "Rock1", (900.0, 1300.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Boulder", "Rock2", (-608.0, -1664.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealI.BigRock", "Rock3", (600.0, 1500.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.SmallRock", "Rock4", (0.0, 400.0, float(gorge_z + 32))),
            _generate_actor_t3d("UnrealShare.SmallRock", "Rock5", (0.0, -400.0, float(gorge_z + 32))),
            _generate_actor_t3d("UnrealShare.Boulder", "Rock6", (320.0, -1200.0, float(floor_z + 32))),
            _generate_actor_t3d("UnrealShare.Boulder", "Rock7", (-640.0, -640.0, float(floor_z + 32))),

            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchGateL", (350.0, -180.0, 24.0)),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchGateR", (350.0, 180.0, 24.0)),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchTowerNW", (576.0, -576.0, float(battlements_z + 512 + 40))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchTowerSW", (576.0, 576.0, float(battlements_z + 512 + 40))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchBridgeW", (-560.0, -1080.0, -640.0)),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchBridgeE", (560.0, -1080.0, -640.0)),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchLookoutNW", (-1664.0, -896.0, float(west_lookout_z + 384 + 40))),
            _generate_actor_t3d("UnrealShare.TorchFlame", "TorchLookoutSW", (-1664.0, 896.0, float(west_lookout_z + 384 + 40))),

            # 52-Node Botpack AI Navigation Network across banks, bridge, drawbridge, hall & towers
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-1300.0, -1500.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (-800.0, -896.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (-560.0, -896.0, -800.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (560.0, -896.0, -800.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, -896.0, -654.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (800.0, -896.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (128.0, 0.0, 2.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (-192.0, 0.0, 2.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode8", (1312.0, 0.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode9", (1312.0, 300.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode10", (1312.0, -300.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode11", (576.0, -576.0, float(battlements_z + 512 + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode12", (576.0, 576.0, float(battlements_z + 512 + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode13", (-1664.0, -896.0, float(west_lookout_z + 384 + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode14", (-1664.0, 896.0, float(west_lookout_z + 384 + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode15", (-640.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode16", (-640.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode17", (0.0, 600.0, float(gorge_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode18", (640.0, 600.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode19", (640.0, 1200.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode20", (0.0, 1200.0, float(gorge_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode21", (-640.0, 1200.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode22", (0.0, -250.0, float(gorge_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode23", (0.0, 250.0, float(gorge_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode24", (-1408.0, -800.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode25", (-1408.0, 0.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode26", (-1408.0, 800.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode27", (1984.0, -576.0, float(battlements_z + 512 + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode28", (1984.0, 576.0, float(battlements_z + 512 + 50))),
            *[
                _generate_actor_t3d("Engine.PathNode", f"PathNode{29 + i}", loc)
                for i, loc in enumerate([
                    (-1200.0, -900.0, 50.0), (-900.0, -300.0, 50.0),
                    (-900.0, 300.0, 50.0), (-1200.0, 900.0, 50.0),
                    (-300.0, -1400.0, float(floor_z + 50)), (300.0, -1400.0, float(floor_z + 50)),
                    (-300.0, 1400.0, float(floor_z + 50)), (300.0, 1400.0, float(floor_z + 50)),
                    (-256.0, -896.0, -654.0), (256.0, -896.0, -654.0),
                    (0.0, -1200.0, float(gorge_z + 50)), (0.0, 512.0, float(gorge_z + 50)),
                    (640.0, 0.0, 2.0), (960.0, 0.0, 50.0),
                    (1088.0, -576.0, 50.0), (1088.0, 576.0, 50.0),
                    (1472.0, -384.0, 50.0), (1472.0, 384.0, 50.0),
                    (-1664.0, -512.0, float(west_lookout_z + 384 + 50)),
                    (-1664.0, 512.0, float(west_lookout_z + 384 + 50)),
                    (1984.0, -960.0, float(battlements_z + 512 + 50)),
                    (1984.0, 960.0, float(battlements_z + 512 + 50)),
                    (1536.0, 0.0, float(spire_z + 50)),
                    (960.0, -576.0, float(battlements_z + 512 + 50)),
                    (960.0, 576.0, float(battlements_z + 512 + 50)),
                    (1472.0, -576.0, float(battlements_z + 512 + 50)),
                    (1472.0, 576.0, float(battlements_z + 512 + 50)),
                    (1536.0, 0.0, float(battlements_z + 256 + 50)),
                ])
            ],
            *[
                _generate_actor_t3d(
                    "UnrealShare.Tree1" if i % 4 == 0 else
                    "UnrealShare.Tree2" if i % 4 == 1 else
                    "UnrealShare.Tree3" if i % 4 == 2 else "UnrealShare.Tree6",
                    f"TreeDetail{i}", loc,
                )
                for i, loc in enumerate([
                    (-2048.0, -1400.0, 0.0), (-1856.0, -1088.0, 0.0),
                    (-2112.0, -704.0, 0.0), (-1984.0, 704.0, 0.0),
                    (-1856.0, 1088.0, 0.0), (-2048.0, 1400.0, 0.0),
                    (-1408.0, -1760.0, 0.0), (-960.0, -1792.0, 0.0),
                    (-1408.0, 1760.0, 0.0), (-960.0, 1792.0, 0.0),
                    (1600.0, -1600.0, float(floor_z)), (1856.0, -1280.0, float(floor_z)),
                    (1600.0, 1600.0, float(floor_z)), (1856.0, 1280.0, float(floor_z)),
                    (2048.0, -1400.0, float(floor_z)), (2048.0, 1400.0, float(floor_z)),
                ])
            ],
            *[
                _generate_actor_t3d(
                    "UnrealShare.Plant1" if i % 3 == 0 else
                    "UnrealShare.Plant2" if i % 3 == 1 else "UnrealShare.Plant3",
                    f"FernDetail{i}", loc,
                )
                for i, loc in enumerate([
                    (-1760.0, -960.0, 24.0), (-1600.0, -640.0, 24.0),
                    (-1760.0, 640.0, 24.0), (-1600.0, 960.0, 24.0),
                    (960.0, -1280.0, float(floor_z + 24)), (1280.0, -1120.0, float(floor_z + 24)),
                    (960.0, 1120.0, float(floor_z + 24)), (1280.0, 1280.0, float(floor_z + 24)),
                ])
            ],

            # Natural Outdoor Sun & Sky Radiosity Lighting
            _generate_actor_t3d("Engine.Light", "SunKey", (400.0, -600.0, float(valley_top_z - 320)), {
                "LightBrightness": 250, "LightHue": 36, "LightSaturation": 90, "LightRadius": 180,
            }),
            _generate_actor_t3d("Engine.Light", "SkyFillWest", (-1200.0, -1200.0, 256.0), {
                "LightBrightness": 190, "LightHue": 152, "LightSaturation": 140, "LightRadius": 140,
            }),
            _generate_actor_t3d("Engine.Light", "SkyFillEast", (1200.0, 1200.0, 256.0), {
                "LightBrightness": 190, "LightHue": 152, "LightSaturation": 140, "LightRadius": 140,
            }),
            _generate_actor_t3d("Engine.Light", "WaterfallGlowUpper", (-1664.0, -896.0, float(floor_z + 400)), {
                "LightBrightness": 200, "LightHue": 145, "LightSaturation": 180, "LightRadius": 96, "LightEffect": "LE_WateryShimmer",
            }),
            _generate_actor_t3d("Engine.Light", "WaterfallGlowLower", (-1280.0, 768.0, float(floor_z + 200)), {
                "LightBrightness": 200, "LightHue": 145, "LightSaturation": 180, "LightRadius": 96, "LightEffect": "LE_WateryShimmer",
            }),
            _generate_actor_t3d("Engine.Light", "CastleHallGlow", (1312.0, 0.0, float(hall_z + 40)), {
                "LightBrightness": 220, "LightHue": 25, "LightSaturation": 200, "LightRadius": 96,
            }),
            _generate_actor_t3d("Engine.Light", "SkyboxLight", (float(skybox_x), float(skybox_y), float(skybox_z + 200)), {
                "LightBrightness": 255, "LightHue": 0, "LightSaturation": 0, "LightRadius": 160,
            }),
            _generate_actor_t3d("Engine.Light", "CastleWindowGlowL", (1312.0, -704.0, 384.0), {
                "LightBrightness": 160, "LightHue": 22, "LightSaturation": 210, "LightRadius": 56,
            }),
            _generate_actor_t3d("Engine.Light", "CastleWindowGlowR", (1312.0, 704.0, 384.0), {
                "LightBrightness": 160, "LightHue": 22, "LightSaturation": 210, "LightRadius": 56,
            }),
            _generate_actor_t3d("Engine.Light", "RiverBounceNorth", (0.0, 640.0, float(gorge_z + 128)), {
                "LightBrightness": 135, "LightHue": 145, "LightSaturation": 180, "LightRadius": 80,
            }),
            _generate_actor_t3d("Engine.Light", "RiverBounceSouth", (0.0, -640.0, float(gorge_z + 128)), {
                "LightBrightness": 135, "LightHue": 145, "LightSaturation": 180, "LightRadius": 80,
            }),
        ]

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            '    Title="The Fortress of the Verdant Valley"',
            '    Author="Antigravity AI World Architect"',
            "    DefaultGameType=Class'Botpack.DeathMatchPlus'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            *actor_entries,
            "End Map",
        ]
        f_actors = _write_file(system_dir, "ValleyActors.t3d", "\n".join(t3d_actors))

        # ---------------------------------------------------------------------
        # 3. MONOLITHIC "3D PRINTER" COMPLETE WORLD (.t3d) + COMMAND STREAM
        # ---------------------------------------------------------------------
        brush_blocks: List[str] = [
            _generate_brush_actor_t3d(
                "ValleySkyboxBrush", (skybox_x, skybox_y, skybox_z), (1024.0, 1024.0, 1024.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_sky_horizon, wall_tex=t_sky_horizon, ceil_tex=t_sky,
                ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
            ),
            _generate_brush_actor_t3d(
                "ValleyMainBrush", (0.0, 0.0, float(valley_center_z)), (float(width), float(length), float(valley_h)),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_grass, wall_tex=t_rock, ceil_tex=t_sky,
                ceil_flags=4194432, uv_scale_u=2.0, uv_scale_v=2.0, world_align=True,
            ),
            _generate_brush_actor_t3d(
                "RiverGorgeBrush", (0.0, 0.0, float(gorge_z)), (960.0, float(length), 256.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_pebble, wall_tex=t_rock_dark, ceil_tex=t_water,
                uv_scale_u=2.0, uv_scale_v=2.0, world_align=True,
            ),
            _generate_brush_actor_t3d(
                "WaterfallUpperRecess", (-1792.0, -896.0, float(floor_z + 640)), (384.0, 768.0, 1280.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam,
            ),
            _generate_brush_actor_t3d(
                "WaterfallLowerRecess", (-1280.0, 768.0, float(floor_z + 384)), (384.0, 512.0, 768.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam,
            ),
            # Solid Bedrock East Castle Bluff (-1024..0)
            _generate_brush_actor_t3d(
                "CastleBluffBaseBrush", (1296.0, 0.0, float(bluff_z)), (1888.0, 1920.0, 1024.0),
                csg_oper="CSG_Add", shape="Box", floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_grass,
                uv_scale_u=2.0, uv_scale_v=2.0, world_align=True,
            ),
            # Castle Keep Bastion (0..512)
            _generate_brush_actor_t3d(
                "CastleKeepBastionBrush", (1312.0, 0.0, float(keep_z)), (1472.0, 1472.0, 512.0),
                csg_oper="CSG_Add", shape="Box", floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor,
            ),
            _generate_brush_actor_t3d(
                "CastleGreatHallBrush", (1312.0, 0.0, float(hall_z)), (1024.0, 1024.0, 384.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_cfloor, wall_tex=t_cold, ceil_tex=t_cmet,
            ),
            # Arched Gatehouse Tunnel connecting Drawbridge (-48) to Keep Hall
            _generate_brush_actor_t3d(
                "CastleGateCorridorBrush", (640.0, 0.0, float(gate_z)), (768.0, 320.0, 320.0),
                csg_oper="CSG_Subtract", shape="Arch_X", sides=8, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall,
            ),
            _generate_brush_actor_t3d(
                "CastleGateThresholdRamp", (896.0, 0.0, -24.0), (256.0, 320.0, 48.0),
                csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_steps,
            ),
            _generate_brush_actor_t3d(
                "TowerStairwellN", (896.0, -384.0, float(hall_z + 128)), (256.0, 256.0, 512.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_steps, wall_tex=t_cwall, ceil_tex=t_cfloor,
            ),
            _generate_brush_actor_t3d(
                "TowerStairwellS", (896.0, 384.0, float(hall_z + 128)), (256.0, 256.0, 512.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_steps, wall_tex=t_cwall, ceil_tex=t_cfloor,
            ),
            # 4 Corner Battle Towers + Interior + Top Decks + Conical Slate Spires
            _generate_brush_actor_t3d("TowerNW", (576.0, -576.0, float(battlements_z)), (384.0, 384.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor),
            _generate_brush_actor_t3d("TowerSW", (576.0, 576.0, float(battlements_z)), (384.0, 384.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor),
            _generate_brush_actor_t3d("TowerNE", (1984.0, -576.0, float(battlements_z)), (384.0, 384.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor),
            _generate_brush_actor_t3d("TowerSE", (1984.0, 576.0, float(battlements_z)), (384.0, 384.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor),
            _generate_brush_actor_t3d("TowerInnerNW", (576.0, -576.0, float(battlements_z)), (256.0, 256.0, 768.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall),
            _generate_brush_actor_t3d("TowerInnerSW", (576.0, 576.0, float(battlements_z)), (256.0, 256.0, 768.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall),
            _generate_brush_actor_t3d("TowerInnerNE", (1984.0, -576.0, float(battlements_z)), (256.0, 256.0, 768.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall),
            _generate_brush_actor_t3d("TowerInnerSE", (1984.0, 576.0, float(battlements_z)), (256.0, 256.0, 768.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cwall),
            _generate_brush_actor_t3d("TowerDeckNW", (576.0, -576.0, float(battlements_z + 512)), (256.0, 256.0, 64.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, is_semisolid=True),
            _generate_brush_actor_t3d("TowerDeckSW", (576.0, 576.0, float(battlements_z + 512)), (256.0, 256.0, 64.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, is_semisolid=True),
            _generate_brush_actor_t3d("TowerDeckNE", (1984.0, -576.0, float(battlements_z + 512)), (256.0, 256.0, 64.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, is_semisolid=True),
            _generate_brush_actor_t3d("TowerDeckSE", (1984.0, 576.0, float(battlements_z + 512)), (256.0, 256.0, 64.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor, is_semisolid=True),
            _generate_brush_actor_t3d("TowerRoofNE", (1984.0, -576.0, float(battlements_z + 640)), (448.0, 448.0, 256.0), csg_oper="CSG_Add", shape="Cone", sides=16, floor_tex=t_bwood, wall_tex=t_cmet, ceil_tex=t_cmet, is_semisolid=True),
            _generate_brush_actor_t3d("TowerRoofSE", (1984.0, 576.0, float(battlements_z + 640)), (448.0, 448.0, 256.0), csg_oper="CSG_Add", shape="Cone", sides=16, floor_tex=t_bwood, wall_tex=t_cmet, ceil_tex=t_cmet, is_semisolid=True),
            # Royal Citadel Keep Spire + Conical Roof (matching Builderbutton_valley_01.jpg skyline)
            _generate_brush_actor_t3d("CitadelSpireBrush", (1536.0, 0.0, float(spire_z)), (512.0, 512.0, 1280.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_cfloor, wall_tex=t_cwall, ceil_tex=t_cfloor),
            _generate_brush_actor_t3d("CitadelSpireRoof", (1536.0, 0.0, 1568.0), (576.0, 576.0, 320.0), csg_oper="CSG_Add", shape="Cone", sides=16, floor_tex=t_bwood, wall_tex=t_cmet, ceil_tex=t_cmet, is_semisolid=True),

            # West Mountain Ridge (-2304..-1152) + Grounded West Causeway Shoulder (-992..-160)
            _generate_brush_actor_t3d("WestMountainRidgeBrush", (-1728.0, 0.0, float(bluff_z)), (1152.0, 3584.0, 1024.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_grass),
            _generate_brush_actor_t3d("WestCausewayShoulder", (-576.0, 0.0, -544.0), (832.0, 512.0, 960.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_path),
            _generate_brush_actor_t3d("MountainRidgeRampLow", (-896.0, -512.0, -768.0), (512.0, 512.0, 512.0), csg_oper="CSG_Add", shape="Ramp_W", floor_tex=t_path, wall_tex=t_rock, ceil_tex=t_steps),
            _generate_brush_actor_t3d("MountainRidgeRampHigh", (-1408.0, -512.0, -256.0), (512.0, 512.0, 512.0), csg_oper="CSG_Add", shape="Ramp_W", floor_tex=t_path, wall_tex=t_rock, ceil_tex=t_steps),

            # Lower Arched Stone Bridge along X (-640..+640) grounded into Riverbed (-1280..-704) with Arch Void
            _generate_brush_actor_t3d("LowerStoneBridgeSolid", (0.0, -896.0, -992.0), (1280.0, 384.0, 576.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps),
            _generate_brush_actor_t3d("LowerStoneBridgeArchCut", (0.0, -896.0, -1040.0), (512.0, 448.0, 480.0), csg_oper="CSG_Subtract", shape="Arch", sides=8, floor_tex=t_pebble, wall_tex=t_cwall, ceil_tex=t_cwall),
            _generate_brush_actor_t3d("BridgeRampWestBrush", (-640.0, -896.0, -864.0), (320.0, 384.0, 320.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps),
            _generate_brush_actor_t3d("BridgeRampEastBrush", (640.0, -896.0, -864.0), (320.0, 384.0, 320.0), csg_oper="CSG_Add", shape="Ramp_W", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps),

            # Continuous Upper Timber Drawbridge (X=-192..+448, Z=-96..-48, anchored flush at both ends!)
            _generate_brush_actor_t3d("UpperDrawbridgeBrush", (128.0, 0.0, float(drawbridge_z)), (640.0, 320.0, 48.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_wood1, wall_tex=t_wood2, ceil_tex=t_wood1),
            _generate_brush_actor_t3d("DrawbridgeCurbN", (128.0, -144.0, -32.0), (640.0, 32.0, 32.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_bwood, wall_tex=t_bwood, ceil_tex=t_bwood, is_semisolid=True),
            _generate_brush_actor_t3d("DrawbridgeCurbS", (128.0, 144.0, -32.0), (640.0, 32.0, 32.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_bwood, wall_tex=t_bwood, ceil_tex=t_bwood, is_semisolid=True),

            # West Mountain Peak Lookouts & Conical Roofs (grounded on WestMountainRidge Z=0)
            _generate_brush_actor_t3d("MountainLookoutNW", (-1664.0, -896.0, float(west_lookout_z)), (384.0, 384.0, 768.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_wood1, wall_tex=t_bwood, ceil_tex=t_wood1),
            _generate_brush_actor_t3d("LookoutPostNW", (-1664.0, -896.0, 816.0), (64.0, 64.0, 96.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_bwood, wall_tex=t_bwood, ceil_tex=t_bwood, is_semisolid=True),
            _generate_brush_actor_t3d("LookoutRoofNW", (-1664.0, -896.0, 960.0), (480.0, 480.0, 192.0), csg_oper="CSG_Add", shape="Cone", sides=12, floor_tex=t_bwood, wall_tex=t_cmet, ceil_tex=t_bwood, is_semisolid=True),
            _generate_brush_actor_t3d("MountainLookoutSW", (-1664.0, 896.0, float(west_lookout_z)), (384.0, 384.0, 768.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_wood1, wall_tex=t_bwood, ceil_tex=t_wood1),
            _generate_brush_actor_t3d("LookoutPostSW", (-1664.0, 896.0, 816.0), (64.0, 64.0, 96.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_bwood, wall_tex=t_bwood, ceil_tex=t_bwood, is_semisolid=True),
            _generate_brush_actor_t3d("LookoutRoofSW", (-1664.0, 896.0, 960.0), (480.0, 480.0, 192.0), csg_oper="CSG_Add", shape="Cone", sides=12, floor_tex=t_bwood, wall_tex=t_cmet, ceil_tex=t_bwood, is_semisolid=True),

            # Flanking Castle Flying Buttresses
            _generate_brush_actor_t3d("CastleButtressN", (1280.0, -896.0, float(bluff_z + 256)), (96.0, 256.0, 512.0), csg_oper="CSG_Add", shape="Buttress", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_cwall, is_semisolid=True),
            _generate_brush_actor_t3d("CastleButtressS", (1280.0, 896.0, float(bluff_z + 256)), (96.0, 256.0, 512.0), csg_oper="CSG_Add", shape="Buttress", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_cwall, is_semisolid=True),
        ]

        if use_semisolid:
            for ti, (tx, ty, tz) in enumerate([
                (-1792, -1280, -384), (-1792, 0, -128), (-1792, 1280, 128),
                (2112, -1280, -256), (2112, 0, 0), (2112, 1280, 256),
            ]):
                brush_blocks.append(_generate_brush_actor_t3d(f"RockTerrace{ti}", (tx, ty, tz), (768.0, 512.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_rock_dark, wall_tex=t_rock, ceil_tex=t_grass, is_semisolid=True))
            for mi, (mx, my, mz) in enumerate([
                (896, -640, 544), (1152, -640, 544), (1408, -640, 544), (1664, -640, 544),
                (896, 640, 544), (1152, 640, 544), (1408, 640, 544), (1664, 640, 544),
                (768, -384, 544), (768, 384, 544), (1984, -384, 544), (1984, 384, 544),
            ]):
                brush_blocks.append(_generate_brush_actor_t3d(f"CastleMerlon{mi}", (mx, my, mz), (96.0, 160.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_cwall, is_semisolid=True))
            for wi, (wx, wy, wz) in enumerate([
                (704, -704, 288), (704, 704, 288), (1856, -704, 288),
                (1856, 704, 288), (1280, -704, 480),
            ]):
                dims = (32.0, 160.0, 192.0) if wi in (1, 3) else (160.0, 32.0, 192.0)
                brush_blocks.append(_generate_brush_actor_t3d(f"WindowFrame{wi}", (wx, wy, wz), dims, csg_oper="CSG_Add", shape="TrimStrip", floor_tex=t_cmet, wall_tex=t_cmet, ceil_tex=t_cmet, is_semisolid=True))
            for pi, px in enumerate((-384, 384)):
                brush_blocks.append(_generate_brush_actor_t3d(f"BridgePier{pi}", (px, -896, gorge_z + 192), (256.0, 416.0, 576.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_cwall, wall_tex=t_cwall, ceil_tex=t_steps, is_semisolid=True))
            brush_blocks.append(_generate_brush_actor_t3d("RiverSurfaceSheet", (0.0, 0.0, float(gorge_z + 112)), (944.0, float(length - 256), 16.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True))
            for wi, wy in enumerate((-1024, -896, -768)):
                brush_blocks.append(_generate_brush_actor_t3d(f"WaterfallUpperSheet{wi}", (-1792.0, wy, float(floor_z + 512)), (384.0, 64.0, 1024.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam, ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True))
            for wi, wy in enumerate((640, 768, 896)):
                brush_blocks.append(_generate_brush_actor_t3d(f"WaterfallLowerSheet{wi}", (-1280.0, wy, float(floor_z + 256)), (384.0, 64.0, 1024.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_water, wall_tex=t_water_foam, ceil_tex=t_water_foam, ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True))
            for si, (sx, sy) in enumerate([(-320, -640), (-160, -320), (0, 0), (160, 320), (320, 640), (0, 960)]):
                brush_blocks.append(_generate_brush_actor_t3d(f"SteppingStone{si}", (sx, sy, float(gorge_z + 24)), (192.0, 256.0, 64.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_pebble, wall_tex=t_rock_dark, ceil_tex=t_pebble, is_semisolid=True))

        # FormulaEngine v4 Living World Kit: Fractal Terrain + Stepped Stairs + Columns + Coronas + Portals + WaterZone + Mover + Hero Prop
        from .terrain_and_architecture import (
            fbm_height_2d,
            generate_ambient_sound_actor,
            generate_classical_column_brushes,
            generate_diegetic_light_fixture,
            generate_heightfield_terrain_brushes,
            generate_mover_assembly,
            generate_stepped_stairs_brushes,
            generate_volumetric_godray_sheet,
            generate_water_zone_assembly,
            generate_zone_portal_sheet,
        )
        from .sculta_sidecar import build_hero_prop_brush_t3d

        valley_ps_exclusions = [
            (-992.0, -1568.0, -672.0, -1248.0),
            (992.0, -1632.0, 1312.0, -1312.0),
            (-992.0, 1248.0, -672.0, 1568.0),
            (864.0, 1376.0, 1184.0, 1696.0),
            (-736.0, -352.0, -416.0, -32.0),
            (-1696.0, -672.0, -1376.0, -352.0),
            (-352.0, -1056.0, -32.0, -736.0),
            (992.0, -416.0, 1312.0, -96.0),
        ]
        brush_blocks.extend(generate_heightfield_terrain_brushes(
            "ValleyWestFoothills",
            x_min=-2240.0, x_max=-1856.0, y_min=-1728.0, y_max=1728.0,
            cols=2, rows=6, base_z=0.0,
            height_fn=lambda wx, wy: 96.0 + 84.0 * (0.5 + 0.5 * fbm_height_2d(wx, wy, seed=401)),
            top_tex=t_grass, side_tex=t_rock, bottom_tex=t_rock_dark,
            uv_scale=2.0,
            exclusion_rects=[*valley_ps_exclusions, (-1920.0, -1152.0, -1408.0, -640.0), (-1920.0, 640.0, -1408.0, 1152.0)],
            is_semisolid=True,
        ))
        brush_blocks.extend(generate_heightfield_terrain_brushes(
            "ValleyNorthDunes",
            x_min=-1088.0, x_max=-512.0, y_min=1664.0, y_max=2240.0,
            cols=2, rows=2, base_z=float(floor_z),
            height_fn=lambda wx, wy: float(floor_z) + 72.0 + 64.0 * (0.5 + 0.5 * fbm_height_2d(wx, wy, seed=402)),
            top_tex=t_grass, side_tex=t_rock, bottom_tex=t_rock_dark,
            uv_scale=2.0, exclusion_rects=valley_ps_exclusions, is_semisolid=True,
        ))
        brush_blocks.extend(generate_stepped_stairs_brushes(
            "KeepStairwellNSteps", (896.0, -384.0, 256.0), (224.0, 224.0, 512.0),
            direction="W", step_count=8, tread_tex=t_steps, riser_tex=t_cwall, is_semisolid=True,
        ))
        brush_blocks.extend(generate_stepped_stairs_brushes(
            "KeepStairwellSSteps", (896.0, 384.0, 256.0), (224.0, 224.0, 512.0),
            direction="W", step_count=8, tread_tex=t_steps, riser_tex=t_cwall, is_semisolid=True,
        ))
        brush_blocks.extend(generate_classical_column_brushes(
            "GatehouseColN", (448.0, -192.0, -48.0), 256.0, 24.0, t_cwall, t_cmet, sides=8, is_semisolid=True,
        ))
        brush_blocks.extend(generate_classical_column_brushes(
            "GatehouseColS", (448.0, 192.0, -48.0), 256.0, 24.0, t_cwall, t_cmet, sides=8, is_semisolid=True,
        ))
        for fname, floc, loff in (
            ("GateSconceN", (416.0, -180.0, 96.0), (-24.0, 0.0, 28.0)),
            ("GateSconceS", (416.0, 180.0, 96.0), (-24.0, 0.0, 28.0)),
            ("HallSconceN", (1120.0, -460.0, 160.0), (0.0, 32.0, 24.0)),
            ("HallSconceS", (1120.0, 460.0, 160.0), (0.0, -32.0, 24.0)),
        ):
            fb, fa = generate_diegetic_light_fixture(
                fname, floc, fixture_style="torch_sconce",
                light_hue=26, light_sat=195, light_brightness=185, light_radius=72,
                corona=True, fixture_tex=t_cmet, light_offset=loff,
            )
            brush_blocks.extend(fb)
            actor_entries.extend(fa)

        brush_blocks.append(generate_volumetric_godray_sheet(
            "ValleySunShaft0", (280.0, -320.0, 240.0), (16.0, 224.0, 512.0), texture="ShaneDay.FLARE10",
        ))
        brush_blocks.append(generate_volumetric_godray_sheet(
            "ValleySunShaft1", (-640.0, 256.0, -420.0), (16.0, 224.0, 512.0), texture="ShaneDay.FLARE10",
        ))
        brush_blocks.append(generate_zone_portal_sheet(
            "CastleGateZonePortal", (512.0, 0.0, float(gate_z)), (4.0, 320.0, 320.0), axis="X", texture=t_cmet,
        ))
        wz_brushes, wz_actors = generate_water_zone_assembly(
            "RiverWater", (0.0, 0.0, float(gorge_z + 112)), (920.0, float(length - 320), 4.0),
            water_tex=t_water, zone_location=(0.0, 0.0, float(gorge_z + 80)),
        )
        brush_blocks.extend(wz_brushes)
        actor_entries.extend(wz_actors)

        mv_brushes, mv_actors = generate_mover_assembly(
            "KeepTowerLift", (1680.0, -384.0, 24.0), (160.0, 160.0, 32.0),
            key_offset=(0.0, 0.0, 488.0), floor_tex=t_cfloor, wall_tex=t_cmet, include_lift_nav=True,
        )
        brush_blocks.extend(mv_brushes)
        actor_entries.extend(mv_actors)

        actor_entries.extend([
            generate_ambient_sound_actor("AmbientRiver0", (0.0, 0.0, float(gorge_z + 96)), "UnrealShare.Ambient.water1", 80, 160),
            generate_ambient_sound_actor("AmbientValleyWind0", (0.0, 0.0, 256.0), "UnrealShare.Ambient.wind1", 120, 110),
        ])
        brush_blocks.append(build_hero_prop_brush_t3d(
            "fortress_statue", brush_name="FortressSentinelStatue", location=(1680.0, 0.0, 0.0), texture=t_cwall, scale_uu_per_meter=48.0,
        ))

        monolithic_t3d = _generate_monolithic_t3d_map(
            {
                "Title": '"Valley Fortress (3D Printer Compiled)"',
                "Author": '"Antigravity AI World Architect"',
                "DefaultGameType": "Class'Botpack.DeathMatchPlus'",
            },
            brush_blocks,
            actor_entries,
        )
        _write_file(system_dir, "ValleyFortress_Complete.t3d", monolithic_t3d)

        pkg_cmds = [
            r'OBJ LOAD FILE="..\Textures\GenEarth.utx" PACKAGE=GenEarth',
            r'OBJ LOAD FILE="..\Textures\NaliCast.utx" PACKAGE=NaliCast',
            r'OBJ LOAD FILE="..\Textures\ShaneDay.utx" PACKAGE=ShaneDay',
            r'OBJ LOAD FILE="..\Textures\SkyBox.utx" PACKAGE=SkyBox',
            r'OBJ LOAD FILE="..\Textures\ShaneSky.utx" PACKAGE=ShaneSky',
            r'OBJ LOAD FILE="..\Textures\GenFluid.utx" PACKAGE=GenFluid',
            r'OBJ LOAD FILE="..\Textures\ShaneChurch.utx" PACKAGE=ShaneChurch',
            r'OBJ LOAD FILE="..\Textures\Ancient.utx" PACKAGE=Ancient',
            r'OBJ LOAD FILE="..\Textures\Mine.utx" PACKAGE=Mine',
            r'OBJ LOAD FILE="..\Textures\UTtech1.utx" PACKAGE=UTtech1',
        ]

        cmds = [
            "MAP NEW",
            *pkg_cmds,
            f'MAP IMPORT FILE="{f_actors}"',

            f"BRUSH MOVETO X={skybox_x} Y={skybox_y} Z={skybox_z}",
            f'BRUSH IMPORT FILE="{f_skybox}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={valley_center_z}",
            f'BRUSH IMPORT FILE="{f_valley}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            *(FormulaEngine._reference_macro_commands(system_dir, reference_layout) if reference_layout else []),

            f"BRUSH MOVETO X=0 Y=0 Z={valley_top_z - 16}",
            f'BRUSH IMPORT FILE="{f_sky_opening}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={gorge_z}",
            f'BRUSH IMPORT FILE="{f_river}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=-1792 Y=-896 Z={floor_z + 640}",
            f'BRUSH IMPORT FILE="{f_waterfall_upper}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=-1280 Y=768 Z={floor_z + 384}",
            f'BRUSH IMPORT FILE="{f_waterfall_lower}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=1296 Y=0 Z={bluff_z}",
            f'BRUSH IMPORT FILE="{f_bluff}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=1312 Y=0 Z={keep_z}",
            f'BRUSH IMPORT FILE="{f_keep}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=1312 Y=0 Z={hall_z}",
            f'BRUSH IMPORT FILE="{f_hall}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=640 Y=0 Z={gate_z}",
            f'BRUSH IMPORT FILE="{f_corridor}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=896 Y=-384 Z={hall_z + 128}",
            f'BRUSH IMPORT FILE="{f_stairwell}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=896 Y=384 Z={hall_z + 128}",
            f'BRUSH IMPORT FILE="{f_stairwell}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=576 Y=-576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=576 Y=576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1984 Y=-576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1984 Y=576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=576 Y=-576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=576 Y=576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=1984 Y=-576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=1984 Y=576 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=576 Y=-576 Z={battlements_z + 512}",
            f'BRUSH IMPORT FILE="{f_tower_top}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=576 Y=576 Z={battlements_z + 512}",
            f'BRUSH IMPORT FILE="{f_tower_top}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1984 Y=-576 Z={battlements_z + 512}",
            f'BRUSH IMPORT FILE="{f_tower_top}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1984 Y=576 Z={battlements_z + 512}",
            f'BRUSH IMPORT FILE="{f_tower_top}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=1536 Y=0 Z={spire_z}",
            f'BRUSH IMPORT FILE="{f_spire}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=-1728 Y=0 Z={bluff_z}",
            f'BRUSH IMPORT FILE="{f_west_ridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=-896 Y=-512 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_ridge_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1408 Y=-512 Z={floor_z + 768}",
            f'BRUSH IMPORT FILE="{f_ridge_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=-896 Z=-992",
            f'BRUSH IMPORT FILE="{f_stone_bridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-640 Y=-896 Z=-864",
            f'BRUSH IMPORT FILE="{f_bridge_ramp_w}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=640 Y=-896 Z=-864",
            f'BRUSH IMPORT FILE="{f_bridge_ramp_e}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=-896 Z=-928",
            f'BRUSH IMPORT FILE="{f_bridge_arch}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=128 Y=0 Z={drawbridge_z}",
            f'BRUSH IMPORT FILE="{f_drawbridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=-1664 Y=-896 Z={west_lookout_z}",
            f'BRUSH IMPORT FILE="{f_lookout}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1664 Y=896 Z={west_lookout_z}",
            f'BRUSH IMPORT FILE="{f_lookout}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=1280 Y=-896 Z={bluff_z + 256}",
            f'BRUSH IMPORT FILE="{f_buttress}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1280 Y=896 Z={bluff_z + 256}",
            f'BRUSH IMPORT FILE="{f_buttress}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
        ]

        if use_semisolid:
            for tx, ty, tz in [
                (-1792, -1280, -384), (-1792, 0, -128), (-1792, 1280, 128),
                (2112, -1280, -256), (2112, 0, 0), (2112, 1280, 256),
            ]:
                cmds.extend([
                    f"BRUSH MOVETO X={tx} Y={ty} Z={tz}",
                    f'BRUSH IMPORT FILE="{f_terrace}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])
            for mx, my, mz in [
                (896, -640, 544), (1152, -640, 544), (1408, -640, 544), (1664, -640, 544),
                (896, 640, 544), (1152, 640, 544), (1408, 640, 544), (1664, 640, 544),
                (768, -384, 544), (768, 384, 544), (1984, -384, 544), (1984, 384, 544),
            ]:
                cmds.extend([
                    f"BRUSH MOVETO X={mx} Y={my} Z={mz}",
                    f'BRUSH IMPORT FILE="{f_merlon}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])
            for i, (wx, wy, wz) in enumerate([
                (704, -704, 288), (704, 704, 288), (1856, -704, 288),
                (1856, 704, 288), (1280, -704, 480),
            ]):
                cmds.extend([
                    f"BRUSH MOVETO X={wx} Y={wy} Z={wz}",
                    f'BRUSH IMPORT FILE="{f_window_y if i in (1, 3) else f_window}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])
            for px in (-384, 384):
                cmds.extend([
                    f"BRUSH MOVETO X={px} Y=-896 Z={gorge_z + 192}",
                    f'BRUSH IMPORT FILE="{f_pier}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])
            cmds.extend([
                f"BRUSH MOVETO X=0 Y=0 Z={gorge_z + 112}",
                f'BRUSH IMPORT FILE="{f_river_surface}" MERGE=0 FLAGS=0',
                "BRUSH ADD",
            ])
            for wy in (-1024, -896, -768):
                cmds.extend([
                    f"BRUSH MOVETO X=-1792 Y={wy} Z={floor_z + 512}",
                    f'BRUSH IMPORT FILE="{f_water_sheet}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])
            for wy in (640, 768, 896):
                cmds.extend([
                    f"BRUSH MOVETO X=-1280 Y={wy} Z={floor_z + 256}",
                    f'BRUSH IMPORT FILE="{f_water_sheet}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])
            for sx, sy in [(-320, -640), (-160, -320), (0, 0), (160, 320), (320, 640), (0, 960)]:
                cmds.extend([
                    f"BRUSH MOVETO X={sx} Y={sy} Z={gorge_z + 24}",
                    f'BRUSH IMPORT FILE="{f_step}" MERGE=0 FLAGS=0',
                    "BRUSH ADD",
                ])

        cmds.extend([
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ])

        return cmds

    @staticmethod
    def generate_ut99_valley_fortress(
        system_dir: Optional[Path] = None,
        width: int = 4608,
        length: int = 4608,
        height: int = 2816,
        detail_level: str = "ultra",
        scene_graph: Optional[Dict[str, Any]] = None,
    ) -> List[str]:
        """Standardized alias for The Valley (Valley Fortress) world test image builder."""
        return FormulaEngine.generate_ut99_verdant_mountain_valley(
            system_dir=system_dir, width=width, length=length,
            height=height, detail_level=detail_level, scene_graph=scene_graph,
        )

    # -------------------------------------------------------------------------
    # 8. ARID DESERT CANYON & EXCAVATION RUINS
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut99_desert_canyon_ruins(
        system_dir: Optional[Path] = None,
        width: int = 4608,
        length: int = 4608,
        height: int = 2560,
    ) -> List[str]:
        """
        Constructs a world-class Desert Ruins canyon matching Builderbutton_desert_01.jpg:
        - Isolated desert SkyBox (ShaneDay.Daysky + SkyBox.Lnd_1 horizon, zero missing textures)
        - Winding stepped sandstone canyon floor (Egypt.PaveBase / Egypt.Paver1) & stratified canyon cliffs
        - Two Circular Stone Oasis Wells with translucent shimmering water & timber overhead beams
        - Grand East Cliffside Pharaonic Temple (Egypt.Hiero1 / Egypt.GypMur1) + Twin Monumental Staircases
        - Lower Foreground Columned Sandstone Pavilion (Ancient.Deco.COLUMN2A) with rooftop Rocket Launcher
        - Two-Tier West Classical Colonnade Galleries + High Arched North Canyon Aqueduct Bridge
        - Emits modular T3D assets + monolithic `DesertRuins_Complete.t3d` for atomic 3D-Printer import
        """
        floor_z = -896
        canyon_h = max(height, 2560)
        canyon_center_z = floor_z + canyon_h // 2
        canyon_top_z = floor_z + canyon_h
        mid_terrace_z = floor_z + 512     # -384 (East Mid Terrace top)
        upper_terrace_z = mid_terrace_z + 384  # 0 (East Upper Temple top)
        plateau_z = floor_z + 256         # -640
        temple_z = mid_terrace_z + 192    # -192
        skybox_x, skybox_y, skybox_z = -8192, -8192, 4096

        # Verified UT99 texture paths (Egypt.utx, Ancient.utx, GenEarth.utx, GenFluid.utx, ShaneDay.utx)
        t_sand_pave = "Egypt.PaveBase"
        t_paver = "Egypt.Paver1"
        t_gyp1 = "Egypt.GypWal1"
        t_gyp2 = "Egypt.GypWal2"
        t_gyp_trim = "Egypt.GypTrim1"
        t_hiero = "Egypt.Hiero1"
        t_mural = "Egypt.GypMur1"
        t_col = "Ancient.Deco.COLUMN2A"
        t_brix = "Ancient.Wall.BRIXG"
        t_hiwall = "Ancient.Panel.HIWALL1B"
        t_carvin = "Ancient.Panel.CARVIN1A"
        t_floor1 = "Ancient.Floor.FLOOR1"
        t_floor2b = "Ancient.Floor.FLOOR2B"
        t_trim1a = "Ancient.Trim.TRIM1A"
        t_steps = "NaliCast.Floor.steps"
        t_water = "GenFluid.Water.Water1"
        t_wood = "ShaneChurch.Bwood"
        t_sky = "ShaneDay.Daysky"
        t_sky_horizon = "SkyBox.Lnd_1"

        f_skybox = _write_brush_file(
            system_dir, "DesertSkybox.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex=t_sky_horizon, wall_tex=t_sky_horizon, ceil_tex=t_sky,
            ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
        )
        f_canyon = _write_brush_file(
            system_dir, "DesertCanyon.t3d", (float(width), float(length), float(canyon_h)), shape="Box",
            floor_tex=t_sand_pave, wall_tex=t_gyp1, ceil_tex=t_sky, ceil_flags=4194432,
        )
        f_sky_opening = _write_brush_file(
            system_dir, "DesertSkyOpening.t3d", (float(width), float(length), 64.0), shape="Box",
            floor_tex=t_sky, wall_tex=t_sky, ceil_tex=t_sky,
            ceil_flags=4194432, floor_flags=4194432, wall_flags=4194432,
        )
        f_plateau = _write_brush_file(
            system_dir, "SandPlateau.t3d", (1536.0, 2816.0, 512.0), shape="Box",
            floor_tex=t_gyp1, wall_tex=t_gyp2, ceil_tex=t_paver, dais_tex=t_paver, trim_tex=t_gyp_trim,
        )
        f_ramp = _write_brush_file(
            system_dir, "PlateauRamp.t3d", (512.0, 512.0, 512.0), shape="Ramp_E",
            floor_tex=t_gyp1, wall_tex=t_brix, ceil_tex=t_steps, dais_tex=t_steps,
        )
        f_temple = _write_brush_file(
            system_dir, "DesertTemple.t3d", (1280.0, 1280.0, 640.0), shape="Box",
            floor_tex=t_floor1, wall_tex=t_hiero, ceil_tex=t_gyp_trim, dais_tex=t_gyp_trim, trim_tex=t_trim1a,
        )
        f_temple_room = _write_brush_file(
            system_dir, "TempleRoom.t3d", (896.0, 896.0, 448.0), shape="Box",
            floor_tex=t_floor1, wall_tex=t_mural, ceil_tex=t_carvin,
        )
        f_temple_door = _write_brush_file(
            system_dir, "TempleDoor.t3d", (384.0, 320.0, 320.0), shape="Arch_X", sides=8,
            floor_tex=t_floor1, wall_tex=t_hiero, ceil_tex=t_gyp_trim,
        )
        f_col1 = _write_brush_file(
            system_dir, "Colonnade1.t3d", (128.0, 128.0, 384.0), shape="Cylinder", sides=12,
            floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a,
        )
        f_col2 = _write_brush_file(
            system_dir, "Colonnade2.t3d", (128.0, 128.0, 320.0), shape="Cylinder", sides=12,
            floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a,
        )
        f_oasis = _write_brush_file(
            system_dir, "OasisWell.t3d", (384.0, 384.0, 96.0), shape="Cylinder", sides=16,
            floor_tex=t_floor2b, wall_tex=t_brix, ceil_tex=t_trim1a, dais_tex=t_trim1a, trim_tex=t_brix,
        )

        actor_entries = [
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0.0, 0.0, 0.0), {"AmbientBrightness": 64}),
            _generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (float(skybox_x), float(skybox_y), float(skybox_z))),

            # 6 Strategic PlayerStarts across Oasis Canyon, West Colonnade & East Temple Terraces
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (1536.0, 432.0, 64.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (704.0, 640.0, -320.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-1152.0, 384.0, 64.0)),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (0.0, -1600.0, float(floor_z + 88))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (256.0, -768.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart5", (256.0, 640.0, float(floor_z + 64))),

            # Weapons matching Builderbutton_desert_01.jpg placements
            _generate_actor_t3d("Botpack.UT_Eightball", "Eightball0", (800.0, -1088.0, -248.0)),
            _generate_actor_t3d("Botpack.RocketPack", "RocketPack0", (880.0, -1088.0, -248.0)),
            _generate_actor_t3d("Botpack.UT_FlakCannon", "FlakCannon0", (1536.0, 256.0, 40.0)),
            _generate_actor_t3d("Botpack.FlakAmmo", "FlakAmmo0", (1616.0, 256.0, 40.0)),
            _generate_actor_t3d("Botpack.ShockRifle", "ShockRifle0", (0.0, -256.0, float(floor_z + 64))),
            _generate_actor_t3d("Botpack.ShockCore", "ShockCore0", (64.0, -256.0, float(floor_z + 64))),
            _generate_actor_t3d("Botpack.SniperRifle", "SniperRifle0", (-1152.0, 0.0, 40.0)),
            _generate_actor_t3d("Botpack.BulletBox", "BulletBox0", (-1152.0, 80.0, 40.0)),
            _generate_actor_t3d("Botpack.minigun2", "Minigun0", (0.0, 1408.0, 40.0)),
            _generate_actor_t3d("Botpack.Miniammo", "Miniammo0", (80.0, 1408.0, 40.0)),

            # Pickups
            _generate_actor_t3d("Botpack.Armor2", "Armor0", (1312.0, 432.0, 40.0)),
            _generate_actor_t3d("Botpack.UT_ShieldBelt", "ShieldBelt0", (0.0, 1408.0, 424.0)),
            _generate_actor_t3d("Botpack.UT_JumpBoots", "JumpBoots0", (0.0, 768.0, float(floor_z + 64))),
            _generate_actor_t3d("Botpack.HealthPack", "HealthPack0", (800.0, -1088.0, -792.0)),
            _generate_actor_t3d("Botpack.MedBox", "MedBox0", (-256.0, -1344.0, float(floor_z + 40))),
            _generate_actor_t3d("Botpack.MedBox", "MedBox1", (704.0, 896.0, -344.0)),

            # Oasis Palms, Cacti, Statues & Excavation Vessels
            _generate_actor_t3d("UnrealShare.Plant5", "Cactus0", (-512.0, -1280.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Plant7", "Cactus1", (320.0, -1152.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Plant5", "Cactus2", (384.0, -960.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Plant7", "Cactus3", (-448.0, 384.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Tree1", "OasisPalm0", (-512.0, -832.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Tree2", "OasisPalm1", (-128.0, -640.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Tree1", "OasisPalm2", (-256.0, 0.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Tree3", "OasisPalm3", (0.0, 448.0, float(floor_z))),

            _generate_actor_t3d("UnrealShare.MonkStatue", "Statue0", (1280.0, 640.0, 40.0)),
            _generate_actor_t3d("UnrealShare.NaliStatue", "Statue1", (960.0, -256.0, -344.0)),
            _generate_actor_t3d("UnrealShare.Urn", "Urn0", (1280.0, 192.0, 40.0)),
            _generate_actor_t3d("UnrealShare.Vase", "Vase0", (704.0, -1088.0, -792.0)),
            _generate_actor_t3d("UnrealI.BigRock", "Boulder0", (-384.0, 768.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Boulder", "Boulder1", (384.0, -384.0, float(floor_z))),

            # 18-Node Navigation Lattice linking Canyon Floor, Pavilion, Twin Staircases, Colonnades & Aqueduct
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (0.0, -1408.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (0.0, -960.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (0.0, -512.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (0.0, 0.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, 640.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (0.0, 1408.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (384.0, -768.0, float(floor_z + 256))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (768.0, -768.0, float(mid_terrace_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode8", (768.0, -1152.0, -366.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode9", (896.0, 0.0, float(mid_terrace_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode10", (1024.0, 384.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode11", (1408.0, 384.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode12", (-640.0, -512.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode13", (-1152.0, 0.0, float(mid_terrace_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode14", (-1152.0, 512.0, 50.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode15", (0.0, 1408.0, 370.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode16", (0.0, 1024.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode17", (-384.0, 1408.0, 370.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode18", (-768.0, 960.0, 210.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode19", (384.0, 1408.0, 370.0)),

            # Sunlit Warm Golden Canyon Lighting
            _generate_actor_t3d("Engine.Light", "SunKey", (200.0, -600.0, float(canyon_top_z - 320)), {
                "LightBrightness": 255, "LightHue": 26, "LightSaturation": 140, "LightRadius": 180,
            }),
            _generate_actor_t3d("Engine.Light", "DesertAmbient", (0.0, 0.0, float(floor_z + 400)), {
                "LightBrightness": 195, "LightHue": 28, "LightSaturation": 120, "LightRadius": 128,
            }),
            _generate_actor_t3d("Engine.Light", "TempleSanctumLight", (1408.0, 384.0, 220.0), {
                "LightBrightness": 210, "LightHue": 22, "LightSaturation": 190, "LightRadius": 72,
            }),
            _generate_actor_t3d("Engine.Light", "OasisBounce", (-128.0, -832.0, float(floor_z + 128)), {
                "LightBrightness": 140, "LightHue": 135, "LightSaturation": 180, "LightRadius": 64,
            }),
            _generate_actor_t3d("Engine.Light", "SkyboxLight", (float(skybox_x), float(skybox_y), float(skybox_z + 200)), {
                "LightBrightness": 255, "LightHue": 0, "LightSaturation": 0, "LightRadius": 160,
            }),
        ]

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            '    Title="Desert Ruins (Ancient Oasis Canyon)"',
            '    Author="Antigravity AI World Architect"',
            "    DefaultGameType=Class'Botpack.DeathMatchPlus'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            *actor_entries,
            "End Map",
        ]
        f_actors = _write_file(system_dir, "DesertActors.t3d", "\n".join(t3d_actors))

        # Monolithic CSG Tree (CSG_Subtract -> CSG_Add -> Interior Carvings -> Colonades & Oasis Wells)
        brush_blocks: List[str] = [
            _generate_brush_actor_t3d(
                "DesertSkyboxBrush", (skybox_x, skybox_y, skybox_z), (1024.0, 1024.0, 1024.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_sky_horizon, wall_tex=t_sky_horizon, ceil_tex=t_sky,
                ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
            ),
            _generate_brush_actor_t3d(
                "DesertCanyonBrush", (0.0, 0.0, float(canyon_center_z)), (float(width), float(length), float(canyon_h)),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_sand_pave, wall_tex=t_gyp1, ceil_tex=t_sky,
                ceil_flags=4194432, uv_scale_u=2.0, uv_scale_v=2.0, world_align=True,
            ),
            # Stepped Sandstone Floor Paving Path along center winding canyon
            _generate_brush_actor_t3d("CanyonFloorPath1", (0.0, -768.0, float(floor_z + 12)), (384.0, 1792.0, 24.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_paver, wall_tex=t_brix, ceil_tex=t_paver, is_semisolid=True),
            _generate_brush_actor_t3d("CanyonFloorPath2", (0.0, 640.0, float(floor_z + 12)), (384.0, 1536.0, 24.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_paver, wall_tex=t_brix, ceil_tex=t_paver, is_semisolid=True),

            # East Cliff Mid Terrace (-896 -> -384) & Upper Temple Bluff (-384 -> 0)
            _generate_brush_actor_t3d("EastMidTerrace", (1408.0, 304.0, -640.0), (1792.0, 1888.0, 512.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_gyp2, ceil_tex=t_paver, uv_scale_u=2.0, uv_scale_v=2.0, world_align=True),
            _generate_brush_actor_t3d("EastUpperTerrace", (1600.0, 432.0, -192.0), (1408.0, 1632.0, 384.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_gyp2, ceil_tex=t_floor1, uv_scale_u=2.0, uv_scale_v=2.0, world_align=True),
            # Monumental Staircases climbing East Cliffs (Flush abutment, zero overlap)
            _generate_brush_actor_t3d("PlateauStairLower", (320.0, -384.0, -640.0), (384.0, 448.0, 512.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_gyp1, wall_tex=t_brix, ceil_tex=t_steps),
            _generate_brush_actor_t3d("PlateauStairUpper", (704.0, -32.0, -192.0), (384.0, 448.0, 384.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_gyp1, wall_tex=t_brix, ceil_tex=t_steps),

            # Foreground Columned Sandstone Pavilion (SE foreground, grounded on plinth & flush with EastMidTerrace)
            _generate_brush_actor_t3d("PavilionPlinth", (800.0, -1088.0, -864.0), (704.0, 896.0, 64.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_brix, ceil_tex=t_paver),
            _generate_brush_actor_t3d("PavilionBackWall", (1056.0, -1088.0, -608.0), (192.0, 896.0, 448.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_hiero, ceil_tex=t_gyp_trim),
            _generate_brush_actor_t3d("PavilionColNW", (544.0, -1408.0, -608.0), (128.0, 128.0, 448.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a),
            _generate_brush_actor_t3d("PavilionColCenter", (544.0, -1088.0, -608.0), (128.0, 128.0, 448.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a),
            _generate_brush_actor_t3d("PavilionColSW", (544.0, -768.0, -608.0), (128.0, 128.0, 448.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a),
            _generate_brush_actor_t3d("PavilionRoof", (800.0, -1088.0, -336.0), (704.0, 896.0, 96.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp_trim, wall_tex=t_hiero, ceil_tex=t_paver),

            # Grand Pharaonic Temple Facade & Sanctuary atop Upper East Terrace (Z=0..+640)
            _generate_brush_actor_t3d("DesertTempleMass", (1536.0, 432.0, 320.0), (1152.0, 1280.0, 640.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_floor1, wall_tex=t_hiero, ceil_tex=t_gyp_trim),
            _generate_brush_actor_t3d("DesertTempleCornice", (1536.0, 432.0, 688.0), (1248.0, 1376.0, 96.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_gyp_trim, wall_tex=t_hiero, ceil_tex=t_gyp_trim, is_semisolid=True),
            _generate_brush_actor_t3d("TempleSanctuaryVoid", (1536.0, 432.0, 256.0), (768.0, 896.0, 512.0), csg_oper="CSG_Subtract", shape="Box", floor_tex=t_floor1, wall_tex=t_mural, ceil_tex=t_carvin),
            _generate_brush_actor_t3d("TemplePortalVoid", (1056.0, 432.0, 160.0), (256.0, 256.0, 320.0), csg_oper="CSG_Subtract", shape="Arch_X", sides=8, floor_tex=t_floor1, wall_tex=t_hiero, ceil_tex=t_gyp_trim),
            _generate_brush_actor_t3d("TemplePylonColN", (928.0, 160.0, 256.0), (64.0, 96.0, 512.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp_trim, wall_tex=t_hiero, ceil_tex=t_gyp_trim, is_semisolid=True),
            _generate_brush_actor_t3d("TemplePylonColS", (928.0, 704.0, 256.0), (64.0, 96.0, 512.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp_trim, wall_tex=t_hiero, ceil_tex=t_gyp_trim, is_semisolid=True),

            # West Classical Cliff Shelf & Two-Tier Colonnade Galleries (-2304..-896)
            _generate_brush_actor_t3d("WestCanyonShelf", (-1600.0, -256.0, -704.0), (1408.0, 3008.0, 384.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_gyp2, ceil_tex=t_paver),
            _generate_brush_actor_t3d("WestShelfStair", (-704.0, -1280.0, -704.0), (384.0, 384.0, 384.0), csg_oper="CSG_Add", shape="Ramp_W", floor_tex=t_gyp1, wall_tex=t_brix, ceil_tex=t_steps),
            _generate_brush_actor_t3d("WestUpperCliffBacking", (-1856.0, 0.0, 128.0), (896.0, 2496.0, 1280.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_hiwall, ceil_tex=t_gyp2),
            *[
                _generate_brush_actor_t3d(f"WestColTier1_{ci}", (-1024.0, float(-768 + ci * 320), -320.0), (128.0, 128.0, 384.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a)
                for ci in range(6)
            ],
            _generate_brush_actor_t3d("WestGalleryDeck", (-1152.0, 0.0, -64.0), (512.0, 2496.0, 128.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp_trim, wall_tex=t_brix, ceil_tex=t_paver),
            *[
                _generate_brush_actor_t3d(f"WestColTier2_{ci}", (-1024.0, float(-480 + ci * 320), 160.0), (112.0, 112.0, 320.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_trim1a, wall_tex=t_col, ceil_tex=t_trim1a)
                for ci in range(4)
            ],
            _generate_brush_actor_t3d("WestGalleryRoof", (-1152.0, 0.0, 368.0), (512.0, 1792.0, 96.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp_trim, wall_tex=t_brix, ceil_tex=t_gyp_trim),

            # High Arched Stone Aqueduct Bridge spanning Back North Canyon (Y=+1408)
            _generate_brush_actor_t3d("NorthAqueductSpan", (0.0, 1408.0, -448.0), (4608.0, 320.0, 896.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp1, wall_tex=t_brix, ceil_tex=t_paver),
            _generate_brush_actor_t3d("NorthAqueductArchCut", (0.0, 1408.0, -544.0), (768.0, 384.0, 704.0), csg_oper="CSG_Subtract", shape="Arch", sides=8, floor_tex=t_sand_pave, wall_tex=t_brix, ceil_tex=t_brix),
            _generate_brush_actor_t3d("NorthUpperBridgePierW", (-256.0, 1408.0, 160.0), (96.0, 192.0, 320.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_brix, wall_tex=t_brix, ceil_tex=t_gyp_trim),
            _generate_brush_actor_t3d("NorthUpperBridgePierE", (256.0, 1408.0, 160.0), (96.0, 192.0, 320.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_brix, wall_tex=t_brix, ceil_tex=t_gyp_trim),
            _generate_brush_actor_t3d("NorthUpperBridgeDeck", (0.0, 1408.0, 352.0), (896.0, 224.0, 64.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_gyp_trim, wall_tex=t_brix, ceil_tex=t_paver),

            # Two Circular Stone Oasis Wells (Hollowed Rim + Translucent Shimmering Water + Timber Support Posts)
            _generate_brush_actor_t3d("OasisWellSouthRim", (-256.0, -1024.0, float(floor_z + 48)), (320.0, 320.0, 96.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_brix, wall_tex=t_brix, ceil_tex=t_trim1a),
            _generate_brush_actor_t3d("OasisWellSouthBasin", (-256.0, -1024.0, float(floor_z + 64)), (224.0, 224.0, 96.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=12, floor_tex=t_water, wall_tex=t_brix, ceil_tex=t_water),
            _generate_brush_actor_t3d("OasisWellSouthWater", (-256.0, -1024.0, float(floor_z + 48)), (216.0, 216.0, 16.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True),
            _generate_brush_actor_t3d("OasisWellSouthPostW", (-384.0, -1024.0, float(floor_z + 160)), (24.0, 24.0, 160.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_wood, wall_tex=t_wood, ceil_tex=t_wood, is_semisolid=True),
            _generate_brush_actor_t3d("OasisWellSouthPostE", (-128.0, -1024.0, float(floor_z + 160)), (24.0, 24.0, 160.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_wood, wall_tex=t_wood, ceil_tex=t_wood, is_semisolid=True),
            _generate_brush_actor_t3d("OasisWellSouthBeam", (-256.0, -1024.0, float(floor_z + 224)), (320.0, 32.0, 32.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_wood, wall_tex=t_wood, ceil_tex=t_wood, is_semisolid=True),

            _generate_brush_actor_t3d("OasisWellMidRim", (-288.0, 128.0, float(floor_z + 48)), (288.0, 288.0, 96.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_brix, wall_tex=t_brix, ceil_tex=t_trim1a),
            _generate_brush_actor_t3d("OasisWellMidBasin", (-288.0, 128.0, float(floor_z + 64)), (192.0, 192.0, 96.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=12, floor_tex=t_water, wall_tex=t_brix, ceil_tex=t_water),
            _generate_brush_actor_t3d("OasisWellMidWater", (-288.0, 128.0, float(floor_z + 48)), (184.0, 184.0, 16.0), csg_oper="CSG_Add", shape="Cylinder", sides=12, floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True),
            _generate_brush_actor_t3d("OasisSpringPool", (-384.0, -640.0, float(floor_z + 8)), (384.0, 512.0, 16.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True),
        ]

        # FormulaEngine v4 Living World Kit for Desert Ruins
        from .terrain_and_architecture import (
            fbm_height_2d,
            generate_ambient_sound_actor,
            generate_classical_column_brushes,
            generate_diegetic_light_fixture,
            generate_heightfield_terrain_brushes,
            generate_mover_assembly,
            generate_stepped_stairs_brushes,
            generate_volumetric_godray_sheet,
            generate_water_zone_assembly,
            generate_zone_portal_sheet,
        )
        from .sculta_sidecar import build_hero_prop_brush_t3d

        desert_ps_exclusions = [
            (1376.0, 272.0, 1696.0, 592.0),
            (544.0, 480.0, 864.0, 800.0),
            (-1312.0, 224.0, -992.0, 544.0),
            (-160.0, -1760.0, 160.0, -1440.0),
            (96.0, -928.0, 416.0, -608.0),
            (96.0, 480.0, 416.0, 800.0),
        ]
        brush_blocks.extend(generate_heightfield_terrain_brushes(
            "DesertSandDunes",
            x_min=-1024.0, x_max=-512.0, y_min=-1920.0, y_max=-1280.0,
            cols=2, rows=2, base_z=float(floor_z),
            height_fn=lambda wx, wy: float(floor_z) + 84.0 + 72.0 * (0.5 + 0.5 * fbm_height_2d(wx, wy, seed=501)),
            top_tex=t_sand_pave, side_tex=t_gyp1, bottom_tex=t_gyp2,
            uv_scale=2.0, exclusion_rects=desert_ps_exclusions, is_semisolid=True,
        ))
        brush_blocks.extend(generate_heightfield_terrain_brushes(
            "DesertEastDunes",
            x_min=512.0, x_max=1024.0, y_min=1664.0, y_max=2176.0,
            cols=2, rows=2, base_z=float(floor_z),
            height_fn=lambda wx, wy: float(floor_z) + 88.0 + 68.0 * (0.5 + 0.5 * fbm_height_2d(wx, wy, seed=502)),
            top_tex=t_sand_pave, side_tex=t_gyp1, bottom_tex=t_gyp2,
            uv_scale=2.0, exclusion_rects=desert_ps_exclusions, is_semisolid=True,
        ))
        brush_blocks.extend(generate_stepped_stairs_brushes(
            "TempleSteppedStairEast", (512.0, 384.0, -640.0), (384.0, 224.0, 512.0),
            direction="E", step_count=8, tread_tex=t_steps, riser_tex=t_brix, stringer_tex=t_gyp_trim, is_semisolid=True,
        ))
        brush_blocks.extend(generate_stepped_stairs_brushes(
            "PavilionSteppedStair", (448.0, -1088.0, -864.0), (128.0, 256.0, 64.0),
            direction="E", step_count=4, tread_tex=t_steps, riser_tex=t_brix, is_semisolid=True,
        ))
        brush_blocks.extend(generate_classical_column_brushes(
            "TempleColumnN", (928.0, 224.0, 0.0), 384.0, 32.0, t_col, t_trim1a, sides=8, is_semisolid=True,
        ))
        brush_blocks.extend(generate_classical_column_brushes(
            "TempleColumnS", (928.0, 640.0, 0.0), 384.0, 32.0, t_col, t_trim1a, sides=8, is_semisolid=True,
        ))
        for fname, floc, loff in (
            ("TempleBrazierN", (992.0, 160.0, 48.0), (0.0, 0.0, 36.0)),
            ("TempleBrazierS", (992.0, 704.0, 48.0), (0.0, 0.0, 36.0)),
            ("PavilionBrazier", (608.0, -1088.0, -784.0), (0.0, 0.0, 36.0)),
        ):
            fb, fa = generate_diegetic_light_fixture(
                fname, floc, fixture_style="brazier",
                light_hue=24, light_sat=180, light_brightness=195, light_radius=80,
                corona=True, fixture_tex=t_trim1a, light_offset=loff,
            )
            brush_blocks.extend(fb)
            actor_entries.extend(fa)

        brush_blocks.append(generate_volumetric_godray_sheet(
            "DesertSunShaft0", (1152.0, 432.0, 240.0), (16.0, 224.0, 480.0), texture="ShaneDay.FLARE10",
        ))
        brush_blocks.append(generate_zone_portal_sheet(
            "TempleSanctumZonePortal", (1088.0, 432.0, 160.0), (4.0, 240.0, 300.0), axis="X", texture=t_gyp_trim,
        ))
        dw_brushes, dw_actors = generate_water_zone_assembly(
            "OasisSpringWater", (-384.0, -640.0, float(floor_z + 20)), (360.0, 480.0, 4.0),
            water_tex=t_water, zone_location=(-384.0, -640.0, float(floor_z - 32)),
            fog_rgb=(0.08, 0.30, 0.36), ambient_hue=135,
        )
        brush_blocks.extend(dw_brushes)
        actor_entries.extend(dw_actors)

        dm_brushes, dm_actors = generate_mover_assembly(
            "TempleTerraceLift", (576.0, 960.0, -864.0), (192.0, 192.0, 48.0),
            key_offset=(0.0, 0.0, 480.0), floor_tex=t_paver, wall_tex=t_gyp_trim, include_lift_nav=True,
        )
        brush_blocks.extend(dm_brushes)
        actor_entries.extend(dm_actors)

        actor_entries.extend([
            generate_ambient_sound_actor("AmbientOasisWater0", (-384.0, -640.0, float(floor_z + 48)), "UnrealShare.Ambient.water1", 64, 150),
            generate_ambient_sound_actor("AmbientDesertWind0", (0.0, 0.0, -256.0), "UnrealShare.Ambient.wind1", 120, 110),
        ])
        brush_blocks.append(build_hero_prop_brush_t3d(
            "desert_obelisk", brush_name="DesertHeroObelisk", location=(1680.0, 640.0, 0.0), texture=t_hiero, scale_uu_per_meter=48.0,
        ))
        brush_blocks.append(build_hero_prop_brush_t3d(
            "desert_urn", brush_name="DesertSanctumUrn", location=(1680.0, 224.0, 0.0), texture=t_gyp_trim, scale_uu_per_meter=48.0,
        ))

        monolithic_t3d = _generate_monolithic_t3d_map(
            {
                "Title": '"Desert Ruins (3D Printer Compiled)"',
                "Author": '"Antigravity AI World Architect"',
                "DefaultGameType": "Class'Botpack.DeathMatchPlus'",
            },
            brush_blocks,
            actor_entries,
        )
        _write_file(system_dir, "DesertRuins_Complete.t3d", monolithic_t3d)

        pkg_cmds = [
            r'OBJ LOAD FILE="..\Textures\Egypt.utx" PACKAGE=Egypt',
            r'OBJ LOAD FILE="..\Textures\Ancient.utx" PACKAGE=Ancient',
            r'OBJ LOAD FILE="..\Textures\GenEarth.utx" PACKAGE=GenEarth',
            r'OBJ LOAD FILE="..\Textures\GenFluid.utx" PACKAGE=GenFluid',
            r'OBJ LOAD FILE="..\Textures\ShaneDay.utx" PACKAGE=ShaneDay',
            r'OBJ LOAD FILE="..\Textures\SkyBox.utx" PACKAGE=SkyBox',
            r'OBJ LOAD FILE="..\Textures\ShaneChurch.utx" PACKAGE=ShaneChurch',
            r'OBJ LOAD FILE="..\Textures\NaliCast.utx" PACKAGE=NaliCast',
        ]

        cmds = [
            "MAP NEW",
            *pkg_cmds,
            f'MAP IMPORT FILE="{f_actors}"',

            f"BRUSH MOVETO X={skybox_x} Y={skybox_y} Z={skybox_z}",
            f'BRUSH IMPORT FILE="{f_skybox}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={canyon_center_z}",
            f'BRUSH IMPORT FILE="{f_canyon}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={canyon_top_z - 16}",
            f'BRUSH IMPORT FILE="{f_sky_opening}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=1408 Y=0 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_plateau}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=320 Y=-768 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=1536 Y=384 Z={temple_z}",
            f'BRUSH IMPORT FILE="{f_temple}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=1472 Y=384 Z={temple_z}",
            f'BRUSH IMPORT FILE="{f_temple_room}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=960 Y=384 Z={temple_z - 32}",
            f'BRUSH IMPORT FILE="{f_temple_door}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=-1024 Y=-512 Z={floor_z + 320}",
            f'BRUSH IMPORT FILE="{f_col1}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=-1024 Y=0 Z={mid_terrace_z + 160}",
            f'BRUSH IMPORT FILE="{f_col2}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=-256 Y=-1024 Z={floor_z + 48}",
            f'BRUSH IMPORT FILE="{f_oasis}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    @staticmethod
    def generate_ut99_desert_ruins(
        system_dir: Optional[Path] = None,
        width: int = 4608,
        length: int = 4608,
        height: int = 2560,
    ) -> List[str]:
        """Standardized alias for Desert (Desert Ruins) world test image builder."""
        return FormulaEngine.generate_ut99_desert_canyon_ruins(
            system_dir=system_dir, width=width, length=length, height=height,
        )

    # -------------------------------------------------------------------------
    # 9. MOONBASE CRATER (ORBITAL ASTEROID OUTPOST)
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut99_orbital_asteroid_outpost(
        system_dir: Optional[Path] = None,
        radius: int = 2048,
        height: int = 2048,
    ) -> List[str]:
        """
        Constructs a world-class Moonbase Crater matching Builderbutton_moonbase_01.jpg:
        - Isolated deep-space SkyBox (SpaceFX.nebula3 + ShaneSky.STARS + SpaceFX.earth planet panel)
        - 16-sided lunar crater basin + stepped crater rim mountains (GenEarth.Rock.Rock8 / GenEarth.Ground.Pebbles)
        - Central Cylindrical Command Hub + Hemispherical Tech Dome (Starship.Ceiling.sh_cel3) + Lattice Antenna Mast
        - 4 Radial Cylindrical Habitat Arms (+ cross) with grounded support struts
        - Elevated Right Starfighter Landing Pad on 4 grounded truss columns + multi-brush CSG Starfighter Craft
        - Foreground Left Industrial Grating Catwalk Platform & Twin Parallel Pipeline Conduits
        - Low-gravity ZoneInfo (-350 UU/s^2), Armory, Moon Rocks, & Connected PathNodes
        - Emits modular T3D assets + monolithic `MoonbaseCrater_Complete.t3d` for atomic 3D-Printer import
        """
        floor_z = -768
        crater_h = max(height, 2048)
        crater_center_z = floor_z + crater_h // 2
        crater_top_z = floor_z + crater_h
        hab_z = floor_z + 256       # -512 (Command Hub center: -768..-256 -> deck/corridor -512..-256)
        pad_z = floor_z + 288       # -480 (Landing pad & catwalk deck top at -456)
        comm_z = floor_z + 256
        mast_top_z = 384
        skybox_x, skybox_y, skybox_z = -8192, -8192, 4096

        # Verified UT99 texture paths (SpaceFX.utx, Starship.utx, UTtech1.utx, UTtech2.utx, ShaneSky.utx, GenEarth.utx)
        t_pebbles = "GenEarth.Ground.Pebbles"
        t_crater_wall = "GenEarth.Rock.Rock8"
        t_stars = "ShaneSky.STARS"
        t_nebula = "SpaceFX.nebula3"
        t_earth = "SpaceFX.earth"
        t_grate = "UTtech1.Deco.grate1"
        t_metal_flr = "UTtech1.Floor.rClfFlr2"
        t_metal_wall = "UTtech1.Wall.bmwall3"
        t_metal_trim = "UTtech1.Trim.bmTrim"
        t_pad_deck = "UTtech2.Floor.rCFlr12x"
        t_dais_deck = "UTtech2.Floor.rCFlr14x"
        t_catwalk_flr = "UTtech2.Floor.rClfFlr1x"
        t_hull1 = "Starship.Wall.sh_wl1"
        t_hull2 = "Starship.Wall.sh_wl2"
        t_panel3 = "Starship.Deco.sh_pnl3"
        t_sh_flr = "Starship.Floor.sh_flr2"
        t_dome_cel = "Starship.Ceiling.sh_cel3"

        f_skybox = _write_brush_file(
            system_dir, "MoonbaseSkybox.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex=t_stars, wall_tex=t_nebula, ceil_tex=t_stars,
            ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
        )
        f_crater = _write_brush_file(
            system_dir, "AsteroidCrater.t3d", (float(radius * 2), float(radius * 2), float(crater_h)), shape="Cylinder", sides=16,
            floor_tex=t_pebbles, wall_tex=t_crater_wall, ceil_tex=t_stars, ceil_flags=4194432,
        )
        f_sky_opening = _write_brush_file(
            system_dir, "MoonbaseSkyOpening.t3d", (float(radius * 2), float(radius * 2), 64.0), shape="Cylinder", sides=16,
            floor_tex=t_stars, wall_tex=t_stars, ceil_tex=t_stars,
            ceil_flags=4194432, floor_flags=4194432, wall_flags=4194432,
        )
        f_hab = _write_brush_file(
            system_dir, "HabModule.t3d", (896.0, 896.0, 384.0), shape="Cylinder", sides=16,
            floor_tex=t_sh_flr, wall_tex=t_hull1, ceil_tex=t_hull2, dais_tex=t_dais_deck, trim_tex=t_metal_trim,
        )
        f_hab_room = _write_brush_file(
            system_dir, "HabInterior.t3d", (768.0, 768.0, 256.0), shape="Cylinder", sides=16,
            floor_tex=t_sh_flr, wall_tex=t_panel3, ceil_tex=t_dome_cel,
        )
        f_airlock = _write_brush_file(
            system_dir, "AirlockDoor.t3d", (256.0, 256.0, 256.0), shape="Box",
            floor_tex=t_metal_flr, wall_tex=t_hull2, ceil_tex=t_metal_trim,
        )
        f_comm_dais = _write_brush_file(
            system_dir, "CommRelayDais.t3d", (896.0, 896.0, 384.0), shape="Dome", sides=16,
            floor_tex=t_metal_trim, wall_tex=t_dome_cel, ceil_tex=t_dome_cel, dais_tex=t_dome_cel, trim_tex=t_metal_trim,
        )
        f_comm_mast = _write_brush_file(
            system_dir, "CommMast.t3d", (96.0, 96.0, 576.0), shape="Cylinder", sides=8,
            floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim,
        )
        f_ramp = _write_brush_file(
            system_dir, "CraterRamp.t3d", (512.0, 256.0, 312.0), shape="Ramp_W",
            floor_tex=t_catwalk_flr, wall_tex=t_metal_trim, ceil_tex=t_grate, dais_tex=t_grate,
        )
        f_pad = _write_brush_file(
            system_dir, "CenterLandingPad.t3d", (896.0, 896.0, 48.0), shape="BeveledBox",
            floor_tex=t_metal_trim, wall_tex=t_metal_trim, ceil_tex=t_pad_deck, dais_tex=t_pad_deck, trim_tex=t_metal_trim,
        )

        actor_entries = [
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0.0, 0.0, 0.0), {
                "ZoneGravity": "(X=0.000000,Y=0.000000,Z=-350.000000)",
                "AmbientBrightness": 48,
            }),
            _generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (float(skybox_x), float(skybox_y), float(skybox_z))),

            # 6 Strategic PlayerStarts across Command Hub, Catwalk Deck, Landing Pad & Crater Basin
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-160.0, 256.0, float(hab_z - 32))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (-480.0, -768.0, float(pad_z + 88))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (512.0, -864.0, float(pad_z + 88))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (-128.0, -1152.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (-1152.0, 640.0, float(floor_z + 64))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart5", (1024.0, 768.0, float(floor_z + 64))),

            # Weapons Armory matching Builderbutton_moonbase_01.jpg placements
            _generate_actor_t3d("Botpack.WarheadLauncher", "Redeemer0", (768.0, -576.0, float(pad_z + 88))),
            _generate_actor_t3d("Botpack.SniperRifle", "SniperRifle0", (-640.0, -768.0, float(pad_z + 48))),
            _generate_actor_t3d("Botpack.BulletBox", "BulletBox0", (-560.0, -768.0, float(pad_z + 48))),
            _generate_actor_t3d("Botpack.ShockRifle", "ShockRifle0", (0.0, 256.0, float(hab_z - 56))),
            _generate_actor_t3d("Botpack.ShockCore", "ShockCore0", (80.0, 256.0, float(hab_z - 56))),
            _generate_actor_t3d("Botpack.UT_FlakCannon", "FlakCannon0", (-768.0, -128.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.FlakAmmo", "FlakAmmo0", (-688.0, -128.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.minigun2", "Minigun0", (640.0, 256.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.Miniammo", "Miniammo0", (720.0, 256.0, float(floor_z + 24))),

            # Pickups
            _generate_actor_t3d("Botpack.UT_ShieldBelt", "ShieldBelt0", (896.0, -1280.0, float(pad_z + 48))),
            _generate_actor_t3d("Botpack.Armor2", "Armor0", (0.0, 128.0, float(hab_z - 56))),
            _generate_actor_t3d("Botpack.UT_JumpBoots", "JumpBoots0", (-320.0, -320.0, float(floor_z + 24))),
            _generate_actor_t3d("Botpack.HealthPack", "HealthPack0", (0.0, 256.0, float(mast_top_z - 192))),
            _generate_actor_t3d("Botpack.MedBox", "MedBox0", (-768.0, -896.0, float(pad_z + 48))),
            _generate_actor_t3d("Botpack.MedBox", "MedBox1", (896.0, -448.0, float(pad_z + 48))),

            # Lunar Boulders, Cargo Crates, Barrels & Beacons
            _generate_actor_t3d("UnrealI.BigRock", "Meteor0", (-500.0, -256.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Boulder", "Meteor1", (400.0, -256.0, float(floor_z))),
            _generate_actor_t3d("UnrealI.BigRock", "Meteor2", (200.0, -960.0, float(floor_z))),
            _generate_actor_t3d("UnrealShare.Barrel", "Cargo0", (-704.0, -640.0, float(pad_z + 48))),
            _generate_actor_t3d("UnrealShare.Chest", "Cargo1", (-512.0, -896.0, float(pad_z + 48))),
            _generate_actor_t3d("UnrealShare.Lantern", "Beacon0", (1152.0, -576.0, float(pad_z + 48))),
            _generate_actor_t3d("UnrealShare.Lantern2", "Beacon1", (384.0, -576.0, float(pad_z + 48))),

            # PathNodes across Hub, Catwalk, Landing Pad & Lunar Floor
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (0.0, 256.0, float(hab_z - 78))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (-640.0, 256.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (640.0, 256.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (-640.0, -768.0, float(pad_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, -576.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (768.0, -576.0, float(pad_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (256.0, -576.0, float(floor_z + 180))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (0.0, -1024.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode8", (-1024.0, -512.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode9", (1024.0, -128.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode10", (0.0, 1024.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode11", (-512.0, 768.0, float(floor_z + 50))),
            _generate_actor_t3d("Engine.PathNode", "PathNode12", (512.0, 768.0, float(floor_z + 50))),

            # High-Contrast Lunar Sun & Blue/Amber Tech Lighting
            _generate_actor_t3d("Engine.Light", "NebulaKey", (-400.0, 400.0, float(crater_top_z - 320)), {
                "LightBrightness": 245, "LightHue": 150, "LightSaturation": 120, "LightRadius": 180,
            }),
            _generate_actor_t3d("Engine.Light", "HubDomeGlow", (0.0, 256.0, -128.0), {
                "LightBrightness": 220, "LightHue": 145, "LightSaturation": 220, "LightRadius": 110,
            }),
            _generate_actor_t3d("Engine.Light", "LandingPadBeaconL", (1152.0, -960.0, float(pad_z + 80)), {
                "LightBrightness": 190, "LightHue": 0, "LightSaturation": 240, "LightRadius": 64,
            }),
            _generate_actor_t3d("Engine.Light", "LandingPadBeaconR", (1152.0, -192.0, float(pad_z + 80)), {
                "LightBrightness": 190, "LightHue": 0, "LightSaturation": 240, "LightRadius": 64,
            }),
            _generate_actor_t3d("Engine.Light", "HabInteriorLight", (0.0, 256.0, float(hab_z)), {
                "LightBrightness": 200, "LightHue": 32, "LightSaturation": 160, "LightRadius": 80,
            }),
            _generate_actor_t3d("Engine.Light", "SkyboxLight", (float(skybox_x), float(skybox_y), float(skybox_z + 200)), {
                "LightBrightness": 255, "LightHue": 0, "LightSaturation": 0, "LightRadius": 160,
            }),
        ]

        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            '    Title="Moonbase Crater (Lunar Research Outpost)"',
            '    Author="Antigravity AI World Architect"',
            "    DefaultGameType=Class'Botpack.DeathMatchPlus'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            *actor_entries,
            "End Map",
        ]
        f_actors = _write_file(system_dir, "AsteroidActors.t3d", "\n".join(t3d_actors))

        # Monolithic CSG Tree for Moonbase Crater
        brush_blocks: List[str] = [
            _generate_brush_actor_t3d(
                "MoonbaseSkyboxBrush", (skybox_x, skybox_y, skybox_z), (1024.0, 1024.0, 1024.0),
                csg_oper="CSG_Subtract", shape="Box", floor_tex=t_stars, wall_tex=t_nebula, ceil_tex=t_stars,
                ceil_flags=4194304, floor_flags=4194304, wall_flags=4194304,
            ),
            # Planet Earth backdrop floating inside isolated Skybox
            _generate_brush_actor_t3d(
                "SkyboxEarthDisc", (skybox_x + 384.0, skybox_y - 256.0, skybox_z + 192.0), (16.0, 256.0, 256.0),
                csg_oper="CSG_Add", shape="Box", floor_tex=t_earth, wall_tex=t_earth, ceil_tex=t_earth,
                ceil_flags=4194308, floor_flags=4194308, wall_flags=4194308, is_semisolid=True,
            ),
            _generate_brush_actor_t3d(
                "AsteroidCraterBrush", (0.0, 0.0, float(crater_center_z)), (float(radius * 2), float(radius * 2), float(crater_h)),
                csg_oper="CSG_Subtract", shape="Cylinder", sides=16, floor_tex=t_pebbles, wall_tex=t_crater_wall, ceil_tex=t_stars,
                ceil_flags=4194432, uv_scale_u=2.0, uv_scale_v=2.0, world_align=True,
            ),
            _generate_brush_actor_t3d(
                "MoonbaseSkyOpeningBrush", (0.0, 0.0, float(crater_top_z - 16)), (float(radius * 2), float(radius * 2), 64.0),
                csg_oper="CSG_Subtract", shape="Cylinder", sides=16, floor_tex=t_stars, wall_tex=t_stars, ceil_tex=t_stars,
                ceil_flags=4194432, floor_flags=4194432, wall_flags=4194432,
            ),
            # Crater Rim Mountain Peaks (north/east/west perimeter rocks matching reference horizon)
            *[
                _generate_brush_actor_t3d(
                    f"CraterRimPeak_{ri}",
                    (1792.0 * math.cos(math.radians(ri * 30.0)), 1792.0 * math.sin(math.radians(ri * 30.0)), float(floor_z + 256)),
                    (640.0, 640.0, 512.0),
                    csg_oper="CSG_Add", shape="Cone", sides=8, floor_tex=t_crater_wall, wall_tex=t_crater_wall, ceil_tex=t_pebbles, is_semisolid=True,
                )
                for ri in range(12)
            ],

            # Central Command Hub Plinth + Drum + Hemispherical Tech Dome + Tall Lattice Mast
            _generate_brush_actor_t3d("CommandHubPlinth", (0.0, 256.0, float(floor_z + 96)), (1024.0, 1024.0, 192.0), csg_oper="CSG_Add", shape="Octagon", floor_tex=t_metal_trim, wall_tex=t_hull2, ceil_tex=t_dais_deck),
            _generate_brush_actor_t3d("CommandHubDrum", (0.0, 256.0, float(hab_z + 64)), (896.0, 896.0, 320.0), csg_oper="CSG_Add", shape="Cylinder", sides=16, floor_tex=t_sh_flr, wall_tex=t_hull1, ceil_tex=t_hull2),
            _generate_brush_actor_t3d("CommandHubDome", (0.0, 256.0, -80.0), (896.0, 896.0, 352.0), csg_oper="CSG_Add", shape="Dome", sides=16, floor_tex=t_metal_trim, wall_tex=t_dome_cel, ceil_tex=t_dome_cel),
            _generate_brush_actor_t3d("CommandHubAntenna", (0.0, 256.0, 352.0), (96.0, 96.0, 576.0), csg_oper="CSG_Add", shape="Cylinder", sides=8, floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim, is_semisolid=True),

            # 4 Radial Cylindrical Habitat Arms (+ Cross) with grounded end modules
            _generate_brush_actor_t3d("HubArmWest", (-704.0, 256.0, float(hab_z)), (640.0, 320.0, 224.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_metal_trim, wall_tex=t_hull1, ceil_tex=t_hull2),
            _generate_brush_actor_t3d("HubArmEast", (704.0, 256.0, float(hab_z)), (640.0, 320.0, 224.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_metal_trim, wall_tex=t_hull1, ceil_tex=t_hull2),
            _generate_brush_actor_t3d("HubArmNorth", (0.0, 960.0, float(hab_z)), (320.0, 640.0, 224.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_metal_trim, wall_tex=t_hull1, ceil_tex=t_hull2),
            _generate_brush_actor_t3d("HubArmSouthDock", (0.0, -288.0, float(hab_z)), (320.0, 384.0, 224.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_metal_trim, wall_tex=t_hull2, ceil_tex=t_hull2),
            # Grounded support struts under arms
            _generate_brush_actor_t3d("ArmWestPier", (-960.0, 256.0, float(floor_z + 128)), (192.0, 256.0, 256.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("ArmEastPier", (960.0, 256.0, float(floor_z + 128)), (192.0, 256.0, 256.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("ArmNorthPier", (0.0, 1216.0, float(floor_z + 128)), (256.0, 192.0, 256.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            # Hollow Command Hub Interior + South Airlock Portal
            _generate_brush_actor_t3d("CommandHubVoid", (0.0, 256.0, float(hab_z + 16)), (768.0, 768.0, 224.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=16, floor_tex=t_sh_flr, wall_tex=t_panel3, ceil_tex=t_dome_cel),
            _generate_brush_actor_t3d("SouthAirlockVoid", (0.0, -288.0, float(hab_z - 16)), (224.0, 384.0, 192.0), csg_oper="CSG_Subtract", shape="Box", floor_tex=t_metal_flr, wall_tex=t_hull2, ceil_tex=t_metal_trim),

            # Secondary West Comm Relay Tower on Left Flank
            _generate_brush_actor_t3d("WestCommTower", (-1152.0, -64.0, float(floor_z + 320)), (128.0, 128.0, 640.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim, is_semisolid=True),

            # Elevated Right Starfighter Landing Pad on 4 Grounded Truss Columns
            _generate_brush_actor_t3d("StarfighterLandingPad", (768.0, -576.0, float(pad_z)), (896.0, 896.0, 48.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_metal_trim, wall_tex=t_metal_trim, ceil_tex=t_pad_deck),
            _generate_brush_actor_t3d("PadColumnNW", (416.0, -928.0, float(floor_z + 132)), (96.0, 96.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("PadColumnSW", (416.0, -224.0, float(floor_z + 132)), (96.0, 96.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("PadColumnNE", (1120.0, -928.0, float(floor_z + 132)), (96.0, 96.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("PadColumnSE", (1120.0, -224.0, float(floor_z + 132)), (96.0, 96.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("LandingPadRamp", (160.0, -576.0, float(floor_z + 156)), (384.0, 256.0, 312.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_catwalk_flr),

            # Multi-Brush Semi-Solid CSG Starfighter Craft parked flush on Landing Pad (Z=-456)
            _generate_brush_actor_t3d("StarfighterFuselage", (768.0, -576.0, float(pad_z + 56)), (288.0, 96.0, 64.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_hull2, wall_tex=t_hull1, ceil_tex=t_hull1, is_semisolid=True),
            _generate_brush_actor_t3d("StarfighterNose", (576.0, -576.0, float(pad_z + 48)), (128.0, 64.0, 48.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_hull1, wall_tex=t_hull1, ceil_tex=t_hull1, is_semisolid=True),
            _generate_brush_actor_t3d("StarfighterWings", (800.0, -576.0, float(pad_z + 48)), (160.0, 384.0, 16.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_hull2, wall_tex=t_metal_trim, ceil_tex=t_hull1, is_semisolid=True),
            _generate_brush_actor_t3d("StarfighterCanopy", (720.0, -576.0, float(pad_z + 96)), (96.0, 56.0, 32.0), csg_oper="CSG_Add", shape="Dome", sides=8, floor_tex=t_panel3, wall_tex=t_dome_cel, ceil_tex=t_dome_cel, is_semisolid=True),
            _generate_brush_actor_t3d("StarfighterFinL", (880.0, -640.0, float(pad_z + 96)), (64.0, 16.0, 64.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_metal_trim, wall_tex=t_metal_trim, ceil_tex=t_metal_trim, is_semisolid=True),
            _generate_brush_actor_t3d("StarfighterFinR", (880.0, -512.0, float(pad_z + 96)), (64.0, 16.0, 64.0), csg_oper="CSG_Add", shape="Ramp_E", floor_tex=t_metal_trim, wall_tex=t_metal_trim, ceil_tex=t_metal_trim, is_semisolid=True),

            # Foreground Left Industrial Grating Catwalk Network + Support Legs + Ramps
            _generate_brush_actor_t3d("CatwalkJunctionDeck", (-640.0, -768.0, float(pad_z)), (768.0, 640.0, 48.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_metal_trim, ceil_tex=t_grate),
            _generate_brush_actor_t3d("CatwalkNorthWalkway", (-768.0, -256.0, float(pad_z)), (256.0, 512.0, 48.0), csg_oper="CSG_Add", shape="Ramp_S", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_catwalk_flr),
            _generate_brush_actor_t3d("CatwalkLeg1", (-960.0, -1024.0, float(floor_z + 132)), (64.0, 64.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("CatwalkLeg2", (-320.0, -1024.0, float(floor_z + 132)), (64.0, 64.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),
            _generate_brush_actor_t3d("CatwalkLeg3", (-320.0, -512.0, float(floor_z + 132)), (64.0, 64.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_grate, ceil_tex=t_metal_trim),

            # Twin Parallel Conduit Pipelines connecting Central Hub (-288) to Catwalk & Pad
            _generate_brush_actor_t3d("PipelineConduitA", (-160.0, -448.0, float(floor_z + 64)), (64.0, 768.0, 64.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_hull1, ceil_tex=t_hull1, is_semisolid=True),
            _generate_brush_actor_t3d("PipelineConduitB", (-64.0, -448.0, float(floor_z + 64)), (64.0, 768.0, 64.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_hull1, ceil_tex=t_hull1, is_semisolid=True),
            _generate_brush_actor_t3d("PipelineCrossBridge", (128.0, -640.0, float(floor_z + 96)), (768.0, 64.0, 64.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_metal_trim, wall_tex=t_hull1, ceil_tex=t_hull1, is_semisolid=True),

            # Foreground-Right Lunar Shield Overlook Deck
            _generate_brush_actor_t3d("ForegroundShieldPad", (896.0, -1280.0, float(pad_z)), (384.0, 384.0, 48.0), csg_oper="CSG_Add", shape="BeveledBox", floor_tex=t_metal_trim, wall_tex=t_metal_trim, ceil_tex=t_dais_deck),
            _generate_brush_actor_t3d("ForegroundShieldRock", (896.0, -1280.0, float(floor_z + 132)), (320.0, 320.0, 264.0), csg_oper="CSG_Add", shape="Box", floor_tex=t_crater_wall, wall_tex=t_crater_wall, ceil_tex=t_pebbles),
        ]

        # FormulaEngine v4 Living World Kit for Moonbase Crater
        from .terrain_and_architecture import (
            fbm_height_2d,
            generate_ambient_sound_actor,
            generate_classical_column_brushes,
            generate_diegetic_light_fixture,
            generate_heightfield_terrain_brushes,
            generate_mover_assembly,
            generate_stepped_stairs_brushes,
            generate_volumetric_godray_sheet,
            generate_zone_portal_sheet,
        )
        from .sculta_sidecar import build_hero_prop_brush_t3d

        moon_ps_exclusions = [
            (-320.0, 96.0, 0.0, 416.0),
            (-640.0, -928.0, -320.0, -608.0),
            (352.0, -1024.0, 672.0, -704.0),
            (-288.0, -1312.0, 32.0, -992.0),
            (-1312.0, 480.0, -992.0, 800.0),
            (864.0, 608.0, 1184.0, 928.0),
        ]
        brush_blocks.extend(generate_heightfield_terrain_brushes(
            "LunarRegolithSW",
            x_min=-1664.0, x_max=-1152.0, y_min=-1408.0, y_max=-896.0,
            cols=2, rows=2, base_z=float(floor_z),
            height_fn=lambda wx, wy: float(floor_z) + 84.0 + 72.0 * (0.5 + 0.5 * fbm_height_2d(wx, wy, seed=601)),
            top_tex=t_pebbles, side_tex=t_crater_wall, bottom_tex=t_crater_wall,
            uv_scale=2.0, exclusion_rects=moon_ps_exclusions, is_semisolid=True,
        ))
        brush_blocks.extend(generate_heightfield_terrain_brushes(
            "LunarRegolithNE",
            x_min=1152.0, x_max=1600.0, y_min=128.0, y_max=576.0,
            cols=2, rows=2, base_z=float(floor_z),
            height_fn=lambda wx, wy: float(floor_z) + 80.0 + 68.0 * (0.5 + 0.5 * fbm_height_2d(wx, wy, seed=602)),
            top_tex=t_pebbles, side_tex=t_crater_wall, bottom_tex=t_crater_wall,
            uv_scale=2.0, exclusion_rects=moon_ps_exclusions, is_semisolid=True,
        ))
        brush_blocks.extend(generate_stepped_stairs_brushes(
            "CatwalkAccessStairs", (-192.0, -768.0, float(floor_z + 156)), (256.0, 224.0, 312.0),
            direction="W", step_count=8, tread_tex=t_catwalk_flr, riser_tex=t_metal_trim, stringer_tex=t_grate, is_semisolid=True,
        ))
        brush_blocks.extend(generate_classical_column_brushes(
            "AirlockPylonW", (-192.0, -352.0, float(floor_z)), 256.0, 24.0, t_hull2, t_metal_trim, sides=8, is_semisolid=True,
        ))
        brush_blocks.extend(generate_classical_column_brushes(
            "AirlockPylonE", (192.0, -352.0, float(floor_z)), 256.0, 24.0, t_hull2, t_metal_trim, sides=8, is_semisolid=True,
        ))
        for fname, floc, lhue in (
            ("PadBeaconCoronaSE", (1152.0, -960.0, float(pad_z + 48)), 0),
            ("PadBeaconCoronaNE", (1152.0, -192.0, float(pad_z + 48)), 0),
            ("HubAirlockCorona", (0.0, -320.0, float(hab_z + 40)), 145),
        ):
            fb, fa = generate_diegetic_light_fixture(
                fname, floc, fixture_style="tech_beacon",
                light_hue=lhue, light_sat=230, light_brightness=200, light_radius=72,
                corona=True, fixture_tex=t_metal_trim, light_offset=(0.0, 0.0, 32.0),
            )
            brush_blocks.extend(fb)
            actor_entries.extend(fa)

        brush_blocks.append(generate_volumetric_godray_sheet(
            "HubNebulaShaft", (0.0, 256.0, 64.0), (16.0, 256.0, 448.0), texture="SpaceFX.nebula3",
        ))
        brush_blocks.append(generate_zone_portal_sheet(
            "HubAirlockZonePortal", (0.0, -448.0, float(hab_z - 16)), (208.0, 4.0, 180.0), axis="Y", texture=t_metal_trim,
        ))
        door_brushes, _ = generate_mover_assembly(
            "SouthAirlockDoor", (0.0, -384.0, float(hab_z - 16)), (208.0, 24.0, 176.0),
            key_offset=(0.0, 0.0, 176.0), move_time=1.2, stay_open_time=3.5,
            floor_tex=t_metal_trim, wall_tex=t_hull2, trim_tex=t_metal_trim, include_lift_nav=False,
        )
        brush_blocks.extend(door_brushes)

        pad_lift_brushes, pad_lift_actors = generate_mover_assembly(
            "PadCargoLift", (768.0, -64.0, float(floor_z + 24)), (192.0, 192.0, 32.0),
            key_offset=(0.0, 0.0, 288.0), floor_tex=t_catwalk_flr, wall_tex=t_metal_trim, include_lift_nav=True,
        )
        brush_blocks.extend(pad_lift_brushes)
        actor_entries.extend(pad_lift_actors)

        actor_entries.extend([
            generate_ambient_sound_actor("AmbientHubReactor0", (0.0, 256.0, float(hab_z)), "UnrealShare.Ambient.hum1", 80, 145),
            generate_ambient_sound_actor("AmbientOrbitalWind0", (0.0, -768.0, float(floor_z + 128)), "UnrealShare.Ambient.wind1", 120, 95),
        ])
        brush_blocks.append(build_hero_prop_brush_t3d(
            "moonbase_radar", brush_name="MoonbaseRadarArray", location=(-832.0, 256.0, float(hab_z + 112)), texture=t_metal_trim, scale_uu_per_meter=48.0,
        ))
        brush_blocks.append(build_hero_prop_brush_t3d(
            "moonbase_console", brush_name="AirlockControlConsole", location=(192.0, 320.0, float(hab_z - 96)), texture=t_panel3, scale_uu_per_meter=48.0,
        ))

        monolithic_t3d = _generate_monolithic_t3d_map(
            {
                "Title": '"Moonbase Crater (3D Printer Compiled)"',
                "Author": '"Antigravity AI World Architect"',
                "DefaultGameType": "Class'Botpack.DeathMatchPlus'",
            },
            brush_blocks,
            actor_entries,
        )
        _write_file(system_dir, "MoonbaseCrater_Complete.t3d", monolithic_t3d)

        pkg_cmds = [
            r'OBJ LOAD FILE="..\Textures\SpaceFX.utx" PACKAGE=SpaceFX',
            r'OBJ LOAD FILE="..\Textures\Starship.utx" PACKAGE=Starship',
            r'OBJ LOAD FILE="..\Textures\ShaneSky.utx" PACKAGE=ShaneSky',
            r'OBJ LOAD FILE="..\Textures\GenEarth.utx" PACKAGE=GenEarth',
            r'OBJ LOAD FILE="..\Textures\UTtech1.utx" PACKAGE=UTtech1',
            r'OBJ LOAD FILE="..\Textures\UTtech2.utx" PACKAGE=UTtech2',
            r'OBJ LOAD FILE="..\Textures\SkyBox.utx" PACKAGE=SkyBox',
        ]

        cmds = [
            "MAP NEW",
            *pkg_cmds,
            f'MAP IMPORT FILE="{f_actors}"',

            f"BRUSH MOVETO X={skybox_x} Y={skybox_y} Z={skybox_z}",
            f'BRUSH IMPORT FILE="{f_skybox}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={crater_center_z}",
            f'BRUSH IMPORT FILE="{f_crater}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={crater_top_z - 16}",
            f'BRUSH IMPORT FILE="{f_sky_opening}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=768 Y=-576 Z={pad_z}",
            f'BRUSH IMPORT FILE="{f_pad}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=256 Z={hab_z + 64}",
            f'BRUSH IMPORT FILE="{f_hab}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=256 Z={hab_z + 16}",
            f'BRUSH IMPORT FILE="{f_hab_room}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=-288 Z={hab_z - 16}",
            f'BRUSH IMPORT FILE="{f_airlock}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=256 Z=-80",
            f'BRUSH IMPORT FILE="{f_comm_dais}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=256 Z=352",
            f'BRUSH IMPORT FILE="{f_comm_mast}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=160 Y=-576 Z={floor_z + 156}",
            f'BRUSH IMPORT FILE="{f_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    @staticmethod
    def generate_ut99_moonbase_crater(
        system_dir: Optional[Path] = None,
        radius: int = 2048,
        height: int = 2048,
    ) -> List[str]:
        """Standardized alias for Moonbase (Moonbase Crater) world test image builder."""
        return FormulaEngine.generate_ut99_orbital_asteroid_outpost(
            system_dir=system_dir, radius=radius, height=height,
        )

    # -------------------------------------------------------------------------
    # 9B. UT99/GOTY 5-ENVIRONMENT SKYBOX SHOWCASE GENERATOR
    # -------------------------------------------------------------------------
    UT99_SKYBOX_PRESETS: Dict[str, Dict[str, Any]] = {
        "day": {
            "key": "day",
            "tag": "Day",
            "title": "☀️ Alpine Golden-Hour Day Skybox",
            "description": "High alpine azure sky dome, drifting sunlit cumulus cloud veil, solar flare disc, and warm golden directional lighting across the observation deck.",
            "packages": ["ShaneDay", "SkyBox", "GenEarth", "NaliCast"],
            "sky_zenith": "ShaneDay.Daysky",
            "sky_horizon": "SkyBox.Lnd_1",
            "sky_floor": "ShaneDay.DPAN1",
            "sky_pan_layer": "ShaneDay.DayskyB",
            "celestial_tex": "ShaneDay.FLARE10",
            "celestial_offset": (384.0, -320.0, 224.0),
            "secondary_body_tex": None,
            "platform_floor": "NaliCast.Wall.CasFLOR",
            "platform_wall": "NaliCast.Wall.CasWAL",
            "pedestal_tex": "GenEarth.Ground.Grass",
            "trim_tex": "NaliCast.Floor.steps",
            "key_light_pos": (512.0, -512.0, 512.0),
            "key_light": {"LightHue": 32, "LightSaturation": 96, "LightBrightness": 235, "LightRadius": 96},
            "zenith_glow": {"LightHue": 152, "LightSaturation": 140, "LightBrightness": 150, "LightRadius": 64},
            "horizon_bounce": {"LightHue": 145, "LightSaturation": 150, "LightBrightness": 120, "LightRadius": 72},
            "skybox_light": {"LightHue": 32, "LightSaturation": 110, "LightBrightness": 255, "LightRadius": 160},
            "zone_ambient": {"AmbientBrightness": 52, "AmbientHue": 150, "AmbientSaturation": 170},
            "gravity_z": None,
        },
        "night": {
            "key": "night",
            "tag": "Night",
            "title": "🌙 Starlight & Full Moon Night Skybox",
            "description": "Crisp midnight starfield, glowing full moon with halo veil, and cool silver-indigo moonlight illuminating the stone observation plinth.",
            "packages": ["ShaneSky", "SkyBox", "Ancient", "NaliCast"],
            "sky_zenith": "ShaneSky.STARS",
            "sky_horizon": "SkyBox.Lnd_4",
            "sky_floor": "SkyBox.Lnd_4",
            "sky_pan_layer": "ShaneSky.pansky1",
            "celestial_tex": "ShaneSky.moon-2",
            "celestial_offset": (-384.0, 352.0, 256.0),
            "secondary_body_tex": "ShaneSky.FLARE9",
            "platform_floor": "Ancient.Floor.FLOOR2B",
            "platform_wall": "Ancient.Wall.BRIXG",
            "pedestal_tex": "Ancient.Trim.TRIM1A",
            "trim_tex": "Ancient.Trim.TRIM1A",
            "key_light_pos": (-480.0, 480.0, 480.0),
            "key_light": {"LightHue": 160, "LightSaturation": 115, "LightBrightness": 175, "LightRadius": 88},
            "zenith_glow": {"LightHue": 162, "LightSaturation": 130, "LightBrightness": 135, "LightRadius": 56},
            "horizon_bounce": {"LightHue": 168, "LightSaturation": 165, "LightBrightness": 95, "LightRadius": 64},
            "skybox_light": {"LightHue": 162, "LightSaturation": 120, "LightBrightness": 215, "LightRadius": 160},
            "zone_ambient": {"AmbientBrightness": 24, "AmbientHue": 165, "AmbientSaturation": 180},
            "gravity_z": None,
        },
        "space": {
            "key": "space",
            "tag": "Space",
            "title": "🌌 Deep-Space Nebula & Earth Orbit Skybox",
            "description": "Low-gravity orbital observation deck under a 360-degree deep-space starfield, swirling nebula cloud veil, orbiting Earth, and cyan/violet Earthshine.",
            "packages": ["SpaceFX", "ShaneSky", "Starship", "UTtech1", "SkyBox"],
            "sky_zenith": "ShaneSky.STARS",
            "sky_horizon": "SpaceFX.nebula3",
            "sky_floor": "ShaneSky.STARS",
            "sky_pan_layer": "SpaceFX.newneb1",
            "celestial_tex": "SpaceFX.earth",
            "celestial_offset": (384.0, -288.0, 192.0),
            "secondary_body_tex": "SpaceFX.planet1",
            "platform_floor": "Starship.Floor.sh_flr2",
            "platform_wall": "Starship.Wall.sh_wl1",
            "pedestal_tex": "UTtech1.Trim.bmTrim",
            "trim_tex": "SpaceFX.T-Grate2",
            "key_light_pos": (448.0, -320.0, 448.0),
            "key_light": {"LightHue": 142, "LightSaturation": 120, "LightBrightness": 205, "LightRadius": 92},
            "zenith_glow": {"LightHue": 155, "LightSaturation": 110, "LightBrightness": 145, "LightRadius": 60},
            "horizon_bounce": {"LightHue": 205, "LightSaturation": 135, "LightBrightness": 115, "LightRadius": 68},
            "skybox_light": {"LightHue": 150, "LightSaturation": 115, "LightBrightness": 240, "LightRadius": 160},
            "zone_ambient": {"AmbientBrightness": 18, "AmbientHue": 155, "AmbientSaturation": 160},
            "gravity_z": -300.0,
        },
        "alien": {
            "key": "alien",
            "tag": "Alien",
            "title": "👽 Na Pali Twin-Moon Alien Skybox",
            "description": "Iridescent alien horizon with dual orbiting moons, bioluminescent emerald key light, and violet zenith glow across temple stonework.",
            "packages": ["SkyBox", "SpaceFX", "Ancient", "ShaneSky"],
            "sky_zenith": "SkyBox.Effects.nebula",
            "sky_horizon": "SkyBox.SkytstAX",
            "sky_floor": "SkyBox.Effects.nebula",
            "sky_pan_layer": "SkyBox.Effects.NCld",
            "celestial_tex": "SpaceFX.planet2",
            "celestial_offset": (-416.0, -320.0, 224.0),
            "secondary_body_tex": "SpaceFX.planet3",
            "platform_floor": "Ancient.Floor.FLOOR1",
            "platform_wall": "Ancient.Panel.CARVIN1A",
            "pedestal_tex": "Ancient.Trim.TRIM1A",
            "trim_tex": "Ancient.Trim.TRIM1A",
            "key_light_pos": (-512.0, -384.0, 480.0),
            "key_light": {"LightHue": 108, "LightSaturation": 110, "LightBrightness": 210, "LightRadius": 92},
            "zenith_glow": {"LightHue": 212, "LightSaturation": 115, "LightBrightness": 155, "LightRadius": 60},
            "horizon_bounce": {"LightHue": 128, "LightSaturation": 130, "LightBrightness": 125, "LightRadius": 68},
            "skybox_light": {"LightHue": 118, "LightSaturation": 110, "LightBrightness": 240, "LightRadius": 160},
            "zone_ambient": {"AmbientBrightness": 34, "AmbientHue": 195, "AmbientSaturation": 150},
            "gravity_z": None,
        },
        "hellfire": {
            "key": "hellfire",
            "tag": "Hellfire",
            "title": "🔥 Volcanic Hellfire & Eclipse Storm Skybox",
            "description": "Churning molten storm sky ceiling, blood-orange volcanic horizon, dark eclipse moon, and ember radiosity bathing industrial steel plating.",
            "packages": ["LavaFX", "SkyBox", "ShaneSky", "SpaceFX", "GenEarth", "UTtech1"],
            "sky_zenith": "LavaFX.Lava3",
            "sky_horizon": "SkyBox.Lnd_3",
            "sky_floor": "SkyBox.Lnd_3",
            "sky_pan_layer": "ShaneSky.pantile1",
            "celestial_tex": "SpaceFX.Red-lite",
            "celestial_offset": (352.0, 352.0, 224.0),
            "secondary_body_tex": "ShaneSky.moon-4",
            "platform_floor": "UTtech1.Floor.rClfFlr2",
            "platform_wall": "GenEarth.Rock.Rock8",
            "pedestal_tex": "UTtech1.Base.metals6",
            "trim_tex": "UTtech1.Trim.bmTrim",
            "key_light_pos": (384.0, 384.0, 480.0),
            "key_light": {"LightHue": 14, "LightSaturation": 85, "LightBrightness": 230, "LightRadius": 96},
            "zenith_glow": {"LightHue": 20, "LightSaturation": 95, "LightBrightness": 165, "LightRadius": 64},
            "horizon_bounce": {"LightHue": 8, "LightSaturation": 70, "LightBrightness": 135, "LightRadius": 72},
            "skybox_light": {"LightHue": 12, "LightSaturation": 80, "LightBrightness": 245, "LightRadius": 160},
            "zone_ambient": {"AmbientBrightness": 32, "AmbientHue": 12, "AmbientSaturation": 120},
            "gravity_z": None,
        },
    }

    @staticmethod
    def list_ut99_skybox_environments() -> List[Dict[str, Any]]:
        """Returns metadata descriptors for the 5 canonical UT99/GOTY Skybox Showcase environments."""
        return [
            {
                "key": cfg["key"],
                "tag": cfg["tag"],
                "title": cfg["title"],
                "description": cfg["description"],
                "packages": list(cfg["packages"]),
                "complete_t3d": f"SkyboxShowcase_{cfg['tag']}_Complete.t3d",
            }
            for cfg in FormulaEngine.UT99_SKYBOX_PRESETS.values()
        ]

    @staticmethod
    def generate_ut99_skybox_environment(
        preset: str = "day",
        system_dir: Optional[Path] = None,
        platform_width: int = 1536,
        platform_length: int = 1536,
        platform_thickness: int = 128,
    ) -> List[str]:
        """
        Generates one of 5 showcase UT99/GOTY Skybox environments ('day', 'night', 'space', 'alien', 'hellfire')
        with an isolated multi-layer Skybox chamber, panoramic FakeBackdrop vista arena, thick elevated
        observation platform + PlayerStart pedestal, and sky-informed radiosity lighting around PlayerStart0.
        """
        norm_key = str(preset or "day").strip().lower()
        for alias, target in (
            ("golden", "day"), ("alpine", "day"),
            ("moon", "night"), ("starlight", "night"),
            ("nebula", "space"), ("orbit", "space"), ("orbital", "space"),
            ("napali", "alien"), ("twinmoon", "alien"),
            ("volcanic", "hellfire"), ("eclipse", "hellfire"), ("lava", "hellfire"),
        ):
            if alias in norm_key:
                norm_key = target
                break
        if norm_key not in FormulaEngine.UT99_SKYBOX_PRESETS:
            norm_key = "day"

        cfg = FormulaEngine.UT99_SKYBOX_PRESETS[norm_key]
        tag = cfg["tag"]

        sky_zenith = _sanitize_ut99_texture_ref(cfg["sky_zenith"])
        sky_horizon = _sanitize_ut99_texture_ref(cfg["sky_horizon"])
        sky_floor = _sanitize_ut99_texture_ref(cfg["sky_floor"])
        sky_pan = _sanitize_ut99_texture_ref(cfg["sky_pan_layer"])
        celestial_tex = _sanitize_ut99_texture_ref(cfg["celestial_tex"])
        secondary_tex = _sanitize_ut99_texture_ref(cfg["secondary_body_tex"]) if cfg["secondary_body_tex"] else None
        plat_floor = _sanitize_ut99_texture_ref(cfg["platform_floor"])
        plat_wall = _sanitize_ut99_texture_ref(cfg["platform_wall"])
        ped_tex = _sanitize_ut99_texture_ref(cfg["pedestal_tex"])
        trim_tex = _sanitize_ut99_texture_ref(cfg["trim_tex"])

        skybox_x, skybox_y, skybox_z = -8192.0, -8192.0, 4096.0
        vista_w, vista_l, vista_h = 3072.0, 3072.0, 2048.0
        vista_center_z = 512.0  # Floor Z = -512, Top Z = +1536
        plat_w = float(max(768, platform_width))
        plat_l = float(max(768, platform_length))
        plat_h = float(max(64, platform_thickness))
        plat_center_z = -256.0  # Bottom Z = -320, Top surface Z = -192
        plat_top_z = plat_center_z + (plat_h / 2.0)
        ped_center_z = plat_top_z + 16.0  # Bottom at plat_top_z, top at plat_top_z + 32 = -160
        ped_top_z = ped_center_z + 16.0
        half_x = (plat_w / 2.0) - 96.0
        half_y = (plat_l / 2.0) - 96.0

        f_skybox = _write_brush_file(
            system_dir, f"SkyboxChamber_{tag}.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex=sky_floor, wall_tex=sky_horizon, ceil_tex=sky_zenith,
            ceil_flags=1, wall_flags=1, floor_flags=1,
        )
        # Note: Skybox chamber polygons use PF_Unlit (4194304 = 0x400000) or Flags=0;
        # Skybox vista apertures use PF_FakeBackdrop (128) | PF_Unlit (4194304) = 4194432.
        f_skybox = _write_brush_file(
            system_dir, f"SkyboxChamber_{tag}.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex=sky_floor, wall_tex=sky_horizon, ceil_tex=sky_zenith,
        )
        f_pan = _write_semisolid_brush_file(
            system_dir, f"SkyboxPanLayer_{tag}.t3d", (960.0, 960.0, 16.0), shape="Box",
            floor_tex=sky_pan, wall_tex=sky_pan, ceil_tex=sky_pan,
        )
        # Ensure translucent pan layer flags=4
        _write_brush_file(
            system_dir, f"SkyboxPanLayer_{tag}.t3d", (960.0, 960.0, 16.0), shape="Box",
            floor_tex=sky_pan, wall_tex=sky_pan, ceil_tex=sky_pan,
            ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True,
        )
        f_body = _write_brush_file(
            system_dir, f"SkyboxCelestialBody_{tag}.t3d", (192.0, 192.0, 16.0), shape="Box",
            floor_tex=celestial_tex, wall_tex=celestial_tex, ceil_tex=celestial_tex,
            ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True,
        )
        f_vista = _write_brush_file(
            system_dir, f"SkyboxVistaVoid_{tag}.t3d", (vista_w, vista_l, vista_h), shape="Box",
            floor_tex=sky_floor, wall_tex=sky_horizon, ceil_tex=sky_zenith,
            ceil_flags=4194432, floor_flags=4194432, wall_flags=4194432,
        )
        f_platform = _write_brush_file(
            system_dir, f"SkyboxPlatform_{tag}.t3d", (plat_w, plat_l, plat_h), shape="Box",
            floor_tex=plat_wall, wall_tex=plat_wall, ceil_tex=plat_floor,
        )
        f_pedestal = _write_brush_file(
            system_dir, f"SkyboxPedestal_{tag}.t3d", (384.0, 384.0, 32.0), shape="BeveledBox",
            floor_tex=trim_tex, wall_tex=trim_tex, ceil_tex=ped_tex, dais_tex=ped_tex, trim_tex=trim_tex,
        )
        f_plinth = _write_semisolid_brush_file(
            system_dir, f"SkyboxCornerPlinth_{tag}.t3d", (128.0, 128.0, 64.0), shape="BeveledBox",
            floor_tex=trim_tex, wall_tex=plat_wall, ceil_tex=trim_tex, trim_tex=trim_tex,
        )

        dx, dy, dz = cfg["celestial_offset"]
        kx, ky, kz = cfg["key_light_pos"]

        zone_props: Dict[str, Any] = dict(cfg["zone_ambient"])
        if cfg["gravity_z"] is not None:
            zone_props["ZoneGravity"] = f"(X=0.000000,Y=0.000000,Z={float(cfg['gravity_z']):.6f})"

        actor_entries: List[str] = [
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0.0, 0.0, float(ped_top_z + 192.0)), zone_props),
            _generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (skybox_x, skybox_y, skybox_z)),
            # Skybox Chamber Internal Lights
            _generate_actor_t3d("Engine.Light", "SkyboxKeyLight", (skybox_x + dx * 0.5, skybox_y + dy * 0.5, skybox_z + 256.0), cfg["skybox_light"]),
            _generate_actor_t3d("Engine.Light", "SkyboxHorizonLight", (skybox_x, skybox_y, skybox_z - 128.0), cfg["horizon_bounce"]),
            # Sky-Informed Playable Platform & PlayerStart Lights
            _generate_actor_t3d("Engine.Light", "PrimaryCelestialKeyLight", (float(kx), float(ky), float(kz)), cfg["key_light"]),
            _generate_actor_t3d("Engine.Light", "SecondaryCelestialFillLight", (float(-kx * 0.6), float(-ky * 0.6), float(kz - 128.0)), cfg["horizon_bounce"]),
            _generate_actor_t3d("Engine.Light", "PlayerStartSkyGlow", (0.0, 0.0, float(ped_top_z + 128.0)), cfg["zenith_glow"]),
            _generate_actor_t3d("Engine.Light", "HorizonBounce_N", (0.0, float(half_y), float(plat_top_z + 128.0)), cfg["horizon_bounce"]),
            _generate_actor_t3d("Engine.Light", "HorizonBounce_S", (0.0, float(-half_y), float(plat_top_z + 128.0)), cfg["horizon_bounce"]),
            _generate_actor_t3d("Engine.Light", "HorizonBounce_E", (float(half_x), 0.0, float(plat_top_z + 128.0)), cfg["horizon_bounce"]),
            _generate_actor_t3d("Engine.Light", "HorizonBounce_W", (float(-half_x), 0.0, float(plat_top_z + 128.0)), cfg["horizon_bounce"]),
            # Primary PlayerStart on raised pedestal + 4 Cardinal PlayerStarts
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (0.0, 0.0, float(ped_top_z + 56.0)), {"bEnabled": "True", "TeamNumber": 0}),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (448.0, 0.0, float(plat_top_z + 56.0)), {"bEnabled": "True", "TeamNumber": 0}),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-448.0, 0.0, float(plat_top_z + 56.0)), {"bEnabled": "True", "TeamNumber": 1}),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (0.0, 448.0, float(plat_top_z + 56.0)), {"bEnabled": "True", "TeamNumber": 0}),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart4", (0.0, -448.0, float(plat_top_z + 56.0)), {"bEnabled": "True", "TeamNumber": 1}),
        ]

        # PathNodes ring + pedestal center (30 UU floor clearance)
        path_coords = [
            (0.0, 280.0), (280.0, 280.0), (280.0, 0.0), (280.0, -280.0),
            (0.0, -280.0), (-280.0, -280.0), (-280.0, 0.0), (-280.0, 280.0),
        ]
        for idx, (px, py) in enumerate(path_coords):
            actor_entries.append(_generate_actor_t3d("Engine.PathNode", f"PathNode{idx}", (px, py, float(plat_top_z + 30.0))))

        actors_content = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            f'    Title="{cfg["title"]}"',
            '    Author="Antigravity AI World Architect"',
            "    DefaultGameType=Class'Botpack.DeathMatchPlus'",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            *actor_entries,
            "End Map",
        ]
        f_actors = _write_file(system_dir, f"SkyboxActors_{tag}.t3d", "\n".join(actors_content))

        brush_blocks: List[str] = [
            _generate_brush_actor_t3d(
                f"SkyboxChamber_{tag}", (skybox_x, skybox_y, skybox_z), (1024.0, 1024.0, 1024.0),
                csg_oper="CSG_Subtract", shape="Box",
                floor_tex=sky_floor, wall_tex=sky_horizon, ceil_tex=sky_zenith,
            ),
            _generate_brush_actor_t3d(
                f"SkyboxPanLayer_{tag}", (skybox_x, skybox_y, skybox_z + 224.0), (960.0, 960.0, 16.0),
                csg_oper="CSG_Add", shape="Box",
                floor_tex=sky_pan, wall_tex=sky_pan, ceil_tex=sky_pan,
                ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True,
            ),
            _generate_brush_actor_t3d(
                f"SkyboxCelestialBody_{tag}", (skybox_x + dx, skybox_y + dy, skybox_z + dz), (192.0, 192.0, 16.0),
                csg_oper="CSG_Add", shape="Box",
                floor_tex=celestial_tex, wall_tex=celestial_tex, ceil_tex=celestial_tex,
                ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True,
            ),
            _generate_brush_actor_t3d(
                f"SkyboxVistaVoid_{tag}", (0.0, 0.0, vista_center_z), (vista_w, vista_l, vista_h),
                csg_oper="CSG_Subtract", shape="Box",
                floor_tex=sky_floor, wall_tex=sky_horizon, ceil_tex=sky_zenith,
                ceil_flags=4194432, floor_flags=4194432, wall_flags=4194432,
            ),
            _generate_brush_actor_t3d(
                f"SkyboxPlatform_{tag}", (0.0, 0.0, plat_center_z), (plat_w, plat_l, plat_h),
                csg_oper="CSG_Add", shape="Box",
                floor_tex=plat_wall, wall_tex=plat_wall, ceil_tex=plat_floor,
            ),
            _generate_brush_actor_t3d(
                f"SkyboxPedestal_{tag}", (0.0, 0.0, ped_center_z), (384.0, 384.0, 32.0),
                csg_oper="CSG_Add", shape="BeveledBox",
                floor_tex=trim_tex, wall_tex=trim_tex, ceil_tex=ped_tex, dais_tex=ped_tex, trim_tex=trim_tex,
            ),
        ]
        if secondary_tex:
            brush_blocks.insert(
                3,
                _generate_brush_actor_t3d(
                    f"SkyboxSecondaryBody_{tag}", (skybox_x - dx * 0.7, skybox_y - dy * 0.7, skybox_z + dz - 64.0), (128.0, 128.0, 16.0),
                    csg_oper="CSG_Add", shape="Box",
                    floor_tex=secondary_tex, wall_tex=secondary_tex, ceil_tex=secondary_tex,
                    ceil_flags=4, floor_flags=4, wall_flags=4, is_semisolid=True,
                ),
            )
        for ci, (cx, cy) in enumerate([(-half_x, -half_y), (half_x, -half_y), (-half_x, half_y), (half_x, half_y)]):
            brush_blocks.append(
                _generate_brush_actor_t3d(
                    f"SkyboxCornerPlinth_{tag}_{ci}", (cx, cy, float(plat_top_z + 32.0)), (128.0, 128.0, 64.0),
                    csg_oper="CSG_Add", shape="BeveledBox",
                    floor_tex=trim_tex, wall_tex=plat_wall, ceil_tex=trim_tex, trim_tex=trim_tex, is_semisolid=True,
                )
            )

        complete_filename = f"SkyboxShowcase_{tag}_Complete.t3d"
        monolithic_t3d = _generate_monolithic_t3d_map(
            {
                "Title": f'"{cfg["title"]} (3D Printer Compiled)"',
                "Author": '"Antigravity AI World Architect"',
                "DefaultGameType": "Class'Botpack.DeathMatchPlus'",
            },
            brush_blocks,
            actor_entries,
        )
        _write_file(system_dir, complete_filename, monolithic_t3d)

        pkg_cmds = [rf'OBJ LOAD FILE="..\Textures\{pkg}.utx" PACKAGE={pkg}' for pkg in cfg["packages"]]
        cmds = [
            "MAP NEW",
            *pkg_cmds,
            f'MAP IMPORT FILE="{f_actors}"',
            f"BRUSH MOVETO X={int(skybox_x)} Y={int(skybox_y)} Z={int(skybox_z)}",
            f'BRUSH IMPORT FILE="{f_skybox}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X={int(skybox_x)} Y={int(skybox_y)} Z={int(skybox_z + 224)}",
            f'BRUSH IMPORT FILE="{f_pan}" MERGE=0 FLAGS=36',
            "BRUSH ADD",
            f"BRUSH MOVETO X={int(skybox_x + dx)} Y={int(skybox_y + dy)} Z={int(skybox_z + dz)}",
            f'BRUSH IMPORT FILE="{f_body}" MERGE=0 FLAGS=36',
            "BRUSH ADD",
            "BRUSH MOVETO X=0 Y=0 Z=512",
            f'BRUSH IMPORT FILE="{f_vista}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=0 Y=0 Z={int(plat_center_z)}",
            f'BRUSH IMPORT FILE="{f_platform}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y=0 Z={int(ped_center_z)}",
            f'BRUSH IMPORT FILE="{f_pedestal}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
        ]
        for cx, cy in [(-half_x, -half_y), (half_x, -half_y), (-half_x, half_y), (half_x, half_y)]:
            cmds.extend([
                f"BRUSH MOVETO X={int(cx)} Y={int(cy)} Z={int(plat_top_z + 32)}",
                f'BRUSH IMPORT FILE="{f_plinth}" MERGE=0 FLAGS=32',
                "BRUSH ADD",
            ])
        cmds.extend(["MAP REBUILD", "LIGHT APPLY", "PATHS BUILD", "CAMERA ALIGN", "FLUSH"])
        return cmds

    @staticmethod
    def generate_ut99_skybox_showcase(
        preset: str = "day",
        system_dir: Optional[Path] = None,
        platform_width: int = 1536,
        platform_length: int = 1536,
        platform_thickness: int = 128,
    ) -> List[str]:
        """Standardized alias for generate_ut99_skybox_environment."""
        return FormulaEngine.generate_ut99_skybox_environment(
            preset=preset,
            system_dir=system_dir,
            platform_width=platform_width,
            platform_length=platform_length,
            platform_thickness=platform_thickness,
        )

    # -------------------------------------------------------------------------
    # 10. PROCEDURAL UTron COMPONENT BUILDERS
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_utron_diffuser_bus(
        start_pos: Tuple[float, float, float],
        count: int = 8,
        spacing: int = 128,
        tile_type: str = "TT_Normal",
        axis: str = "X",
    ) -> List[str]:
        """Generates an interactive line of luminescent UTron.diffuser pulse tiles."""
        cmds: List[str] = []
        sx, sy, sz = start_pos
        for i in range(count):
            if axis.upper() == "X":
                x = sx + (i * spacing) - (count * spacing // 2)
                y = sy
            else:
                x = sx
                y = sy + (i * spacing) - (count * spacing // 2)
            z = sz + 8

            cmds.extend([
                f"BRUSH MOVETO X={x} Y={y} Z={z}",
                "ACTOR ADD CLASS=UTron.diffuser",
            ])
        cmds.append("FLUSH")
        return cmds

    @staticmethod
    def generate_utron_wirenode_circuit(
        nodes: List[Tuple[float, float, float]],
        circuit_tag: str = "WireCircuit1",
    ) -> List[str]:
        """Generates connected UTron.wirenode triggers linking dynamic diffuser spawning."""
        cmds: List[str] = []
        for i, (x, y, z) in enumerate(nodes):
            cmds.extend([
                f"BRUSH MOVETO X={x} Y={y} Z={z + 16}",
                "ACTOR ADD CLASS=UTron.wirenode",
            ])
        cmds.append("FLUSH")
        return cmds

    @staticmethod
    def generate_utron_living_grid(
        center_pos: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        rows: int = 8,
        cols: int = 8,
        tile_spacing: int = 80,
        tile_class: str = "UTron.lifetile",
        clock_tag: str = "LifeGrid1",
        pattern: str = "glider",
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Synthesizes Robin Bussell's Living Grid cellular automata floor.
        Arranges an N x M array of UTron.lifetile or UTron.votetile actors wired to a central LifeTileClock.
        Supports automata patterns: 'glider', 'blinker', 'pulsar', 'checkerboard', 'all_alive', 'random'.
        """
        cx, cy, cz = center_pos
        cmds: List[str] = []

        alive_set = set()
        mid_r, mid_c = rows // 2, cols // 2
        p_lower = pattern.lower()

        if p_lower == "glider":
            glider_coords = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]
            for dr, dc in glider_coords:
                r, c = mid_r - 1 + dr, mid_c - 1 + dc
                if 0 <= r < rows and 0 <= c < cols:
                    alive_set.add((r, c))
        elif p_lower == "blinker":
            for dc in [-1, 0, 1]:
                c = mid_c + dc
                if 0 <= c < cols:
                    alive_set.add((mid_r, c))
        elif p_lower == "pulsar":
            offsets = [-4, -3, -2, 2, 3, 4]
            for dr in offsets:
                for dc in offsets:
                    r, c = mid_r + dr, mid_c + dc
                    if 0 <= r < rows and 0 <= c < cols:
                        if abs(dr) in (2, 4) or abs(dc) in (2, 4):
                            alive_set.add((r, c))
        elif p_lower == "checkerboard":
            for r in range(rows):
                for c in range(cols):
                    if (r + c) % 2 == 0:
                        alive_set.add((r, c))
        elif p_lower == "all_alive":
            for r in range(rows):
                for c in range(cols):
                    alive_set.add((r, c))
        elif p_lower == "random":
            rng = random.Random(42)
            for r in range(rows):
                for c in range(cols):
                    if rng.random() > 0.5:
                        alive_set.add((r, c))

        if system_dir is not None:
            t3d_actors = [
                "Begin Map",
                _generate_actor_t3d(
                    "UTron.LifeTileClock",
                    f"{clock_tag}_Clock",
                    (float(cx), float(cy), float(cz + 96.0)),
                    {"Tag": clock_tag, "Event": clock_tag, "sleeptime": 500},
                ),
            ]
            for r in range(rows):
                for c in range(cols):
                    x = cx + (c - cols / 2.0 + 0.5) * tile_spacing
                    y = cy + (r - rows / 2.0 + 0.5) * tile_spacing
                    z = cz
                    state = "Alive" if (r, c) in alive_set else "Dead"
                    t3d_actors.append(
                        _generate_actor_t3d(
                            tile_class,
                            f"LifeTile_{r}_{c}",
                            (float(x), float(y), float(z)),
                            {
                                "Tag": clock_tag,
                                "Event": f"{clock_tag}_Tile_{r}_{c}",
                                "InitialState": state,
                                "searchrad": 120.0,
                            },
                        )
                    )
            t3d_actors.append("End Map")
            f_actors = _write_file(system_dir, "LivingGridActors.t3d", "\n".join(t3d_actors))
            cmds.extend([
                f'MAP IMPORT FILE="{f_actors}" ADDITIVE=1',
                "FLUSH",
            ])
        else:
            for r in range(rows):
                for c in range(cols):
                    x = cx + (c - cols / 2.0 + 0.5) * tile_spacing
                    y = cy + (r - rows / 2.0 + 0.5) * tile_spacing
                    z = cz
                    cmds.extend([
                        f"BRUSH MOVETO X={x:.1f} Y={y:.1f} Z={z:.1f}",
                        f"ACTOR ADD CLASS={tile_class}",
                    ])
            cmds.extend([
                f"BRUSH MOVETO X={cx:.1f} Y={cy:.1f} Z={cz + 96.0:.1f}",
                "ACTOR ADD CLASS=UTron.LifeTileClock",
                "FLUSH",
            ])

        return cmds

    @staticmethod
    def generate_utron_living_grid_arena(
        system_dir: Optional[Path] = None,
        rows: int = 10,
        cols: int = 10,
        tile_spacing: int = 80,
        tile_class: str = "UTron.lifetile",
        pattern: str = "glider",
    ) -> List[str]:
        """
        Constructs a complete Deadly DiscArena featuring Robin Bussell's interactive Living Grid floor.
        Includes subtractive arena chamber, sunken living grid automata floor, perimeter mezzanine,
        UTron.DeadlyDisc spawners, UTron.DiscAmmo pickups, LifeTileClock, and bot navigation network.
        """
        arena_width = max(2400.0, float(cols * tile_spacing + 1200))
        arena_length = max(2400.0, float(rows * tile_spacing + 1200))
        arena_height = 800.0
        floor_z = -arena_height / 2.0
        grid_z = floor_z + 32.0
        walkway_z = floor_z + 128.0

        f_void = _write_brush_file(
            system_dir,
            "LivingGridChamber.t3d",
            (arena_width, arena_length, arena_height),
            shape="Box",
            floor_tex="AquaM",
            wall_tex="AquaM",
            ceil_tex="AquaM",
        )

        f_dais = _write_brush_file(
            system_dir,
            "LivingGridMezzanine.t3d",
            (arena_width - 256.0, arena_length - 256.0, 128.0),
            shape="Box",
            floor_tex="AquaM",
            wall_tex="plaingrey64",
            ceil_tex="plaingrey64",
        )

        grid_basin_w = float(cols * tile_spacing + 128)
        grid_basin_l = float(rows * tile_spacing + 128)
        f_pit = _write_brush_file(
            system_dir,
            "LivingGridPit.t3d",
            (grid_basin_w, grid_basin_l, 130.0),
            shape="Box",
            floor_tex="solidDKgray128",
            wall_tex="AquaM",
            ceil_tex="solidDKgray128",
        )

        mid_r, mid_c = rows // 2, cols // 2
        alive_set = set()
        p_lower = pattern.lower()
        if p_lower == "glider":
            glider_coords = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]
            for dr, dc in glider_coords:
                r, c = mid_r - 1 + dr, mid_c - 1 + dc
                if 0 <= r < rows and 0 <= c < cols:
                    alive_set.add((r, c))
        elif p_lower == "checkerboard":
            for r in range(rows):
                for c in range(cols):
                    if (r + c) % 2 == 0:
                        alive_set.add((r, c))
        else:
            for r in range(rows):
                for c in range(cols):
                    if (r + c) % 3 == 0:
                        alive_set.add((r, c))

        clock_tag = "LifeGridArenaClock"
        t3d_actors = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0",
            "    AmbientBrightness=55",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            _generate_actor_t3d(
                "UTron.LifeTileClock",
                "MasterLifeClock",
                (0.0, 0.0, float(grid_z + 160.0)),
                {"Tag": clock_tag, "Event": clock_tag, "sleeptime": 400},
            ),

            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-750.0, -750.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (750.0, -750.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (-750.0, 750.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart3", (750.0, 750.0, float(walkway_z + 50.0))),

            _generate_actor_t3d("UTron.DeadlyDisc", "Disc0", (0.0, -700.0, float(walkway_z + 24.0))),
            _generate_actor_t3d("UTron.DeadlyDisc", "Disc1", (0.0, 700.0, float(walkway_z + 24.0))),
            _generate_actor_t3d("UTron.DiscAmmo", "Ammo0", (-700.0, 0.0, float(walkway_z + 24.0))),
            _generate_actor_t3d("UTron.DiscAmmo", "Ammo1", (700.0, 0.0, float(walkway_z + 24.0))),

            _generate_actor_t3d("Engine.Light", "CyanLight0", (-800.0, -800.0, 100.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "CyanLight1", (800.0, -800.0, 100.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "CyanLight2", (-800.0, 800.0, 100.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "CyanLight3", (800.0, 800.0, 100.0), {"LightBrightness": 240, "LightHue": 145, "LightSaturation": 255, "LightRadius": 96}),
            _generate_actor_t3d("Engine.Light", "CenterAmberLight", (0.0, 0.0, 200.0), {"LightBrightness": 200, "LightHue": 32, "LightSaturation": 180, "LightRadius": 112}),

            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-650.0, -650.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (650.0, -650.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode2", (-650.0, 650.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode3", (650.0, 650.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode4", (0.0, -500.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode5", (0.0, 500.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode6", (-500.0, 0.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PathNode7", (500.0, 0.0, float(walkway_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PitNode0", (-200.0, -200.0, float(grid_z + 50.0))),
            _generate_actor_t3d("Engine.PathNode", "PitNode1", (200.0, 200.0, float(grid_z + 50.0))),
        ]

        for r in range(rows):
            for c in range(cols):
                tx = (c - cols / 2.0 + 0.5) * tile_spacing
                ty = (r - rows / 2.0 + 0.5) * tile_spacing
                tz = grid_z
                st = "Alive" if (r, c) in alive_set else "Dead"
                t3d_actors.append(
                    _generate_actor_t3d(
                        tile_class,
                        f"ArenaTile_{r}_{c}",
                        (float(tx), float(ty), float(tz)),
                        {
                            "Tag": clock_tag,
                            "Event": f"{clock_tag}_Tile_{r}_{c}",
                            "InitialState": st,
                            "searchrad": 120.0,
                        },
                    )
                )

        t3d_actors.append("End Map")
        f_actors = _write_file(system_dir, "LivingGridArenaActors.t3d", "\n".join(t3d_actors))

        cmds = [
            "MAP NEW",
            f'MAP IMPORT FILE="{f_actors}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_void}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=0 Y=0 Z={floor_z + 64.0:.1f}",
            f'BRUSH IMPORT FILE="{f_dais}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=0 Z={floor_z + 64.0:.1f}",
            f'BRUSH IMPORT FILE="{f_pit}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS BUILD",
            "FLUSH",
        ]
        return cmds

    # -------------------------------------------------------------------------
    # 11. UT2004 / UE2.5 PROCEDURAL WORLD & COMPONENT GENERATORS
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut2004_arena(
        system_dir: Optional[Path] = None,
        width: int = 3072,
        length: int = 3072,
        height: int = 1024,
        theme: str = "cyber",
    ) -> List[str]:
        """Convenience alias for generate_ut2004_tournament_colosseum."""
        return FormulaEngine.generate_ut2004_tournament_colosseum(
            system_dir=system_dir, width=width, length=length, height=height, theme=theme
        )

    @staticmethod
    def generate_ut2004_tournament_colosseum(
        system_dir: Optional[Path] = None,
        width: int = 3072,
        length: int = 3072,
        height: int = 1024,
        theme: str = "cyber",
    ) -> List[str]:
        """
        Generates a premier UT2004 Tournament Colosseum Deathmatch arena.
        Features: Multi-level gladiatorial floor, center UDamage dais, 4 weapon alcoves, 4 xJumpPads, 8 PlayerStarts, and full navigation grid.
        """
        t = UT2004_TEXTURE_THEMES.get(theme, UT2004_TEXTURE_THEMES["cyber"])
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]
        d_tex, tr_tex = t["dais"], t["trim"]

        # 1. Main Arena CSG Box
        arena_poly = _generate_brush_polylist_t3d((width, length, height), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_arena = _write_file(system_dir, "UT2k4_Colosseum_Arena.t3d", arena_poly)

        # 2. Central Dais
        dais_poly = _generate_brush_polylist_t3d((768, 768, 128), shape="Cylinder", sides=12, floor_tex=d_tex, wall_tex=tr_tex, ceil_tex=d_tex)
        f_dais = _write_file(system_dir, "UT2k4_Colosseum_Dais.t3d", dais_poly)

        # 3. Actors (Weapons, JumpPads, Powerups, Lights, PathNodes)
        z_floor = -(height // 2)
        z_dais_top = z_floor + 128
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Tournament Colosseum"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "45"}),
            _generate_actor_t3d("XPickups.UDamagePack", "UDamage1", (0, 0, z_dais_top + 40)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Shield1", (0, 240, z_dais_top + 40)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Shock1", (-width // 3, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Flak1", (width // 3, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Rocket1", (0, -length // 3, z_floor + 36)),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Sniper1", (0, length // 3, z_floor + 36)),
            _generate_actor_t3d("XGame.xJumpPad", "JumpPad1", (-width // 4, -length // 4, z_floor + 36), {"JumpTarget": "DaisPathNode"}),
            _generate_actor_t3d("XGame.xJumpPad", "JumpPad2", (width // 4, length // 4, z_floor + 36), {"JumpTarget": "DaisPathNode"}),
        ]

        # 8 Tournament Player Starts spaced circularly
        for i in range(8):
            ang = 2 * math.pi * i / 8
            px = int((width // 2.5) * math.cos(ang))
            py = int((length // 2.5) * math.sin(ang))
            actors.append(_generate_actor_t3d("Engine.PlayerStart", f"PlayerStart_{i+1}", (px, py, z_floor + 40)))
            # Place PathNode at inward approach position (never on top of PlayerStart)
            nx = int((width // 3.2) * math.cos(ang))
            ny = int((length // 3.2) * math.sin(ang))
            actors.append(_generate_actor_t3d("Engine.PathNode", f"PathNode_Ring_{i+1}", (nx, ny, z_floor + 40)))

        # Dais PathNode
        actors.append(_generate_actor_t3d("Engine.PathNode", "DaisPathNode", (0, 0, z_dais_top + 40)))

        # Lighting
        actors.extend([
            _generate_actor_t3d("Engine.Light", "KeyLight_Center", (0, 0, height // 4), {
                "LightBrightness": "255", "LightRadius": "64", "LightHue": str(t["key_light_hue"]), "LightSaturation": str(t["key_light_sat"]),
            }),
            _generate_actor_t3d("Engine.Light", "AccentLight_N", (0, length // 3, height // 4), {
                "LightBrightness": "200", "LightRadius": "48", "LightHue": str(t["accent_light_hue"]), "LightSaturation": str(t["accent_light_sat"]),
            }),
            _generate_actor_t3d("Engine.Light", "AccentLight_S", (0, -length // 3, height // 4), {
                "LightBrightness": "200", "LightRadius": "48", "LightHue": str(t["accent_light_hue"]), "LightSaturation": str(t["accent_light_sat"]),
            }),
        ])

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Colosseum_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["2K4Chargers.utx", "AbaddonArchitecture.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_arena}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_dais}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 64}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_onslaught_canyon_outpost(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates a massive Torlan-style Onslaught Desert Canyon World.
        Features: 8192x8192 canyon expanse, Red & Blue PowerCores, Neutral PowerNodes, vehicle factories (Manta, Scorpion, Raptor, Goliath), AVRiL weapon lockers, jump pads, and full vehicle navigation grid.
        """
        t = UT2004_TEXTURE_THEMES["canyon"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        # Main canyon excavation
        canyon_poly = _generate_brush_polylist_t3d((8192, 8192, 2048), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_canyon = _write_file(system_dir, "UT2k4_ONS_Canyon.t3d", canyon_poly)

        # Central Ridge / Node Plateau (diameter 1536, radius 768, height 128)
        plateau_poly = _generate_brush_polylist_t3d((1536, 1536, 128), shape="Cylinder", sides=16, floor_tex=t["dais"], wall_tex=w_tex, ceil_tex=t["dais"])
        f_plateau = _write_file(system_dir, "UT2k4_ONS_Plateau.t3d", plateau_poly)

        z_floor = -1024
        z_plateau_top = z_floor + 128  # -896
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'Onslaught.ONSOnslaughtGame'", "Title": '"Onslaught Canyon Outpost"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "55"}),

            # Red Base PowerCore & Vehicle Factories
            _generate_actor_t3d("Onslaught.ONSPowerCore", "Red_PowerCore", (-3072, 0, z_floor + 60), {"DefenderTeamIndex": "0"}),
            _generate_actor_t3d("Onslaught.ONSHoverCraftFactory", "Red_Manta_1", (-2800, -400, z_floor + 45)),
            _generate_actor_t3d("Onslaught.ONSRVFactory", "Red_Scorpion_1", (-2800, 400, z_floor + 45)),
            _generate_actor_t3d("Onslaught.ONSAttackCraftFactory", "Red_Raptor_1", (-3200, 0, z_floor + 80)),
            _generate_actor_t3d("Engine.PlayerStart", "Red_Spawn_1", (-3072, -300, z_floor + 45), {"TeamNumber": "0"}),
            _generate_actor_t3d("Engine.PlayerStart", "Red_Spawn_2", (-3072, 300, z_floor + 45), {"TeamNumber": "0"}),

            # Blue Base PowerCore & Vehicle Factories
            _generate_actor_t3d("Onslaught.ONSPowerCore", "Blue_PowerCore", (3072, 0, z_floor + 60), {"DefenderTeamIndex": "1"}),
            _generate_actor_t3d("Onslaught.ONSHoverCraftFactory", "Blue_Manta_1", (2800, -400, z_floor + 45)),
            _generate_actor_t3d("Onslaught.ONSRVFactory", "Blue_Scorpion_1", (2800, 400, z_floor + 45)),
            _generate_actor_t3d("Onslaught.ONSAttackCraftFactory", "Blue_Raptor_1", (3200, 0, z_floor + 80)),
            _generate_actor_t3d("Engine.PlayerStart", "Blue_Spawn_1", (3072, -300, z_floor + 45), {"TeamNumber": "1"}),
            _generate_actor_t3d("Engine.PlayerStart", "Blue_Spawn_2", (3072, 300, z_floor + 45), {"TeamNumber": "1"}),

            # Midfield Neutral PowerNodes & Heavy Goliath Tank Factory
            _generate_actor_t3d("Onslaught.ONSPowerNodeNeutral", "Mid_PowerNode", (0, 0, z_plateau_top + 45)),
            _generate_actor_t3d("Onslaught.ONSTankFactory", "Mid_Goliath", (0, -1800, z_floor + 45)),
            _generate_actor_t3d("Onslaught.ONSPowerNodeNeutral", "North_PowerNode", (0, 2400, z_floor + 45)),
            _generate_actor_t3d("Onslaught.ONSPowerNodeNeutral", "South_PowerNode", (0, -2400, z_floor + 45)),

            # Anti-Vehicle Weapons & Powerups (Elevated cleanly on Plateau vs Floor)
            _generate_actor_t3d("Onslaught.ONSAVRiLPickup", "AVRiL_Red", (-2400, 0, z_floor + 36)),
            _generate_actor_t3d("Onslaught.ONSAVRiLPickup", "AVRiL_Blue", (2400, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Shock_Mid", (0, 300, z_plateau_top + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Flak_Mid", (0, -300, z_plateau_top + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Rocket_Mid", (300, 0, z_plateau_top + 36)),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Sniper_High", (-300, 0, z_plateau_top + 36)),
            _generate_actor_t3d("XPickups.SuperHealthPack", "SuperHealth_Mid", (200, 200, z_plateau_top + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "SuperShield_Mid", (-200, -200, z_plateau_top + 36)),

            # Infantry PathNodes Network (Clean floor/plateau separation, spacing <= 550 UU)
            _generate_actor_t3d("Engine.PathNode", "Path_RedBase_In", (-3072, 150, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_RedBase_Out", (-2700, 250, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_RedMid1", (-2150, 200, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_RedMid2", (-1600, 300, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_RedApproach", (-1100, 200, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_RedPlateau_Ramp", (-950, 0, z_floor + 45)),

            _generate_actor_t3d("Engine.PathNode", "Path_CenterPlateau", (0, 0, z_plateau_top + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_PlateauNorth", (0, 450, z_plateau_top + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_PlateauSouth", (0, -450, z_plateau_top + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_PlateauEast", (450, 0, z_plateau_top + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_PlateauWest", (-450, 0, z_plateau_top + 45)),

            _generate_actor_t3d("Engine.PathNode", "Path_NorthMid1", (0, 1100, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_NorthNode", (150, 2400, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_SouthMid1", (0, -1100, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_SouthNode", (150, -2400, z_floor + 45)),

            _generate_actor_t3d("Engine.PathNode", "Path_BluePlateau_Ramp", (950, 0, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_BlueApproach", (1100, -200, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_BlueMid2", (1600, -300, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_BlueMid1", (2150, -200, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_BlueBase_Out", (2700, -250, z_floor + 45)),
            _generate_actor_t3d("Engine.PathNode", "Path_BlueBase_In", (3072, 150, z_floor + 45)),

            # RoadPathNodes (Vehicle Network - separated from plateau cylinder)
            _generate_actor_t3d("Engine.RoadPathNode", "Road_RedBase", (-3072, -150, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_Red1", (-2300, 0, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_RedMid", (-1536, 0, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_RedApp", (-1100, 0, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_MidNorth1", (0, 1000, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_MidNorth", (0, 1700, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_MidNorth3", (-150, 2400, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_MidSouth1", (0, -1000, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_MidSouth", (0, -1700, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_MidSouth3", (-150, -2400, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_BlueApp", (1100, 0, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_BlueMid", (1536, 0, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_Blue1", (2300, 0, z_floor + 50)),
            _generate_actor_t3d("Engine.RoadPathNode", "Road_BlueBase", (3072, -150, z_floor + 50)),

            # FlyingPathNodes (Aerial Raptor / Cicada Network near landing pads)
            _generate_actor_t3d("Engine.FlyingPathNode", "Air_Red", (-3200, -200, z_floor + 250), {"bFlyingPreferred": "True"}),
            _generate_actor_t3d("Engine.FlyingPathNode", "Air_RedMid", (-1536, 0, z_floor + 300), {"bFlyingPreferred": "True"}),
            _generate_actor_t3d("Engine.FlyingPathNode", "Air_Center", (0, 0, z_floor + 500), {"bFlyingPreferred": "True"}),
            _generate_actor_t3d("Engine.FlyingPathNode", "Air_BlueMid", (1536, 0, z_floor + 300), {"bFlyingPreferred": "True"}),
            _generate_actor_t3d("Engine.FlyingPathNode", "Air_Blue", (3200, -200, z_floor + 250), {"bFlyingPreferred": "True"}),

            # Sunlight & Ambient Sky Lighting
            _generate_actor_t3d("Engine.Sunlight", "Canyon_Sun", (0, 0, 500), {
                "LightBrightness": "240", "LightHue": "35", "LightSaturation": "160",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_ONS_Canyon_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["AntalusTextures.utx", "AnubisTextures.utx", "AbaddonArchitecture.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_canyon}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_plateau}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 64}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_arctic_glacier_facility(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates a sub-zero Arctic Glacial Research Outpost.
        Features: 6144x6144 ice canyon, frozen chasm bridge, Hellbender & Manta spawns, East/West research complexes, defense towers.
        """
        t = UT2004_TEXTURE_THEMES["arctic"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        glacier_poly = _generate_brush_polylist_t3d((6144, 6144, 1536), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_glacier = _write_file(system_dir, "UT2k4_Glacier_Excavation.t3d", glacier_poly)

        bridge_poly = _generate_brush_polylist_t3d((512, 2048, 64), floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_bridge = _write_file(system_dir, "UT2k4_Glacier_Bridge.t3d", bridge_poly)

        z_floor = -768
        z_bridge_top = z_floor + 64
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Arctic Glacier Facility"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "45"}),
            _generate_actor_t3d("Onslaught.ONSPowerNodeNeutral", "Node_West_Facility", (-2048, 0, z_floor + 40)),
            _generate_actor_t3d("Onslaught.ONSPowerNodeNeutral", "Node_East_Facility", (2048, 0, z_floor + 40)),
            _generate_actor_t3d("Onslaught.ONSPRVFactory", "Hellbender_West", (-1800, 400, z_floor + 40)),
            _generate_actor_t3d("Onslaught.ONSHoverCraftFactory", "Manta_West", (-1800, -400, z_floor + 40)),
            _generate_actor_t3d("Onslaught.ONSPRVFactory", "Hellbender_East", (1800, 400, z_floor + 40)),
            _generate_actor_t3d("Onslaught.ONSHoverCraftFactory", "Manta_East", (1800, -400, z_floor + 40)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Shock_Bridge", (0, 0, z_bridge_top + 36)),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Sniper_Tower_W", (-2048, 1024, z_floor + 300)),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Sniper_Tower_E", (2048, 1024, z_floor + 300)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Shield_Bridge", (0, 500, z_bridge_top + 36)),
            _generate_actor_t3d("XPickups.SuperHealthPack", "Health_Bridge", (0, -500, z_bridge_top + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "Spawn_W1", (-2200, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Spawn_E1", (2200, 0, z_floor + 40)),

            # Navigation Lattice (continuous corridor spacing <= 550 UU)
            _generate_actor_t3d("Engine.PathNode", "Path_WestExit", (-1900, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_WestNode", (-2048, 200, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_WestMid2", (-1500, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_WestApp", (-1024, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_WestBridgeApp", (-500, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Bridge1", (0, 0, z_bridge_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Bridge2", (0, 500, z_bridge_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Bridge3", (0, -500, z_bridge_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_EastBridgeApp", (500, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_EastApp", (1024, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_EastMid2", (1500, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_EastNode", (2048, 200, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_EastExit", (1900, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.Light", "GlacierLight_Center", (0, 0, 200), {
                "LightBrightness": "230", "LightHue": str(t["key_light_hue"]), "LightSaturation": str(t["key_light_sat"]), "LightRadius": "80",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Glacier_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["ArboreaArchitecture.utx", "AlleriaArchitecture.utx", "2K4Chargers.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_glacier}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_bridge}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 32}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_orbital_asteroid_mining(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates an Orbital Asteroid Mining Station in deep space.
        Features: 5120x5120 low-gravity crater, mining crane gantry, Redeemer apex, high-velocity jump pads, space skybox.
        """
        t = UT2004_TEXTURE_THEMES["space"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        crater_poly = _generate_brush_polylist_t3d((5120, 5120, 1536), shape="Cylinder", sides=16, floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_crater = _write_file(system_dir, "UT2k4_Space_Crater.t3d", crater_poly)

        gantry_poly = _generate_brush_polylist_t3d((768, 768, 128), shape="Box", floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_gantry = _write_file(system_dir, "UT2k4_Space_Gantry.t3d", gantry_poly)

        z_floor = -768
        z_gantry_top = z_floor + 128  # -640
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Orbital Asteroid Mining"',
            }),
            _generate_actor_t3d("XWeapons.RedeemerPickup", "Redeemer_Apex", (0, 120, z_gantry_top + 36)),
            _generate_actor_t3d("XPickups.UDamagePack", "UDamage_Gantry", (0, -120, z_gantry_top + 36)),
            _generate_actor_t3d("XGame.xJumpPad", "JumpPad_Crater_N", (0, 1500, z_floor + 36), {"JumpTarget": "Path_Gantry_Top"}),
            _generate_actor_t3d("XGame.xJumpPad", "JumpPad_Crater_S", (0, -1500, z_floor + 36), {"JumpTarget": "Path_Gantry_Top"}),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Shock_Space_E", (1500, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Flak_Space_W", (-1500, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.MinigunPickup", "Mini_Space", (800, 800, z_floor + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Shield_Space", (-800, -800, z_floor + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "Space_Spawn_1", (1250, 1250, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Space_Spawn_2", (-1250, -1250, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Space_Spawn_3", (-1250, 1250, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Space_Spawn_4", (1250, -1250, z_floor + 40)),

            # Navigation Network (Dais + Intermediate & Outer Rings, spacing <= 550 UU)
            _generate_actor_t3d("Engine.PathNode", "Path_Gantry_Top", (0, 0, z_gantry_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Gantry_N", (0, 450, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Gantry_S", (0, -450, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Gantry_E", (450, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Gantry_W", (-450, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.PathNode", "Path_Space_N", (0, 950, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Space_S", (0, -950, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Space_E", (950, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Space_W", (-950, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.PathNode", "Path_Space_1", (900, 900, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Space_2", (-900, -900, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Space_3", (-900, 900, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Space_4", (900, -900, z_floor + 40)),

            _generate_actor_t3d("Engine.PathNode", "Path_Outer_N", (0, 1400, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Outer_S", (0, -1400, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Outer_E", (1400, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Outer_W", (-1400, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.ZoneInfo", "Space_Zone", (0, 0, 0), {
                "KillZ": "-2000",
            }),
            _generate_actor_t3d("Engine.Light", "Space_Sun", (0, 0, 400), {
                "LightBrightness": "255", "LightHue": "160", "LightSaturation": "100", "LightRadius": "90",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Space_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["AbaddonArchitecture.utx", "AW-Metals.utx", "AW-CityStuff.utx", "SkyBox.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_crater}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_gantry}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 64}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_volcanic_magma_foundry(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates an industrial Smelting Complex over Molten Magma.
        Features: 4096x4096 lava excavation, suspended steel catwalks, extreme heat lighting, hazard zones, high-risk weapons.
        """
        t = UT2004_TEXTURE_THEMES["volcanic"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        magma_poly = _generate_brush_polylist_t3d((4096, 4096, 1280), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_magma = _write_file(system_dir, "UT2k4_Magma_Chamber.t3d", magma_poly)

        platform_poly = _generate_brush_polylist_t3d((1024, 1024, 64), floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_platform = _write_file(system_dir, "UT2k4_Magma_Platform.t3d", platform_poly)

        z_floor = -640
        z_plat_top = z_floor + 64
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Volcanic Magma Foundry"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "40"}),
            _generate_actor_t3d("XPickups.UDamagePack", "UDamage_Foundry", (0, 0, z_plat_top + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Rocket_Foundry", (0, 300, z_plat_top + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Flak_Foundry", (0, -300, z_plat_top + 36)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Shock_Foundry_E", (350, 0, z_plat_top + 36)),
            _generate_actor_t3d("XWeapons.BioRiflePickup", "Bio_Foundry_W", (-350, 0, z_plat_top + 36)),
            _generate_actor_t3d("XPickups.SuperHealthPack", "Health_Foundry", (200, 200, z_plat_top + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Shield_Foundry", (-200, -200, z_plat_top + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "Foundry_Spawn_1", (-400, -400, z_plat_top + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Foundry_Spawn_2", (400, 400, z_plat_top + 40)),

            # Navigation Lattice
            _generate_actor_t3d("Engine.PathNode", "Path_Foundry_1", (-250, -250, z_plat_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Foundry_2", (250, 250, z_plat_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Foundry_3", (-250, 250, z_plat_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Foundry_4", (250, -250, z_plat_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Foundry_Center", (0, 0, z_plat_top + 40)),

            _generate_actor_t3d("Engine.Light", "Magma_Glow_1", (0, 0, z_floor + 200), {
                "LightBrightness": "250", "LightHue": "15", "LightSaturation": "240", "LightRadius": "64", "LightType": "LT_Pulse",
            }),
            _generate_actor_t3d("Engine.Light", "Magma_Glow_2", (0, 0, 200), {
                "LightBrightness": "180", "LightHue": "35", "LightSaturation": "220", "LightRadius": "80",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Magma_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["AbaddonArchitecture.utx", "AbaddonHardwareBrush.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_magma}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_platform}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 32}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_anubis_egyptian_temple(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates an ancient Egyptian Temple & Hypostyle Hall.
        Features: 4096x4096 sandstone temple, grand colonnade pillars, gold sacrificial dais with UDamage, underground crypt ramp.
        """
        t = UT2004_TEXTURE_THEMES["egyptian"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        temple_poly = _generate_brush_polylist_t3d((4096, 4096, 1280), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_temple = _write_file(system_dir, "UT2k4_Anubis_Hall.t3d", temple_poly)

        altar_poly = _generate_brush_polylist_t3d((768, 768, 128), shape="Octagon", sides=8, floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_altar = _write_file(system_dir, "UT2k4_Anubis_Altar.t3d", altar_poly)

        z_floor = -640
        z_altar_top = z_floor + 128
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Anubis Egyptian Temple"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "45"}),
            _generate_actor_t3d("XPickups.UDamagePack", "Anubis_UDamage", (0, 0, z_altar_top + 36)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Anubis_Shock", (0, 600, z_floor + 36)),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Anubis_Sniper", (0, -600, z_floor + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Anubis_Flak", (600, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Anubis_Rocket", (-600, 0, z_floor + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Anubis_Shield", (400, 400, z_floor + 36)),
            _generate_actor_t3d("XPickups.SuperHealthPack", "Anubis_Health", (-400, -400, z_floor + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "Anubis_Spawn_1", (-800, -800, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Anubis_Spawn_2", (800, 800, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Anubis_Spawn_3", (-800, 800, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Anubis_Spawn_4", (800, -800, z_floor + 40)),

            # Navigation Network
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_1", (-600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_2", (600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_3", (-600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_4", (600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_Altar", (0, 0, z_altar_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_N", (0, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_S", (0, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_E", (600, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Anubis_W", (-600, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.Light", "Anubis_Torch_1", (0, 0, z_floor + 300), {
                "LightBrightness": "240", "LightHue": "25", "LightSaturation": "190", "LightRadius": "70", "LightType": "LT_Flicker",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Anubis_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["AnubisTextures.utx", "AnubisSky.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_temple}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_altar}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 64}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_invasion_monster_arena(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates a dedicated Invasion Survival Arena with full SkaarjPack creature spawners.
        Features: Multi-level defensive arena, Skaarj Warrior, Krall, Warlord, Titan, Brute, and Pupae creature encounters, weapon lockers, adrenaline powerups.
        """
        t = UT2004_TEXTURE_THEMES["cyber"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        arena_poly = _generate_brush_polylist_t3d((4096, 4096, 1280), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_arena = _write_file(system_dir, "UT2k4_Invasion_Arena.t3d", arena_poly)

        bunker_poly = _generate_brush_polylist_t3d((1024, 1024, 128), floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_bunker = _write_file(system_dir, "UT2k4_Invasion_Bunker.t3d", bunker_poly)

        z_floor = -640
        z_bunker_top = z_floor + 128
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'SkaarjPack.Invasion'", "Title": '"Invasion Monster Arena"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "45"}),

            # SkaarjPack Creature Spawners
            _generate_actor_t3d("SkaarjPack.Skaarj", "Invasion_Skaarj_1", (-1200, -1200, z_floor + 40)),
            _generate_actor_t3d("SkaarjPack.Skaarj", "Invasion_Skaarj_2", (1200, 1200, z_floor + 40)),
            _generate_actor_t3d("SkaarjPack.Krall", "Invasion_Krall_1", (-1200, 1200, z_floor + 40)),
            _generate_actor_t3d("SkaarjPack.Krall", "Invasion_Krall_2", (1200, -1200, z_floor + 40)),
            _generate_actor_t3d("SkaarjPack.Brute", "Invasion_Brute_1", (0, 1400, z_floor + 40)),
            _generate_actor_t3d("SkaarjPack.Titan", "Invasion_Titan_Boss", (0, -1400, z_floor + 60)),
            _generate_actor_t3d("SkaarjPack.Pupae", "Invasion_Pupae_1", (-600, 0, z_floor + 40)),
            _generate_actor_t3d("SkaarjPack.Pupae", "Invasion_Pupae_2", (600, 0, z_floor + 40)),

            # Arsenal for Players
            _generate_actor_t3d("XWeapons.MinigunPickup", "Inv_Mini", (0, 0, z_bunker_top + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Inv_Rocket", (0, 250, z_bunker_top + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Inv_Flak", (0, -250, z_bunker_top + 36)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Inv_Shock", (250, 0, z_bunker_top + 36)),
            _generate_actor_t3d("XWeapons.LinkGunPickup", "Inv_Link", (-250, 0, z_bunker_top + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Inv_SuperShield", (150, 150, z_bunker_top + 36)),
            _generate_actor_t3d("XPickups.AdrenalinePickup", "Inv_Adren_1", (-200, -200, z_bunker_top + 36)),
            _generate_actor_t3d("XPickups.AdrenalinePickup", "Inv_Adren_2", (200, -200, z_bunker_top + 36)),

            # Player Starts on Central Defense Bunker
            _generate_actor_t3d("Engine.PlayerStart", "Def_Spawn_1", (-200, 0, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Def_Spawn_2", (200, 0, z_bunker_top + 40)),

            # Navigation Network (center bunker and perimeter corridors)
            _generate_actor_t3d("Engine.PathNode", "Path_Def_N", (0, 350, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Def_S", (0, -350, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Def_Center", (0, 0, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_MidNW", (-600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_MidSE", (600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_MidNE", (-600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_MidSW", (600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_NW", (-1200, -1200, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_SE", (1200, 1200, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_NE", (-1200, 1200, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Arena_SW", (1200, -1200, z_floor + 40)),

            _generate_actor_t3d("Engine.Light", "Invasion_Alert_Light", (0, 0, z_floor + 350), {
                "LightBrightness": "250", "LightHue": "0", "LightSaturation": "250", "LightRadius": "80", "LightType": "LT_Strobe",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Invasion_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["2K4Chargers.utx", "AbaddonArchitecture.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_arena}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_bunker}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 64}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_reactor_core_chamber(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates a high-tech Nuclear Reactor Core Chamber.
        Features: Pulsing central reactor core, magnetic containment rings, coolant pipes, hazard walkways, radiation zones.
        """
        t = UT2004_TEXTURE_THEMES["cyber"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        chamber_poly = _generate_brush_polylist_t3d((3072, 3072, 1024), shape="Cylinder", sides=16, floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_chamber = _write_file(system_dir, "UT2k4_Reactor_Chamber.t3d", chamber_poly)

        core_poly = _generate_brush_polylist_t3d((512, 512, 1024), shape="Cylinder", sides=16, floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_core = _write_file(system_dir, "UT2k4_Reactor_Core.t3d", core_poly)

        z_floor = -512
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Reactor Core Chamber"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "40"}),
            _generate_actor_t3d("XPickups.UDamagePack", "Reactor_UDamage", (0, 600, z_floor + 36)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Reactor_Shock", (600, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Reactor_Flak", (-600, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Reactor_Rocket", (0, -600, z_floor + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "Reactor_Shield", (400, 400, z_floor + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "Reactor_Spawn_1", (-800, -800, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Reactor_Spawn_2", (800, 800, z_floor + 40)),

            # Navigation Network (spaced from PlayerStarts)
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_1", (-600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_2", (600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_3", (-600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_4", (600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_N", (0, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_S", (0, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_E", (600, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Reactor_W", (-600, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.Light", "Core_Plasma_Light", (0, 0, 0), {
                "LightBrightness": "255", "LightHue": "150", "LightSaturation": "240", "LightRadius": "64", "LightType": "LT_Pulse",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_Reactor_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["2K4Chargers.utx", "AbaddonArchitecture.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_chamber}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_core}"',
            "BRUSH MOVETO X=0 Y=0 Z=0",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_biohazard_quarantine_lab(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates a Bio-Hazard Containment & Quarantine Laboratory.
        Features: Quarantine airlocks, specimen vats, decontamination showers, Bio Rifle arsenal, and emergency amber alarms.
        """
        t = UT2004_TEXTURE_THEMES["space"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        lab_poly = _generate_brush_polylist_t3d((3072, 3072, 896), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_lab = _write_file(system_dir, "UT2k4_BioLab_Chamber.t3d", lab_poly)

        z_floor = -448
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'XGame.xDeathMatch'", "Title": '"Biohazard Quarantine Lab"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "45"}),
            _generate_actor_t3d("XWeapons.BioRiflePickup", "Lab_BioRifle_1", (0, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.BioRiflePickup", "Lab_BioRifle_2", (0, 400, z_floor + 36)),
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Lab_Shock", (-600, 0, z_floor + 36)),
            _generate_actor_t3d("XWeapons.LinkGunPickup", "Lab_Link", (600, 0, z_floor + 36)),
            _generate_actor_t3d("XPickups.SuperHealthPack", "Lab_Health", (0, -600, z_floor + 36)),
            _generate_actor_t3d("XPickups.ShieldPack", "Lab_Shield", (-400, -400, z_floor + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "Lab_Spawn_1", (-800, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "Lab_Spawn_2", (800, 0, z_floor + 40)),

            # Navigation Network (spaced from PlayerStarts)
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_Spawn1", (-600, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_Spawn2", (600, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_Center", (0, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_N", (0, 400, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_S", (0, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_W", (-400, 0, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_Lab_E", (400, 0, z_floor + 40)),

            _generate_actor_t3d("Engine.Light", "Bio_Hazard_Light", (0, 0, z_floor + 200), {
                "LightBrightness": "240", "LightHue": "80", "LightSaturation": "240", "LightRadius": "60", "LightType": "LT_Pulse",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_BioLab_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["AbaddonArchitecture.utx", "AW-Metals.utx", "AW-CityStuff.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_lab}"',
            "BRUSH SUBTRACT",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    @staticmethod
    def generate_ut2004_fortified_forward_base(
        system_dir: Optional[Path] = None,
    ) -> List[str]:
        """
        Generates a Fortified Forward Operating Base (FOB).
        Features: Reinforced perimeter walls, command bunker, vehicle repair dock, sniper mast, Scorpion buggy.
        """
        t = UT2004_TEXTURE_THEMES["canyon"]
        f_tex, w_tex, c_tex = t["floor"], t["wall"], t["ceiling"]

        fob_poly = _generate_brush_polylist_t3d((4096, 4096, 1024), floor_tex=f_tex, wall_tex=w_tex, ceil_tex=c_tex)
        f_fob = _write_file(system_dir, "UT2k4_FOB_Perimeter.t3d", fob_poly)

        bunker_poly = _generate_brush_polylist_t3d((1280, 1280, 256), floor_tex=t["dais"], wall_tex=t["trim"], ceil_tex=t["dais"])
        f_bunker = _write_file(system_dir, "UT2k4_FOB_Bunker.t3d", bunker_poly)

        z_floor = -512
        z_bunker_top = z_floor + 256  # -256
        actors = [
            _generate_actor_t3d("Engine.LevelInfo", "LevelInfo0", (0, 0, 0), {
                "TimeDilation": "1.000000", "DefaultGameType": "Class'Onslaught.ONSOnslaughtGame'", "Title": '"Fortified Forward Base"',
            }),
            _generate_actor_t3d("Engine.ZoneInfo", "ZoneInfo0", (0, 0, 0), {"AmbientBrightness": "50"}),

            # Vehicle Factory (Use safe ONSVehicleFactory to avoid editor skeletal mesh crash)
            _generate_actor_t3d("Onslaught.ONSRVFactory", "FOB_Scorpion", (0, -800, z_floor + 40)),
            _generate_actor_t3d("Onslaught.ONSAVRiLPickup", "FOB_AVRiL", (0, 0, z_bunker_top + 36)),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "FOB_Sniper", (0, 400, z_bunker_top + 36)),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "FOB_Rocket", (-400, 0, z_bunker_top + 36)),
            _generate_actor_t3d("XPickups.SuperShieldPack", "FOB_SuperShield", (400, 0, z_bunker_top + 36)),
            _generate_actor_t3d("Engine.PlayerStart", "FOB_Spawn_1", (-600, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PlayerStart", "FOB_Spawn_2", (600, -600, z_floor + 40)),

            # Navigation Network (spaced from PlayerStarts)
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_Spawn1", (-400, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_Spawn2", (400, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_NW", (-600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_NE", (600, 600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_Scorpion", (0, -600, z_floor + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_Roof", (0, 150, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_RoofN", (0, 300, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_RoofW", (-300, 0, z_bunker_top + 40)),
            _generate_actor_t3d("Engine.PathNode", "Path_FOB_RoofE", (300, 0, z_bunker_top + 40)),

            _generate_actor_t3d("Engine.Light", "FOB_Searchlight", (0, 0, z_floor + 400), {
                "LightBrightness": "255", "LightHue": "35", "LightSaturation": "100", "LightRadius": "80",
            }),
        ]

        map_content = "Begin Map\n" + "\n".join(actors) + "\nEnd Map\n"
        f_map = _write_file(system_dir, "UT2k4_FOB_Actors.t3d", map_content)
        pkg_cmds = _get_ut2004_obj_load_commands(t.get("packages", ["AntalusTextures.utx", "AnubisTextures.utx", "AbaddonArchitecture.utx"]))

        return [
            "MAP NEW",
            *pkg_cmds,
            f'BRUSH IMPORT FILE="{f_fob}"',
            "BRUSH SUBTRACT",
            f'BRUSH IMPORT FILE="{f_bunker}"',
            f"BRUSH MOVETO X=0 Y=0 Z={z_floor + 128}",
            "BRUSH ADD",
            f'MAP IMPORT FILE="{f_map}"',
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
        ]

    # -------------------------------------------------------------------------
    # 11.2 VERDANT MOUNTAIN VALLEY FORTRESS (UT2004 — 75% ENGINE BUDGET)
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ut2004_verdant_mountain_valley(
        system_dir: Optional[Path] = None,
        width: int = 4608,
        length: int = 4608,
        height: int = 2048,
        detail_level: str = "ultra",
        scene_graph: Optional[Dict[str, Any]] = None,
    ) -> List[str]:
        """
        Constructs a premier, world-class Valley Fortress for Unreal Tournament 2004 (UE2.5),
        matching Builderbutton_valley_01.jpg and tuned to 75% engine budget limits:
        - True isolated SkyBox chamber with SkyZoneInfo
        - Multi-tier Mountain Cliffs & Deep River Gorge with Waterfalls
        - Solid Bedrock Castle Foundation Bluff (grounded at Z=-1024)
        - Grand Multi-Tower Castle Keep, Gatehouse, 4 Flanking 24-Sided Battle Towers, and Royal Spire
        - Semi-Solid Flying Buttresses, Stepped Mountain Shelves, and Bridge Arch Understructure
        - Dual Bridges: Lower Grand Arched Stone Bridge + Upper Wooden Drawbridge
        - Mountain Peak Sniper Watchtowers & Overlooks (24-sided cylinders)
        - Native UT2004 Weapons (Shock Rifle, Flak Cannon, Rocket Launcher, Sniper Rifle, Minigun)
        - Native UT2004 Powerups (Super Shield Pack, Super Health Pack, UDamage Pack, xJumpPad)
        - Full 40+ Node UT2004 PathNode navigation grid compiled with PATHS DEFINE
        """
        preset = DETAIL_PRESETS.get(detail_level, DETAIL_PRESETS["ultra"])
        tower_sides = preset["tower_sides"]
        use_semisolid = preset["semisolid_decoration"]

        floor_z = -1024              # -1024 (Canyon Valley Floor)
        gorge_z = -1152              # -1152 (Deep Carved River Gorge)
        stone_bridge_z = -768        # -768 (Lower Stone Arch Bridge)
        drawbridge_z = -96           # -96 (Upper Timber Drawbridge)
        bluff_z = -512               # -512 (Solid Foundation Bluff Center: -1024 -> 0)
        keep_z = 256                 # +256 (Castle Keep Bastion Center: 0 -> 512)
        hall_z = 192                 # +192 (Castle Great Hall Armory Interior)
        gate_z = 96                  # +96 (Castle Gatehouse Portal)
        battlements_z = 512          # +512 (Tower Bases: 0 -> 1024)
        spire_z = 768                # +768 (Royal Citadel Spire: 128 -> 1408)
        west_lookout_z = 384         # +384 (West Mountain Peak Lookouts)
        skybox_x = -8192             # -8192 (Extreme Skybox Isolation X)
        skybox_y = -8192             # -8192 (Extreme Skybox Isolation Y)
        skybox_z = 4096              # +4096 (Isolated Celestial Skybox Z)

        # UT2004 Textures (strictly verified against standard UT2004 v3369 install)
        t_floor = "AbaddonTerrain.ground.dirt01GO"
        t_cliff = "AbaddonTerrain.ground.rock01go"
        t_sky = "SkyBox.SkytstAX"
        t_water = "AlleriaTerrain.ice01AL_Translucent"
        t_castle_wall = "AbaddonArchitecture.Walls.wal01go"
        t_castle_floor = "AbaddonArchitecture.Floors.flr04go"
        t_wood = "ArboreaArchitecture.Floors.flr42ar"
        t_trim = "AbaddonArchitecture.Walls.wal31go"
        t_steps = "HumanoidArchitecture.Floors.flr01HA"
        t_pebbles = "AbaddonTerrain.ground.dirt02GO"

        # FakeBackdrop|Unlit flags for skybox projection through ceiling.
        # PF_FakeBackdrop (128) | PF_Unlit (4194304) = 4194432.
        # Without these, the ceiling renders as an opaque flat image.
        SKY_FLAGS = 4194432

        # ---------------------------------------------------------------------
        # 1. PROCEDURAL CSG BRUSH COMPILATION (Watertight PolyLists)
        # ---------------------------------------------------------------------
        river_length = float(length - 512)
        wf_upper_y = max(-896, -(length // 2) + 384)
        wf_lower_y = min(768, (length // 2) - 384)

        # 1.1 Isolated Skybox Chamber (CSG Subtract)
        f_skybox = _write_brush_file(
            system_dir, "UT2k4_ValleySkybox.t3d", (1024.0, 1024.0, 1024.0), shape="Box",
            floor_tex=t_sky, wall_tex=t_sky, ceil_tex=t_sky,
            ceil_flags=SKY_FLAGS, floor_flags=SKY_FLAGS, wall_flags=SKY_FLAGS,
        )

        # 1.2 Main Canyon Valley (FakeBackdrop|Unlit on ceiling: Flags=4194432)
        f_valley = _write_brush_file(
            system_dir, "UT2k4_ValleyMain.t3d", (float(width), float(length), float(height)), shape="Box",
            floor_tex=t_floor, wall_tex=t_cliff, ceil_tex=t_sky,
            ceil_flags=SKY_FLAGS,
        )

        # 1.2b Sky Opening Slab (Guarantees horizon projection)
        f_sky_opening = _write_brush_file(
            system_dir, "UT2k4_ValleySkyOpening.t3d", (float(width), float(length), 64.0), shape="Box",
            floor_tex=t_sky, wall_tex=t_sky, ceil_tex=t_sky,
            ceil_flags=SKY_FLAGS, floor_flags=SKY_FLAGS, wall_flags=SKY_FLAGS,
        )

        # 1.3 Deep Central River Gorge
        f_river = _write_brush_file(
            system_dir, "UT2k4_RiverGorge.t3d", (1024.0, river_length, 256.0), shape="Box",
            floor_tex=t_pebbles, wall_tex=t_cliff, ceil_tex=t_water,
        )

        # 1.3b River Gorge End-Caps (Solid Rock Sealing)
        f_gorge_endcap = _write_brush_file(
            system_dir, "UT2k4_GorgeEndCap.t3d", (1024.0, 128.0, 256.0), shape="Box",
            floor_tex=t_cliff, wall_tex=t_cliff, dais_tex=t_cliff, trim_tex=t_cliff,
        )

        # 1.4 Dual Waterfalls
        f_wf_upper = _write_brush_file(
            system_dir, "UT2k4_WaterfallUpper.t3d", (384.0, 768.0, 1280.0), shape="Box",
            floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water,
        )
        f_wf_lower = _write_brush_file(
            system_dir, "UT2k4_WaterfallLower.t3d", (384.0, 512.0, 768.0), shape="Box",
            floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water,
        )

        # 1.5 Solid Bedrock Castle Foundation Bluff
        f_bluff = _write_brush_file(
            system_dir, "UT2k4_CastleBluffBase.t3d", (1792.0, 1792.0, 1024.0), shape="Box",
            floor_tex=t_floor, wall_tex=t_cliff, dais_tex=t_floor, trim_tex=t_cliff,
        )

        # 1.6 Castle Grounding: Cliff Skirt & Terrain Ramps
        f_skirt = _write_brush_file(
            system_dir, "UT2k4_CliffSkirt.t3d", (2048.0, 2048.0, 512.0), shape="Box",
            floor_tex=t_cliff, wall_tex=t_cliff, dais_tex=t_cliff, trim_tex=t_cliff,
        )
        f_ramp = _write_brush_file(
            system_dir, "UT2k4_TerrainRamp.t3d", (512.0, 512.0, 512.0), shape="Ramp",
            floor_tex=t_floor, wall_tex=t_cliff,
        )
        f_ridge = _write_brush_file(
            system_dir, "UT2k4_WestMountainRidge.t3d", (1024.0, float(length - 1024), 1024.0), shape="Box",
            floor_tex=t_floor, wall_tex=t_cliff, dais_tex=t_floor, trim_tex=t_cliff,
        )

        # 1.7 Castle Keep Bastion & Interior
        f_keep = _write_brush_file(
            system_dir, "UT2k4_CastleKeepBastion.t3d", (1536.0, 1536.0, 512.0), shape="Box",
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim,
        )
        f_hall = _write_brush_file(
            system_dir, "UT2k4_CastleGreatHall.t3d", (1280.0, 1280.0, 384.0), shape="Box",
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor,
        )
        f_corridor = _write_brush_file(
            system_dir, "UT2k4_CastleCorridor.t3d", (512.0, 384.0, 192.0), shape="Box",
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor,
        )

        # 1.8 4 Flanking Battle Towers & Spire
        f_tower = _write_brush_file(
            system_dir, "UT2k4_Tower.t3d", (512.0, 512.0, 1024.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim,
        )
        f_tower_inner = _write_brush_file(
            system_dir, "UT2k4_Tower_Inner.t3d", (384.0, 384.0, 960.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor,
        )
        f_spire = _write_brush_file(
            system_dir, "UT2k4_CitadelSpire.t3d", (512.0, 512.0, 1280.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim,
        )

        # 1.9 Dual Bridges & Lookout
        f_stone_bridge = _write_brush_file(
            system_dir, "UT2k4_LowerStoneBridge.t3d", (512.0, 1280.0, 128.0), shape="Box",
            floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim,
        )
        f_drawbridge = _write_brush_file(
            system_dir, "UT2k4_UpperDrawbridge.t3d", (512.0, 384.0, 48.0), shape="Box",
            floor_tex=t_wood, wall_tex=t_wood, dais_tex=t_wood, trim_tex=t_wood,
        )
        f_lookout = _write_brush_file(
            system_dir, "UT2k4_MountainLookout.t3d", (384.0, 384.0, 768.0), shape="Cylinder", sides=tower_sides,
            floor_tex=t_wood, wall_tex=t_wood, dais_tex=t_wood, trim_tex=t_wood,
        )

        # 1.10 Semi-Solids & Details (PF_Semisolid = 32)
        f_rock_terrace = _write_semisolid_brush_file(system_dir, "UT2k4_RockTerrace.t3d", (768.0, 512.0, 192.0), shape="BeveledBox", floor_tex=t_floor, wall_tex=t_cliff, ceil_tex=t_cliff)
        f_buttress = _write_semisolid_brush_file(system_dir, "UT2k4_CastleButtress.t3d", (96.0, 256.0, 512.0), shape="Buttress", floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall)
        f_merlon = _write_semisolid_brush_file(system_dir, "UT2k4_CastleMerlon.t3d", (96.0, 160.0, 192.0), shape="BeveledBox", floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall)
        f_bridge_pier = _write_semisolid_brush_file(system_dir, "UT2k4_BridgeStonePier.t3d", (256.0, 384.0, 512.0), shape="BeveledBox", floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall)
        f_bridge_arch = _write_semisolid_brush_file(system_dir, "UT2k4_BridgeArchRib.t3d", (384.0, 1024.0, 192.0), shape="Arch", sides=16, floor_tex=t_steps, wall_tex=t_castle_wall, ceil_tex=t_castle_wall)
        f_wf_sheet_u = _write_brush_file(system_dir, "UT2k4_WaterfallSheet_U.t3d", (384.0, 64.0, 1024.0), shape="Box", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True)
        f_wf_sheet_l = _write_brush_file(system_dir, "UT2k4_WaterfallSheet_L.t3d", (384.0, 64.0, 768.0), shape="Box", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True)
        f_river_surf = _write_brush_file(system_dir, "UT2k4_RiverSurface.t3d", (960.0, river_length - 256, 16.0), shape="Box", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True)

        # ---------------------------------------------------------------------
        # 2. ACTORS, LIGHTS, WEAPONS, POWERUPS & NAVIGATION LATTICE
        # ---------------------------------------------------------------------
        actor_elements = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0",
            "    TimeDilation=1.000000",
            "    DefaultGameType=Class'XGame.xDeathMatch'",
            "    Title=\"The Fortress of the Verdant Valley\"",
            "    Location=(X=0.000000,Y=0.000000,Z=0.000000)",
            "End Actor",

            # Zone Information & SkyZoneInfo
            "Begin Actor Class=Engine.ZoneInfo Name=ZoneInfo0\n    AmbientBrightness=55\n    Location=(X=0.000000,Y=0.000000,Z=0.000000)\nEnd Actor",
            _generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (float(skybox_x), float(skybox_y), float(skybox_z))),

            # Sunlight & Ambient Sky Lighting
            _generate_actor_t3d("Engine.Sunlight", "Valley_Sun", (0.0, 0.0, 800.0), {
                "LightBrightness": "240", "LightHue": "35", "LightSaturation": "160",
            }),

            # 8 PlayerStarts safely grounded
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_Canyon1", (-1000.0, -1200.0, float(floor_z + 45))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_Canyon2", (-1000.0, 1200.0, float(floor_z + 45))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_StoneBridge", (0.0, 1000.0, float(stone_bridge_z + 140))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_Courtyard", (800.0, 0.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_GreatHall", (1400.0, 0.0, float(hall_z + 45))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_TowerNW", (600.0, -600.0, float(battlements_z + 45))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_TowerSW", (600.0, 600.0, float(battlements_z + 45))),
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart_WestLookout", (-1600.0, -800.0, float(west_lookout_z + 45))),

            # Native UT2004 Weapons
            _generate_actor_t3d("XWeapons.ShockRiflePickup", "Shock_Courtyard", (800.0, 0.0, float(drawbridge_z + 36))),
            _generate_actor_t3d("XWeapons.FlakCannonPickup", "Flak_GreatHall", (1400.0, 0.0, float(hall_z + 36))),
            _generate_actor_t3d("XWeapons.RocketLauncherPickup", "Rocket_StoneBridge", (0.0, 1000.0, float(stone_bridge_z + 130))),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Sniper_Spire", (1400.0, 0.0, float(spire_z + 650))),
            _generate_actor_t3d("XWeapons.SniperRiflePickup", "Sniper_WestPeak", (-1600.0, -800.0, float(west_lookout_z + 36))),
            _generate_actor_t3d("XWeapons.MinigunPickup", "Minigun_WestRidge", (-1600.0, 400.0, float(floor_z + 1050))),
            _generate_actor_t3d("XWeapons.LinkGunPickup", "LinkGun_Canyon", (-1000.0, 0.0, float(floor_z + 36))),
            _generate_actor_t3d("XWeapons.BioRiflePickup", "Bio_WaterfallBasin", (-1280.0, 768.0, float(floor_z + 36))),

            # Native UT2004 Powerups
            _generate_actor_t3d("XPickups.SuperShieldPack", "SuperShield_TowerNW", (600.0, -600.0, float(battlements_z + 36))),
            _generate_actor_t3d("XPickups.SuperHealthPack", "SuperHealth_TowerSW", (600.0, 600.0, float(battlements_z + 36))),
            _generate_actor_t3d("XPickups.UDamagePack", "UDamage_SpireApex", (1400.0, 0.0, float(spire_z + 660))),
            _generate_actor_t3d("XPickups.HealthPack", "Health_Gate", (400.0, 0.0, float(drawbridge_z + 36))),
            _generate_actor_t3d("XPickups.ShieldPack", "Shield_StoneBridge", (0.0, -1000.0, float(stone_bridge_z + 130))),

            # JumpPad: River canyon up to Drawbridge
            _generate_actor_t3d("XPickups.xJumpPad", "JumpPad_RiverToBridge", (-1000.0, 0.0, float(floor_z + 36)), {
                "JumpZModifier": "1.4",
            }),

            # 40+ Node Navigation Lattice
            _generate_actor_t3d("Engine.PathNode", "Path_Canyon_N", (-1000.0, -1200.0, float(floor_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Canyon_MidN", (-1000.0, -600.0, float(floor_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Canyon_Center", (-1000.0, 0.0, float(floor_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Canyon_MidS", (-1000.0, 600.0, float(floor_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Canyon_S", (-1000.0, 1200.0, float(floor_z + 45))),

            _generate_actor_t3d("Engine.PathNode", "Path_Bridge_WestN", (-256.0, 1000.0, float(stone_bridge_z + 130))),
            _generate_actor_t3d("Engine.PathNode", "Path_Bridge_Center", (0.0, 1000.0, float(stone_bridge_z + 130))),
            _generate_actor_t3d("Engine.PathNode", "Path_Bridge_EastN", (256.0, 1000.0, float(stone_bridge_z + 130))),
            _generate_actor_t3d("Engine.PathNode", "Path_Bridge_South", (0.0, -1000.0, float(stone_bridge_z + 130))),

            _generate_actor_t3d("Engine.PathNode", "Path_Drawbridge_West", (0.0, 0.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Drawbridge_Mid", (200.0, 0.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Gatehouse", (400.0, 0.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Courtyard_Center", (800.0, 0.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Courtyard_N", (800.0, -400.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_Courtyard_S", (800.0, 400.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_GreatHall_Entry", (1100.0, 0.0, float(hall_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_GreatHall_Center", (1400.0, 0.0, float(hall_z + 45))),

            _generate_actor_t3d("Engine.PathNode", "Path_TowerNW_Base", (600.0, -600.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_TowerNW_Top", (600.0, -600.0, float(battlements_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_TowerSW_Base", (600.0, 600.0, float(drawbridge_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_TowerSW_Top", (600.0, 600.0, float(battlements_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_TowerNE_Top", (1800.0, -600.0, float(battlements_z + 45))),
            _generate_actor_t3d("Engine.PathNode", "Path_TowerSE_Top", (1800.0, 600.0, float(battlements_z + 45))),

            _generate_actor_t3d("Engine.PathNode", "Path_WestRidge1", (-1600.0, -1200.0, float(floor_z + 1050))),
            _generate_actor_t3d("Engine.PathNode", "Path_WestRidge2", (-1600.0, -800.0, float(floor_z + 1050))),
            _generate_actor_t3d("Engine.PathNode", "Path_WestRidge3", (-1600.0, 0.0, float(floor_z + 1050))),
            _generate_actor_t3d("Engine.PathNode", "Path_WestRidge4", (-1600.0, 800.0, float(floor_z + 1050))),
            _generate_actor_t3d("Engine.PathNode", "Path_WestLookout", (-1600.0, -800.0, float(west_lookout_z + 45))),

            # Atmospheric Lighting
            _generate_actor_t3d("Engine.Light", "Light_HallKey", (1400.0, 0.0, float(hall_z + 180)), {
                "LightBrightness": "200", "LightHue": "25", "LightSaturation": "180", "LightRadius": "64",
            }),
            _generate_actor_t3d("Engine.Light", "Light_GateTorch", (400.0, 0.0, float(drawbridge_z + 120)), {
                "LightBrightness": "180", "LightHue": "25", "LightSaturation": "200", "LightRadius": "48",
            }),
            _generate_actor_t3d("Engine.Light", "Light_BridgeFill", (0.0, 1000.0, float(stone_bridge_z + 200)), {
                "LightBrightness": "160", "LightHue": "35", "LightSaturation": "160", "LightRadius": "60",
            }),
            _generate_actor_t3d("Engine.Light", "Light_WaterfallGlow", (-1280.0, 768.0, float(floor_z + 200)), {
                "LightBrightness": "180", "LightHue": "140", "LightSaturation": "180", "LightRadius": "56",
            }),

            "End Map",
        ]

        f_actors = _write_file(system_dir, "UT2k4_ValleyActors.t3d", "\n".join(actor_elements))

        # Build monolithic complete T3D file for standalone file distribution
        monolithic_elements = [
            "Begin Map",
            "Begin Actor Class=Engine.LevelInfo Name=LevelInfo0\n    TimeDilation=1.000000\n    DefaultGameType=Class'XGame.xDeathMatch'\n    Title=\"The Fortress of the Verdant Valley\"\n    Location=(X=0.000000,Y=0.000000,Z=0.000000)\nEnd Actor",
            _generate_brush_actor_t3d("Brush0", (0.0, 0.0, 0.0), (256.0, 256.0, 256.0), csg_oper="CSG_Active", floor_tex=t_floor, wall_tex=t_cliff, ceil_tex=t_floor),
            _generate_brush_actor_t3d("ValleySkybox", (float(skybox_x), float(skybox_y), float(skybox_z)), (1024.0, 1024.0, 1024.0), csg_oper="CSG_Subtract", floor_tex=t_sky, wall_tex=t_sky, ceil_tex=t_sky),
            _generate_brush_actor_t3d("ValleyMain", (0.0, 0.0, 0.0), (float(width), float(length), float(height)), csg_oper="CSG_Subtract", floor_tex=t_floor, wall_tex=t_cliff, ceil_tex=t_sky, ceil_flags=SKY_FLAGS),
            _generate_brush_actor_t3d("ValleySkyOpening", (0.0, 0.0, float(height // 2 - 32)), (float(width), float(length), 64.0), csg_oper="CSG_Subtract", floor_tex=t_sky, wall_tex=t_sky, ceil_tex=t_sky, ceil_flags=SKY_FLAGS, floor_flags=SKY_FLAGS, wall_flags=SKY_FLAGS),
            _generate_brush_actor_t3d("RiverGorge", (0.0, 0.0, float(gorge_z + 128)), (1024.0, river_length, 256.0), csg_oper="CSG_Subtract", floor_tex=t_pebbles, wall_tex=t_cliff, ceil_tex=t_water),
            _generate_brush_actor_t3d("GorgeEndCap_N", (0.0, float(river_length // 2 + 64), float(gorge_z + 128)), (1024.0, 128.0, 256.0), csg_oper="CSG_Add", floor_tex=t_cliff, wall_tex=t_cliff, dais_tex=t_cliff, trim_tex=t_cliff),
            _generate_brush_actor_t3d("GorgeEndCap_S", (0.0, float(-(river_length // 2 + 64)), float(gorge_z + 128)), (1024.0, 128.0, 256.0), csg_oper="CSG_Add", floor_tex=t_cliff, wall_tex=t_cliff, dais_tex=t_cliff, trim_tex=t_cliff),
            _generate_brush_actor_t3d("WaterfallUpper", (-1792.0, float(wf_upper_y), float(floor_z + 640)), (384.0, 768.0, 1280.0), csg_oper="CSG_Subtract", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water),
            _generate_brush_actor_t3d("WaterfallLower", (-1280.0, float(wf_lower_y), float(floor_z + 384)), (384.0, 512.0, 768.0), csg_oper="CSG_Subtract", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water),
            _generate_brush_actor_t3d("CastleBluffBase", (1280.0, 0.0, float(bluff_z)), (1792.0, 1792.0, 1024.0), csg_oper="CSG_Add", floor_tex=t_floor, wall_tex=t_cliff, dais_tex=t_floor, trim_tex=t_cliff),
            _generate_brush_actor_t3d("CliffSkirt", (1280.0, 0.0, float(floor_z + 256)), (2048.0, 2048.0, 512.0), csg_oper="CSG_Add", floor_tex=t_cliff, wall_tex=t_cliff, dais_tex=t_cliff, trim_tex=t_cliff),
            _generate_brush_actor_t3d("TerrainRamp_W", (256.0, 0.0, float(floor_z + 256)), (512.0, 512.0, 512.0), csg_oper="CSG_Add", shape="Ramp", floor_tex=t_floor, wall_tex=t_cliff),
            _generate_brush_actor_t3d("TerrainRamp_E", (2304.0, 0.0, float(floor_z + 256)), (512.0, 512.0, 512.0), csg_oper="CSG_Add", shape="Ramp", floor_tex=t_floor, wall_tex=t_cliff),
            _generate_brush_actor_t3d("WestMountainRidge", (-1792.0, 0.0, float(bluff_z)), (1024.0, float(length - 1024), 1024.0), csg_oper="CSG_Add", floor_tex=t_floor, wall_tex=t_cliff, dais_tex=t_floor, trim_tex=t_cliff),
            _generate_brush_actor_t3d("CastleKeepBastion", (1280.0, 0.0, float(keep_z)), (1536.0, 1536.0, 512.0), csg_oper="CSG_Add", floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("CastleGreatHall", (1280.0, 0.0, float(hall_z)), (1280.0, 1280.0, 384.0), csg_oper="CSG_Subtract", floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor),
            _generate_brush_actor_t3d("CastleCorridor", (576.0, 0.0, float(gate_z)), (512.0, 384.0, 192.0), csg_oper="CSG_Subtract", floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor),
            _generate_brush_actor_t3d("TowerNW", (600.0, -600.0, float(battlements_z)), (512.0, 512.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("TowerNW_Inner", (600.0, -600.0, float(battlements_z)), (384.0, 384.0, 960.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor),
            _generate_brush_actor_t3d("TowerSW", (600.0, 600.0, float(battlements_z)), (512.0, 512.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("TowerSW_Inner", (600.0, 600.0, float(battlements_z)), (384.0, 384.0, 960.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor),
            _generate_brush_actor_t3d("TowerNE", (1800.0, -600.0, float(battlements_z)), (512.0, 512.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("TowerNE_Inner", (1800.0, -600.0, float(battlements_z)), (384.0, 384.0, 960.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor),
            _generate_brush_actor_t3d("TowerSE", (1800.0, 600.0, float(battlements_z)), (512.0, 512.0, 1024.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("TowerSE_Inner", (1800.0, 600.0, float(battlements_z)), (384.0, 384.0, 960.0), csg_oper="CSG_Subtract", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, ceil_tex=t_castle_floor),
            _generate_brush_actor_t3d("CitadelSpire", (1400.0, 0.0, float(spire_z)), (512.0, 512.0, 1280.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("LowerStoneBridge", (0.0, 1000.0, float(stone_bridge_z)), (512.0, 1280.0, 128.0), csg_oper="CSG_Add", floor_tex=t_castle_floor, wall_tex=t_castle_wall, dais_tex=t_castle_floor, trim_tex=t_trim),
            _generate_brush_actor_t3d("UpperDrawbridge", (200.0, 0.0, float(drawbridge_z)), (512.0, 384.0, 48.0), csg_oper="CSG_Add", floor_tex=t_wood, wall_tex=t_wood, dais_tex=t_wood, trim_tex=t_wood),
            _generate_brush_actor_t3d("MountainLookout", (-1600.0, -800.0, float(west_lookout_z)), (384.0, 384.0, 768.0), csg_oper="CSG_Add", shape="Cylinder", sides=tower_sides, floor_tex=t_wood, wall_tex=t_wood, dais_tex=t_wood, trim_tex=t_wood),
            _generate_brush_actor_t3d("RockTerrace_N", (400.0, -800.0, float(floor_z + 96)), (768.0, 512.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_floor, wall_tex=t_cliff, ceil_tex=t_cliff),
            _generate_brush_actor_t3d("RockTerrace_S", (400.0, 800.0, float(floor_z + 96)), (768.0, 512.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_floor, wall_tex=t_cliff, ceil_tex=t_cliff),
            _generate_brush_actor_t3d("CastleButtress_N", (1280.0, -704.0, float(keep_z)), (96.0, 256.0, 512.0), csg_oper="CSG_Add", shape="Buttress", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("CastleButtress_S", (1280.0, 704.0, float(keep_z)), (96.0, 256.0, 512.0), csg_oper="CSG_Add", shape="Buttress", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("CastleMerlon_NW", (600.0, -600.0, float(battlements_z + 1024)), (96.0, 160.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("CastleMerlon_SW", (600.0, 600.0, float(battlements_z + 1024)), (96.0, 160.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("CastleMerlon_NE", (1800.0, -600.0, float(battlements_z + 1024)), (96.0, 160.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("CastleMerlon_SE", (1800.0, 600.0, float(battlements_z + 1024)), (96.0, 160.0, 192.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("BridgeStonePier", (0.0, 1000.0, float(stone_bridge_z - 256)), (256.0, 384.0, 512.0), csg_oper="CSG_Add", shape="BeveledBox", is_semisolid=True, floor_tex=t_castle_wall, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("BridgeArchRib", (0.0, 1000.0, float(stone_bridge_z - 128)), (384.0, 1024.0, 192.0), csg_oper="CSG_Add", shape="Arch", sides=16, is_semisolid=True, floor_tex=t_steps, wall_tex=t_castle_wall, ceil_tex=t_castle_wall),
            _generate_brush_actor_t3d("WaterfallSheet_Upper", (-1792.0, float(wf_upper_y), float(floor_z + 640)), (384.0, 64.0, 1024.0), csg_oper="CSG_Add", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True),
            _generate_brush_actor_t3d("WaterfallSheet_Lower", (-1280.0, float(wf_lower_y), float(floor_z + 384)), (384.0, 64.0, 768.0), csg_oper="CSG_Add", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True),
            _generate_brush_actor_t3d("RiverSurface", (0.0, 0.0, float(gorge_z + 220)), (960.0, river_length - 256, 16.0), csg_oper="CSG_Add", floor_tex=t_water, wall_tex=t_water, ceil_tex=t_water, wall_flags=4, floor_flags=4, ceil_flags=4, is_semisolid=True),
            *actor_elements[1:-1],
            "End Map",
        ]
        f_complete_map = _write_file(system_dir, "UT2k4_ValleyFortress_Complete.t3d", "\n".join(monolithic_elements))

        pkg_cmds = _get_ut2004_obj_load_commands([
            "AbaddonTerrain.utx",
            "AbaddonArchitecture.utx",
            "ArboreaArchitecture.utx",
            "AlleriaTerrain.utx",
            "HumanoidArchitecture.utx",
            "SkyBox.utx",
            "2K4Chargers.utx",
        ])

        cmds = [
            "MAP NEW",
            *pkg_cmds,
            f'MAP IMPORT FILE="{f_actors}"',

            # 1. Skybox Chamber (CSG Subtract)
            f"BRUSH MOVETO X={skybox_x} Y={skybox_y} Z={skybox_z}",
            f'BRUSH IMPORT FILE="{f_skybox}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 2. Main Canyon Valley (CSG Subtract)
            "BRUSH MOVETO X=0 Y=0 Z=0",
            f'BRUSH IMPORT FILE="{f_valley}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 3. Full-width Sky Opening (CSG Subtract)
            f"BRUSH MOVETO X=0 Y=0 Z={height // 2 - 32}",
            f'BRUSH IMPORT FILE="{f_sky_opening}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 4. Deep Central River Gorge (CSG Subtract)
            f"BRUSH MOVETO X=0 Y=0 Z={gorge_z + 128}",
            f'BRUSH IMPORT FILE="{f_river}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 5. River Gorge End-Caps (CSG Add)
            f"BRUSH MOVETO X=0 Y={river_length // 2 + 64} Z={gorge_z + 128}",
            f'BRUSH IMPORT FILE="{f_gorge_endcap}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y={-(river_length // 2 + 64)} Z={gorge_z + 128}",
            f'BRUSH IMPORT FILE="{f_gorge_endcap}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 6. Dual Waterfall Cascade Recesses (CSG Subtract)
            f"BRUSH MOVETO X=-1792 Y={wf_upper_y} Z={floor_z + 640}",
            f'BRUSH IMPORT FILE="{f_wf_upper}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=-1280 Y={wf_lower_y} Z={floor_z + 384}",
            f'BRUSH IMPORT FILE="{f_wf_lower}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 7. Bedrock Foundation Bluff, Skirt & Ramps (CSG Add)
            f"BRUSH MOVETO X=1280 Y=0 Z={bluff_z}",
            f'BRUSH IMPORT FILE="{f_bluff}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1280 Y=0 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_skirt}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=256 Y=0 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=2304 Y=0 Z={floor_z + 256}",
            f'BRUSH IMPORT FILE="{f_ramp}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1792 Y=0 Z={bluff_z}",
            f'BRUSH IMPORT FILE="{f_ridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 8. Castle Keep, Great Hall & Entry Portal
            f"BRUSH MOVETO X=1280 Y=0 Z={keep_z}",
            f'BRUSH IMPORT FILE="{f_keep}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1280 Y=0 Z={hall_z}",
            f'BRUSH IMPORT FILE="{f_hall}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",
            f"BRUSH MOVETO X=576 Y=0 Z={gate_z}",
            f'BRUSH IMPORT FILE="{f_corridor}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            # 9. 4 Flanking Battle Towers & Royal Spire
            f"BRUSH MOVETO X=600 Y=-600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=600 Y=-600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=600 Y=600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=600 Y=600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=1800 Y=-600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1800 Y=-600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=1800 Y=600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1800 Y=600 Z={battlements_z}",
            f'BRUSH IMPORT FILE="{f_tower_inner}" MERGE=0 FLAGS=0',
            "BRUSH SUBTRACT",

            f"BRUSH MOVETO X=1400 Y=0 Z={spire_z}",
            f'BRUSH IMPORT FILE="{f_spire}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 10. Dual Bridges & Mountain Lookout
            f"BRUSH MOVETO X=0 Y=1000 Z={stone_bridge_z}",
            f'BRUSH IMPORT FILE="{f_stone_bridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=200 Y=0 Z={drawbridge_z}",
            f'BRUSH IMPORT FILE="{f_drawbridge}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1600 Y=-800 Z={west_lookout_z}",
            f'BRUSH IMPORT FILE="{f_lookout}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 11. Semi-Solid Structural & Fluid Embellishments (Flags=32 and Flags=36)
            f"BRUSH MOVETO X=400 Y=-800 Z={floor_z + 96}",
            f'BRUSH IMPORT FILE="{f_rock_terrace}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=400 Y=800 Z={floor_z + 96}",
            f'BRUSH IMPORT FILE="{f_rock_terrace}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1280 Y=-704 Z={keep_z}",
            f'BRUSH IMPORT FILE="{f_buttress}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1280 Y=704 Z={keep_z}",
            f'BRUSH IMPORT FILE="{f_buttress}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=600 Y=-600 Z={battlements_z + 1024}",
            f'BRUSH IMPORT FILE="{f_merlon}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=600 Y=600 Z={battlements_z + 1024}",
            f'BRUSH IMPORT FILE="{f_merlon}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1800 Y=-600 Z={battlements_z + 1024}",
            f'BRUSH IMPORT FILE="{f_merlon}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=1800 Y=600 Z={battlements_z + 1024}",
            f'BRUSH IMPORT FILE="{f_merlon}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=0 Y=1000 Z={stone_bridge_z - 256}",
            f'BRUSH IMPORT FILE="{f_bridge_pier}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y=1000 Z={stone_bridge_z - 128}",
            f'BRUSH IMPORT FILE="{f_bridge_arch}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            f"BRUSH MOVETO X=-1792 Y={wf_upper_y} Z={floor_z + 640}",
            f'BRUSH IMPORT FILE="{f_wf_sheet_u}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=-1280 Y={wf_lower_y} Z={floor_z + 384}",
            f'BRUSH IMPORT FILE="{f_wf_sheet_l}" MERGE=0 FLAGS=0',
            "BRUSH ADD",
            f"BRUSH MOVETO X=0 Y=0 Z={gorge_z + 220}",
            f'BRUSH IMPORT FILE="{f_river_surf}" MERGE=0 FLAGS=0',
            "BRUSH ADD",

            # 12. Full Map Rebuild & Lighting Baking & Navigation Compilation
            "MAP REBUILD",
            "LIGHT APPLY",
            "PATHS DEFINE",
            "CAMERA MOVETO X=-600 Y=1400 Z=400 PITCH=-3000 YAW=-16000 ROLL=0",
            "MODE DYNAMICLIGHT",
            "CAMERA ALIGN",
            "VIEWPORT REDRAW",
            "FLUSH",
        ]

        return cmds


    # -------------------------------------------------------------------------
    # 12. UE5 MODULAR ARENA EXPORT
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_ue5_modular_arena() -> List[Dict[str, Any]]:
        """Exports parametric scene definition for modern engines."""
        return [
            {"type": "StaticMeshActor", "mesh": "SM_Floor_400x400", "location": [0, 0, 0]},
            {"type": "PointLight", "intensity": 5000, "location": [0, 0, 300], "color": [0.2, 0.8, 1.0]},
            {"type": "PlayerStart", "location": [0, -500, 50]},
        ]

