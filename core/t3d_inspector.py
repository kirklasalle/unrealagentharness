"""
Pure-Python T3D Scene Graph, Delta Observer, Layer A Level Craftsmanship Critic,
Spatial Assertions, and Relational Placement Helpers for Unreal Agent Harness.

Inspired by Sculta's deterministic Layer A verification, delta-first observation,
and relational constraints—implemented clean-room in pure Python (MIT License)
specifically for UE1/UE2 CSG geometry, Botpack actors, and UnrealEd T3D maps.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .logger import get_logger
from .ue1_constants import EPolyFlags

logger = get_logger("T3DInspector", "t3d_inspector.log")

# UT99 / UE1 canonical constants
UT99_PLAYER_RADIUS = 17.0
UT99_PLAYER_HALF_HEIGHT = 39.0
UT99_MAX_REACH_DIST = 700.0
UT99_MIN_START_SPACING = 128.0
PF_SEMISOLID = int(EPolyFlags.PF_SEMISOLID)
PF_FAKE_BACKDROP = int(EPolyFlags.PF_FAKE_BACKDROP)  # 0x00000080 (128) in UE1
MAX_BRUSH_BUDGET_75 = 750
MAX_POLY_BUDGET_75 = 12000

BBox = Tuple[float, float, float, float, float, float]  # (min_x, min_y, min_z, max_x, max_y, max_z)


def _parse_vec3(expr: str, default: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Tuple[float, float, float]:
    """Parses `(X=...,Y=...,Z=...)` into a 3-float tuple."""
    if not expr:
        return default
    mx = re.search(r"X=([-+0-9.eE]+)", expr)
    my = re.search(r"Y=([-+0-9.eE]+)", expr)
    mz = re.search(r"Z=([-+0-9.eE]+)", expr)
    return (
        float(mx.group(1)) if mx else default[0],
        float(my.group(1)) if my else default[1],
        float(mz.group(1)) if mz else default[2],
    )


def _parse_rot3(expr: str, default: Tuple[int, int, int] = (0, 0, 0)) -> Tuple[int, int, int]:
    """Parses `(Pitch=...,Yaw=...,Roll=...)` into a 3-int tuple."""
    if not expr:
        return default
    mp = re.search(r"Pitch=([-+0-9]+)", expr)
    my = re.search(r"Yaw=([-+0-9]+)", expr)
    mr = re.search(r"Roll=([-+0-9]+)", expr)
    return (
        int(mp.group(1)) if mp else default[0],
        int(my.group(1)) if my else default[1],
        int(mr.group(1)) if mr else default[2],
    )


def _merge_bbox(a: Optional[BBox], b: Optional[BBox]) -> Optional[BBox]:
    if a is None:
        return b
    if b is None:
        return a
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        min(a[2], b[2]),
        max(a[3], b[3]),
        max(a[4], b[4]),
        max(a[5], b[5]),
    )


def _point_in_bbox(pt: Tuple[float, float, float], box: BBox, margin: float = 0.0) -> bool:
    return (
        (box[0] - margin) <= pt[0] <= (box[3] + margin)
        and (box[1] - margin) <= pt[1] <= (box[4] + margin)
        and (box[2] - margin) <= pt[2] <= (box[5] + margin)
    )


def _bbox_pair_relation(a: BBox, b: BBox, contact_tol: float = 4.0, near_gap_tol: float = 24.0) -> Tuple[str, float]:
    """Classifies the spatial relationship and minimum gap/penetration between two AABBs."""
    gaps = [
        max(a[0] - b[3], b[0] - a[3], 0.0),
        max(a[1] - b[4], b[1] - a[4], 0.0),
        max(a[2] - b[5], b[2] - a[5], 0.0),
    ]
    dist = math.sqrt(gaps[0] ** 2 + gaps[1] ** 2 + gaps[2] ** 2)
    if dist > near_gap_tol:
        return "DISJOINT", round(dist, 3)
    if dist > contact_tol:
        return "NEAR_GAP", round(dist, 3)
    # Check if strictly overlapping beyond contact tolerance on all 3 axes
    pen_x = min(a[3], b[3]) - max(a[0], b[0])
    pen_y = min(a[4], b[4]) - max(a[1], b[1])
    pen_z = min(a[5], b[5]) - max(a[2], b[2])
    if pen_x > contact_tol and pen_y > contact_tol and pen_z > contact_tol:
        return "INTERSECTING", round(-min(pen_x, pen_y, pen_z), 3)
    return "CONTACT", round(dist, 3)


@dataclass
class BrushRecord:
    """Parsed T3D Brush actor with world-space bounding box and surface flags."""

    name: str
    csg_oper: str
    location: Tuple[float, float, float]
    poly_flags: int
    is_semisolid: bool
    poly_count: int
    bbox: BBox
    textures: List[str] = field(default_factory=list)
    has_fake_backdrop: bool = False
    polygons: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ActorRecord:
    """Parsed T3D non-brush actor record."""

    name: str
    actor_class: str
    location: Tuple[float, float, float]
    rotation: Tuple[int, int, int] = (0, 0, 0)
    properties: Dict[str, str] = field(default_factory=dict)

    @property
    def short_class(self) -> str:
        return self.actor_class.split(".")[-1]


@dataclass
class T3DSceneGraph:
    """Structured scene graph parsed from Unreal Engine T3D map or brush text."""

    source: str
    brushes: List[BrushRecord] = field(default_factory=list)
    actors: List[ActorRecord] = field(default_factory=list)
    world_bbox: Optional[BBox] = None
    textures_used: List[str] = field(default_factory=list)
    packages_referenced: List[str] = field(default_factory=list)
    deprecated_textures: List[str] = field(default_factory=list)

    @classmethod
    def from_file(cls, path: Path) -> "T3DSceneGraph":
        p = Path(path)
        text = p.read_text(encoding="utf-8", errors="replace")
        return cls.from_text(text, source=str(p))

    @classmethod
    def from_text(cls, text: str, source: str = "<memory>") -> "T3DSceneGraph":
        from .formula_engine import UT99_TEXTURE_ALIASES

        alias_lookup = {k.lower() for k in UT99_TEXTURE_ALIASES}
        brushes: List[BrushRecord] = []
        actors: List[ActorRecord] = []
        tex_set: set[str] = set()
        pkg_set: set[str] = set()
        deprecated_set: set[str] = set()

        lines = text.splitlines()
        i = 0
        n = len(lines)

        def _parse_polylist_lines(start_idx: int) -> Tuple[int, List[Dict[str, Any]]]:
            polys: List[Dict[str, Any]] = []
            idx = start_idx
            while idx < n:
                s = lines[idx].strip()
                if s.startswith("End PolyList") or s.startswith("End Brush") or s.startswith("End Actor"):
                    return idx, polys
                if s.startswith("Begin Polygon"):
                    tex_m = re.search(r"Texture=([^\s]+)", s)
                    flags_m = re.search(r"Flags=([-+0-9]+)", s)
                    tex = tex_m.group(1) if tex_m else ""
                    pflags = int(flags_m.group(1)) if flags_m else 0
                    verts: List[Tuple[float, float, float]] = []
                    idx += 1
                    while idx < n:
                        ps = lines[idx].strip()
                        if ps.startswith("End Polygon"):
                            break
                        if ps.startswith("Vertex "):
                            vm = re.search(r"Vertex\s+([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)", ps)
                            if vm:
                                verts.append((float(vm.group(1)), float(vm.group(2)), float(vm.group(3))))
                        idx += 1
                    if tex:
                        tex_set.add(tex)
                        if "." in tex:
                            pkg_set.add(tex.split(".")[0])
                        if tex.lower() in alias_lookup:
                            deprecated_set.add(tex)
                    polys.append({"texture": tex, "flags": pflags, "vertices": verts})
                idx += 1
            return idx, polys

        # Standalone PolyList / Brush file support
        if "Begin Actor " not in text and ("Begin PolyList" in text or "Begin Brush" in text):
            _, polys = _parse_polylist_lines(0)
            all_verts = [v for poly in polys for v in poly["vertices"]]
            if all_verts:
                xs, ys, zs = [v[0] for v in all_verts], [v[1] for v in all_verts], [v[2] for v in all_verts]
                bbox: BBox = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))
            else:
                bbox = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
            has_fake = any((p["flags"] & PF_FAKE_BACKDROP) != 0 for p in polys)
            brushes.append(
                BrushRecord(
                    name=Path(source).stem if source != "<memory>" else "Brush0",
                    csg_oper="CSG_Active",
                    location=(0.0, 0.0, 0.0),
                    poly_flags=0,
                    is_semisolid=False,
                    poly_count=len(polys),
                    bbox=bbox,
                    textures=sorted({p["texture"] for p in polys if p["texture"]}),
                    has_fake_backdrop=has_fake,
                    polygons=polys,
                )
            )

        while i < n:
            stripped = lines[i].strip()
            if stripped.startswith("Begin Actor "):
                class_m = re.search(r"Class=([^\s]+)", stripped)
                name_m = re.search(r"Name=([^\s]+)", stripped)
                actor_class = class_m.group(1) if class_m else "Unknown"
                actor_name = name_m.group(1) if name_m else f"Actor_{len(actors) + len(brushes)}"

                loc = (0.0, 0.0, 0.0)
                rot = (0, 0, 0)
                pre_pivot = (0.0, 0.0, 0.0)
                main_scale = (1.0, 1.0, 1.0)
                csg_oper = "CSG_Add"
                poly_flags = 0
                props: Dict[str, str] = {}
                brush_polys: List[Dict[str, Any]] = []

                i += 1
                while i < n:
                    aline = lines[i].strip()
                    if aline.startswith("End Actor"):
                        break
                    if aline.startswith("Begin Brush") or aline.startswith("Begin PolyList"):
                        end_idx, parsed_polys = _parse_polylist_lines(i + 1)
                        brush_polys.extend(parsed_polys)
                        i = end_idx
                        # Advance through End Brush if stopped on End PolyList
                        if aline.startswith("Begin Brush"):
                            while i < n and not lines[i].strip().startswith("End Brush") and not lines[i].strip().startswith("End Actor"):
                                i += 1
                            if i < n and lines[i].strip().startswith("End Actor"):
                                break
                    elif "=" in aline:
                        key, _, val = aline.partition("=")
                        key = key.strip()
                        val = val.strip()
                        props[key] = val
                        if key == "Location":
                            loc = _parse_vec3(val)
                        elif key == "Rotation":
                            rot = _parse_rot3(val)
                        elif key == "PrePivot":
                            pre_pivot = _parse_vec3(val)
                        elif key == "MainScale":
                            main_scale = _parse_vec3(val, (1.0, 1.0, 1.0))
                        elif key == "CsgOper":
                            csg_oper = val
                        elif key == "PolyFlags":
                            try:
                                poly_flags = int(val)
                            except ValueError:
                                poly_flags = 0
                    i += 1

                if actor_class.split(".")[-1].lower() == "brush":
                    world_verts: List[Tuple[float, float, float]] = []
                    for poly in brush_polys:
                        wverts = [
                            (
                                loc[0] + (vx - pre_pivot[0]) * main_scale[0],
                                loc[1] + (vy - pre_pivot[1]) * main_scale[1],
                                loc[2] + (vz - pre_pivot[2]) * main_scale[2],
                            )
                            for (vx, vy, vz) in poly["vertices"]
                        ]
                        poly["world_vertices"] = wverts
                        world_verts.extend(wverts)
                    if world_verts:
                        xs = [v[0] for v in world_verts]
                        ys = [v[1] for v in world_verts]
                        zs = [v[2] for v in world_verts]
                        bbox = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))
                    else:
                        bbox = (loc[0], loc[1], loc[2], loc[0], loc[1], loc[2])
                    has_fake = (poly_flags & PF_FAKE_BACKDROP) != 0 or any(
                        (p["flags"] & PF_FAKE_BACKDROP) != 0 for p in brush_polys
                    )
                    brushes.append(
                        BrushRecord(
                            name=actor_name,
                            csg_oper=csg_oper,
                            location=loc,
                            poly_flags=poly_flags,
                            is_semisolid=(poly_flags & PF_SEMISOLID) != 0,
                            poly_count=len(brush_polys),
                            bbox=bbox,
                            textures=sorted({p["texture"] for p in brush_polys if p["texture"]}),
                            has_fake_backdrop=has_fake,
                            polygons=brush_polys,
                        )
                    )
                else:
                    actors.append(
                        ActorRecord(
                            name=actor_name,
                            actor_class=actor_class,
                            location=loc,
                            rotation=rot,
                            properties=props,
                        )
                    )
            i += 1

        world_bbox: Optional[BBox] = None
        for b in brushes:
            if b.csg_oper != "CSG_Active":
                world_bbox = _merge_bbox(world_bbox, b.bbox)
        if world_bbox is None and brushes:
            for b in brushes:
                world_bbox = _merge_bbox(world_bbox, b.bbox)

        return cls(
            source=source,
            brushes=brushes,
            actors=actors,
            world_bbox=world_bbox,
            textures_used=sorted(tex_set),
            packages_referenced=sorted(pkg_set),
            deprecated_textures=sorted(deprecated_set),
        )

    def level_brushes(self) -> List[BrushRecord]:
        """Returns CSG level brushes excluding the CSG_Active Red Builder Brush."""
        return [b for b in self.brushes if b.csg_oper != "CSG_Active"]

    def actors_of_class(self, class_suffix: str) -> List[ActorRecord]:
        target = class_suffix.lower()
        return [a for a in self.actors if a.short_class.lower() == target or a.actor_class.lower() == target]

    def counts_by_class(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for a in self.actors:
            sc = a.short_class
            counts[sc] = counts.get(sc, 0) + 1
        return dict(sorted(counts.items()))

    def to_compact_summary(self) -> Dict[str, Any]:
        lvl = self.level_brushes()
        sub_count = sum(1 for b in lvl if b.csg_oper == "CSG_Subtract")
        add_count = sum(1 for b in lvl if b.csg_oper == "CSG_Add" and not b.is_semisolid)
        semi_count = sum(1 for b in lvl if b.is_semisolid)
        total_polys = sum(b.poly_count for b in lvl)
        has_skyzone = bool(self.actors_of_class("SkyZoneInfo"))
        has_fake_backdrop = any(b.has_fake_backdrop for b in lvl)
        return {
            "source": self.source,
            "brush_count": len(lvl),
            "subtractive_count": sub_count,
            "additive_count": add_count,
            "semisolid_count": semi_count,
            "total_polygons": total_polys,
            "actor_count": len(self.actors),
            "counts_by_class": self.counts_by_class(),
            "world_bbox": list(round(v, 2) for v in self.world_bbox) if self.world_bbox else None,
            "textures_count": len(self.textures_used),
            "packages": self.packages_referenced,
            "has_skyzone": has_skyzone,
            "has_fake_backdrop": has_fake_backdrop,
        }


class SceneDeltaTracker:
    """Tracks consecutive T3DSceneGraph observations and emits compact deltas."""

    def __init__(self) -> None:
        self._last_brushes: Optional[Dict[str, Tuple[str, BBox]]] = None
        self._last_actors: Optional[Dict[str, Tuple[str, Tuple[float, float, float]]]] = None

    def reset(self) -> None:
        self._last_brushes = None
        self._last_actors = None

    def observe(self, graph: T3DSceneGraph) -> Dict[str, Any]:
        cur_brushes = {b.name: (b.csg_oper, b.bbox) for b in graph.level_brushes()}
        cur_actors = {a.name: (a.short_class, a.location) for a in graph.actors}
        summary = graph.to_compact_summary()

        if self._last_brushes is None or self._last_actors is None:
            self._last_brushes = cur_brushes
            self._last_actors = cur_actors
            return {"mode": "full", **summary}

        added_brushes = sorted(set(cur_brushes) - set(self._last_brushes))
        removed_brushes = sorted(set(self._last_brushes) - set(cur_brushes))
        added_actors = sorted(set(cur_actors) - set(self._last_actors))
        removed_actors = sorted(set(self._last_actors) - set(cur_actors))
        moved_actors: List[str] = []
        for name in sorted(set(cur_actors) & set(self._last_actors)):
            old_cls, old_loc = self._last_actors[name]
            new_cls, new_loc = cur_actors[name]
            if old_cls != new_cls or any(abs(old_loc[k] - new_loc[k]) > 0.5 for k in range(3)):
                moved_actors.append(name)

        self._last_brushes = cur_brushes
        self._last_actors = cur_actors

        return {
            "mode": "delta",
            "added_brushes": added_brushes,
            "removed_brushes": removed_brushes,
            "added_actors": added_actors,
            "removed_actors": removed_actors,
            "moved_actors": moved_actors,
            "brush_count": summary["brush_count"],
            "actor_count": summary["actor_count"],
            "world_bbox": summary["world_bbox"],
        }


class LayerALevelCritic:
    """
    Deterministic, zero-ML-weight craftsmanship critic for Unreal T3D scenes.
    Flags structural, collision, lighting/skybox, and bot-pathing defects before compile.
    """

    PICKUP_CLASSES = {
        "shockrifle", "ut_eightball", "ut_flakcannon", "minigun2", "sniperrifle",
        "ut_biorifle", "enforcer", "pulsegun", "ut_shieldbelt", "armor2",
        "thighpads", "medbox", "healthvial", "udamage", "redeemer", "ripper",
        "supershockrifle", "identitydisc", "energycell", "nanomedkit",
    }

    @staticmethod
    def compute_contact_graph(
        graph: T3DSceneGraph,
        contact_tol: float = 4.0,
        near_gap_tol: float = 24.0,
    ) -> List[Dict[str, Any]]:
        """Computes non-disjoint pairwise contacts among solid/semisolid brushes and key gameplay actors."""
        items: List[Tuple[str, str, BBox]] = []
        for b in graph.level_brushes():
            if b.csg_oper == "CSG_Add":
                items.append((b.name, "semisolid" if b.is_semisolid else "solid_add", b.bbox))
        for a in graph.actors:
            sc = a.short_class.lower()
            if sc == "playerstart":
                x, y, z = a.location
                items.append((
                    a.name,
                    "PlayerStart",
                    (x - UT99_PLAYER_RADIUS, y - UT99_PLAYER_RADIUS, z - UT99_PLAYER_HALF_HEIGHT,
                     x + UT99_PLAYER_RADIUS, y + UT99_PLAYER_RADIUS, z + UT99_PLAYER_HALF_HEIGHT),
                ))
            elif sc in LayerALevelCritic.PICKUP_CLASSES:
                x, y, z = a.location
                items.append((a.name, a.short_class, (x - 16.0, y - 16.0, z - 16.0, x + 16.0, y + 16.0, z + 16.0)))

        edges: List[Dict[str, Any]] = []
        for idx, (name_a, kind_a, box_a) in enumerate(items):
            for name_b, kind_b, box_b in items[idx + 1:]:
                rel, metric = _bbox_pair_relation(box_a, box_b, contact_tol=contact_tol, near_gap_tol=near_gap_tol)
                if rel != "DISJOINT":
                    edges.append({
                        "a": name_a,
                        "a_kind": kind_a,
                        "b": name_b,
                        "b_kind": kind_b,
                        "relation": rel,
                        "distance_uu": metric,
                    })
        return edges

    @staticmethod
    def _bbox_contains(outer: BBox, inner: BBox, margin: float = 0.0) -> bool:
        return (
            outer[0] <= inner[0] + margin
            and outer[1] <= inner[1] + margin
            and outer[2] <= inner[2] + margin
            and outer[3] >= inner[3] - margin
            and outer[4] >= inner[4] - margin
            and outer[5] >= inner[5] - margin
        )

    @classmethod
    def _blocking_solid_for_bbox(cls, lvl_brushes: List[BrushRecord], box: BBox) -> Optional[Tuple[BrushRecord, float]]:
        """
        Evaluates sequential CSG brush order (`0..N`): a solid `CSG_Add` brush blocks `box`
        only if no later `CSG_Subtract` brush completely carves `box` back into empty space.
        """
        blocker: Optional[Tuple[BrushRecord, float]] = None
        for b in lvl_brushes:
            if b.is_semisolid or b.csg_oper == "CSG_Active":
                continue
            if b.csg_oper == "CSG_Add":
                rel, metric = _bbox_pair_relation(box, b.bbox, contact_tol=0.5, near_gap_tol=1.0)
                if rel == "INTERSECTING":
                    blocker = (b, abs(metric))
            elif b.csg_oper == "CSG_Subtract" and blocker is not None:
                if cls._bbox_contains(b.bbox, box, margin=0.0):
                    blocker = None
        return blocker

    @staticmethod
    def _blocking_solid_at_point(lvl_brushes: List[BrushRecord], pt: Tuple[float, float, float]) -> Optional[BrushRecord]:
        """Evaluates sequential CSG brush order (`0..N`) at a point (last containing Add vs Subtract)."""
        blocker: Optional[BrushRecord] = None
        for b in lvl_brushes:
            if b.is_semisolid or b.csg_oper == "CSG_Active":
                continue
            if b.csg_oper == "CSG_Add":
                if _point_in_bbox(pt, b.bbox, margin=-1.0):
                    blocker = b
            elif b.csg_oper == "CSG_Subtract" and blocker is not None:
                if _point_in_bbox(pt, b.bbox, margin=0.0):
                    blocker = None
        return blocker

    @classmethod
    def lint(cls, graph: T3DSceneGraph, include_contacts: bool = False) -> Dict[str, Any]:
        issues: List[Dict[str, Any]] = []
        lvl_brushes = graph.level_brushes()
        sub_brushes = [b for b in lvl_brushes if b.csg_oper == "CSG_Subtract"]
        solid_adds = [b for b in lvl_brushes if b.csg_oper == "CSG_Add" and not b.is_semisolid]

        starts = graph.actors_of_class("PlayerStart")
        pathnodes = graph.actors_of_class("PathNode")
        skyzones = graph.actors_of_class("SkyZoneInfo")
        has_fake_backdrop = any(b.has_fake_backdrop for b in lvl_brushes)

        # 1. PlayerStart presence & spacing
        if not starts:
            issues.append({
                "code": "NO_PLAYERSTART",
                "severity": "error",
                "message": "Map has zero PlayerStart actors.",
            })
        else:
            for i, s1 in enumerate(starts):
                for s2 in starts[i + 1:]:
                    dist = math.dist(s1.location, s2.location)
                    if dist < UT99_MIN_START_SPACING:
                        issues.append({
                            "code": "PLAYERSTART_TOO_CLOSE",
                            "severity": "warning",
                            "actor": s1.name,
                            "other": s2.name,
                            "distance_uu": round(dist, 2),
                            "message": f"{s1.name} and {s2.name} are {dist:.1f} UU apart (< {UT99_MIN_START_SPACING} UU).",
                        })

        # 2. PlayerStart capsule fit, world containment, and floor support
        for ps in starts:
            px, py, pz = ps.location
            capsule_box: BBox = (
                px - UT99_PLAYER_RADIUS,
                py - UT99_PLAYER_RADIUS,
                pz - UT99_PLAYER_HALF_HEIGHT,
                px + UT99_PLAYER_RADIUS,
                py + UT99_PLAYER_RADIUS,
                pz + UT99_PLAYER_HALF_HEIGHT,
            )

            # Check inside subtractive space if subtractive brushes exist
            if sub_brushes:
                in_any_sub = any(_point_in_bbox(ps.location, sb.bbox, margin=0.0) for sb in sub_brushes)
                if not in_any_sub:
                    issues.append({
                        "code": "PLAYERSTART_OUTSIDE_WORLD",
                        "severity": "error",
                        "actor": ps.name,
                        "location": list(ps.location),
                        "message": f"{ps.name} at {ps.location} is outside all CSG_Subtract volumes (solid void).",
                    })

            # Check overlap with solid CSG_Add brushes (respecting sequential CSG subtraction)
            blocker = cls._blocking_solid_for_bbox(lvl_brushes, capsule_box)
            if blocker is not None:
                sb, pen = blocker
                issues.append({
                    "code": "PLAYERSTART_IN_SOLID",
                    "severity": "error",
                    "actor": ps.name,
                    "brush": sb.name,
                    "penetration_uu": pen,
                    "message": f"{ps.name} capsule intersects solid CSG_Add brush '{sb.name}'.",
                })

            # Check floor support within [20, 160] UU below PlayerStart Z
            if lvl_brushes:
                support_zs: List[float] = []
                for sb in sub_brushes:
                    if sb.bbox[0] <= px <= sb.bbox[3] and sb.bbox[1] <= py <= sb.bbox[4] and sb.bbox[2] <= pz:
                        support_zs.append(sb.bbox[2])
                for ab in solid_adds:
                    if ab.bbox[0] <= px <= ab.bbox[3] and ab.bbox[1] <= py <= ab.bbox[4] and ab.bbox[5] <= pz:
                        support_zs.append(ab.bbox[5])
                if support_zs:
                    floor_z = max(support_zs)
                    clearance = pz - floor_z
                    if clearance < 20.0 or clearance > 160.0:
                        issues.append({
                            "code": "PLAYERSTART_FLOATING",
                            "severity": "warning" if clearance > 160.0 else "error",
                            "actor": ps.name,
                            "clearance_uu": round(clearance, 2),
                            "message": f"{ps.name} floor clearance is {clearance:.1f} UU (expected 39-128 UU above floor).",
                        })

        # 3. Embedded pickups/weapons (respecting sequential CSG subtraction)
        for act in graph.actors:
            if act.short_class.lower() in cls.PICKUP_CLASSES:
                sb = cls._blocking_solid_at_point(lvl_brushes, act.location)
                if sb is not None:
                    issues.append({
                        "code": "PICKUP_EMBEDDED",
                        "severity": "error",
                        "actor": act.name,
                        "class": act.short_class,
                        "brush": sb.name,
                        "message": f"Pickup {act.name} ({act.short_class}) center is embedded inside '{sb.name}'.",
                    })

        # 4. Skybox pairing check
        if has_fake_backdrop and not skyzones:
            issues.append({
                "code": "SKYBOX_INCOMPLETE",
                "severity": "error",
                "message": "FakeBackdrop surfaces exist without a SkyZoneInfo actor.",
            })
        elif skyzones and not has_fake_backdrop:
            issues.append({
                "code": "SKYBOX_INCOMPLETE",
                "severity": "warning",
                "message": "SkyZoneInfo actor exists without any FakeBackdrop surfaces.",
            })

        # 5. PathNode reachability gap check
        max_path_gap = 0.0
        if len(pathnodes) >= 2:
            for i, pn in enumerate(pathnodes):
                nearest = min(
                    math.dist(pn.location, other.location)
                    for j, other in enumerate(pathnodes)
                    if j != i
                )
                max_path_gap = max(max_path_gap, nearest)
                if nearest > UT99_MAX_REACH_DIST:
                    issues.append({
                        "code": "PATHNODE_GAP",
                        "severity": "warning",
                        "actor": pn.name,
                        "nearest_uu": round(nearest, 2),
                        "message": f"{pn.name} nearest neighbor is {nearest:.1f} UU (> {UT99_MAX_REACH_DIST} UU UT99 reach limit).",
                    })

        # 6. Deprecated textures
        if graph.deprecated_textures:
            issues.append({
                "code": "DEPRECATED_TEXTURE",
                "severity": "warning",
                "textures": graph.deprecated_textures,
                "message": f"Deprecated UT99 texture reference(s): {', '.join(graph.deprecated_textures[:5])}",
            })

        # 7. 75% Engine Budget Law
        total_polys = sum(b.poly_count for b in lvl_brushes)
        if len(lvl_brushes) > MAX_BRUSH_BUDGET_75 or total_polys > MAX_POLY_BUDGET_75:
            issues.append({
                "code": "BUDGET_EXCEEDED",
                "severity": "warning",
                "brush_count": len(lvl_brushes),
                "total_polygons": total_polys,
                "message": f"Level exceeds 75% Engine Budget guardrail ({len(lvl_brushes)} brushes, {total_polys} polys).",
            })

        errors = [iss for iss in issues if iss["severity"] == "error"]
        result: Dict[str, Any] = {
            "ok": len(errors) == 0 and len(issues) == 0,
            "errors_ok": len(errors) == 0,
            "issue_count": len(issues),
            "error_count": len(errors),
            "issues": issues,
            "metrics": {
                "brush_count": len(lvl_brushes),
                "total_polygons": total_polys,
                "player_start_count": len(starts),
                "pathnode_count": len(pathnodes),
                "max_path_gap_uu": round(max_path_gap, 2),
            },
        }
        if include_contacts:
            result["contacts"] = cls.compute_contact_graph(graph)
        return result

    @classmethod
    def evaluate_assertions(cls, graph: T3DSceneGraph, assertions: List[str]) -> Dict[str, Any]:
        """Evaluates 1-line deterministic spatial contracts against a T3DSceneGraph."""
        lint_report = cls.lint(graph, include_contacts=False)
        issue_codes = {iss["code"] for iss in lint_report["issues"]}
        starts = graph.actors_of_class("PlayerStart")

        results: List[Dict[str, Any]] = []
        all_passed = True

        for raw in assertions:
            expr = raw.strip()
            low = expr.lower()
            passed = False
            detail = ""

            if low == "has_playerstart":
                passed = len(starts) > 0
                detail = f"player_starts={len(starts)}"
            elif low == "grounded(playerstart)":
                passed = len(starts) > 0 and "PLAYERSTART_FLOATING" not in issue_codes
                detail = "all PlayerStarts supported" if passed else "floating or missing PlayerStart"
            elif low == "capsule_fit(playerstart)":
                passed = len(starts) > 0 and "PLAYERSTART_IN_SOLID" not in issue_codes and "PLAYERSTART_OUTSIDE_WORLD" not in issue_codes
                detail = "capsule unobstructed" if passed else "capsule collides or outside subtractive world"
            elif low == "has_skybox":
                has_sky = bool(graph.actors_of_class("SkyZoneInfo"))
                has_fb = any(b.has_fake_backdrop for b in graph.level_brushes())
                passed = has_sky and has_fb and "SKYBOX_INCOMPLETE" not in issue_codes
                detail = f"skyzone={has_sky}, fake_backdrop={has_fb}"
            elif low == "no_deprecated_textures":
                passed = not graph.deprecated_textures
                detail = f"deprecated={len(graph.deprecated_textures)}"
            elif low == "within_budget":
                passed = "BUDGET_EXCEEDED" not in issue_codes
                detail = f"brushes={lint_report['metrics']['brush_count']}, polys={lint_report['metrics']['total_polygons']}"
            elif low.startswith("max_path_gap"):
                m = re.match(r"max_path_gap\s*(<=|<)\s*([0-9.]+)", low)
                if m:
                    op, limit = m.group(1), float(m.group(2))
                    val = lint_report["metrics"]["max_path_gap_uu"]
                    passed = (val <= limit) if op == "<=" else (val < limit)
                    detail = f"max_path_gap={val} {op} {limit}"
                else:
                    detail = f"Unrecognized assertion syntax: {expr}"
            elif low.startswith("min_start_spacing"):
                m = re.match(r"min_start_spacing\s*(>=|>)\s*([0-9.]+)", low)
                if m:
                    op, limit = m.group(1), float(m.group(2))
                    if len(starts) < 2:
                        passed = len(starts) == 1
                        detail = f"player_starts={len(starts)} (single start)"
                    else:
                        min_d = min(
                            math.dist(starts[i].location, starts[j].location)
                            for i in range(len(starts))
                            for j in range(i + 1, len(starts))
                        )
                        passed = (min_d >= limit) if op == ">=" else (min_d > limit)
                        detail = f"min_start_spacing={min_d:.2f} {op} {limit}"
                else:
                    detail = f"Unrecognized assertion syntax: {expr}"
            else:
                detail = f"Unknown assertion: {expr}"

            if not passed:
                all_passed = False
            results.append({"assertion": expr, "passed": passed, "detail": detail})

        return {"ok": all_passed, "results": results}


# ---------------------------------------------------------------------
# Relational Spatial Placement Helpers (anti-coordinate-hallucination)
# ---------------------------------------------------------------------

def place_on_floor(
    room_bbox: BBox,
    x: Optional[float] = None,
    y: Optional[float] = None,
    clearance: float = 50.0,
) -> Tuple[float, float, float]:
    """Places an actor on the floor of `room_bbox` with exact Z floor clearance."""
    cx = (room_bbox[0] + room_bbox[3]) * 0.5 if x is None else float(x)
    cy = (room_bbox[1] + room_bbox[4]) * 0.5 if y is None else float(y)
    return (round(cx, 3), round(cy, 3), round(room_bbox[2] + clearance, 3))


def align_to_wall(
    room_bbox: BBox,
    side: str,
    obj_dims: Tuple[float, float, float],
    inset: float = 0.0,
    z_offset: float = 0.0,
) -> Tuple[float, float, float]:
    """Computes the center (X, Y, Z) of an object flush against a named room wall/floor/ceiling."""
    min_x, min_y, min_z, max_x, max_y, max_z = room_bbox
    dx, dy, dz = obj_dims
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    floor_z = min_z + dz * 0.5 + z_offset
    s = side.strip().lower()

    if s == "north":
        return (round(cx, 3), round(max_y - dy * 0.5 - inset, 3), round(floor_z, 3))
    if s == "south":
        return (round(cx, 3), round(min_y + dy * 0.5 + inset, 3), round(floor_z, 3))
    if s == "east":
        return (round(max_x - dx * 0.5 - inset, 3), round(cy, 3), round(floor_z, 3))
    if s == "west":
        return (round(min_x + dx * 0.5 + inset, 3), round(cy, 3), round(floor_z, 3))
    if s == "floor":
        return (round(cx, 3), round(cy, 3), round(min_z + dz * 0.5 + inset + z_offset, 3))
    if s == "ceiling":
        return (round(cx, 3), round(cy, 3), round(max_z - dz * 0.5 - inset - z_offset, 3))
    raise ValueError(f"Unsupported side '{side}'. Expected north|south|east|west|floor|ceiling.")


def connect_portal(
    room_a_bbox: BBox,
    side_a: str,
    room_b_bbox: BBox,
    width: float = 256.0,
    height: float = 256.0,
    overlap: float = 16.0,
) -> Dict[str, Any]:
    """
    Computes an exact subtractive corridor brush connecting room A's wall to room B,
    overlapping slightly on each end to prevent grazing-face BSP cracks.
    """
    s = side_a.strip().lower()
    a_cx = (room_a_bbox[0] + room_a_bbox[3]) * 0.5
    a_cy = (room_a_bbox[1] + room_a_bbox[4]) * 0.5
    b_cx = (room_b_bbox[0] + room_b_bbox[3]) * 0.5
    b_cy = (room_b_bbox[1] + room_b_bbox[4]) * 0.5
    base_z = max(room_a_bbox[2], room_b_bbox[2])
    cz = base_z + height * 0.5

    if s in ("east", "west"):
        if s == "east":
            start_x = room_a_bbox[3] - overlap
            end_x = room_b_bbox[0] + overlap
        else:
            start_x = room_b_bbox[3] - overlap
            end_x = room_a_bbox[0] + overlap
        span_x = abs(end_x - start_x)
        cx = (start_x + end_x) * 0.5
        cy = (a_cy + b_cy) * 0.5
        return {
            "location": (round(cx, 3), round(cy, 3), round(cz, 3)),
            "dimensions": (round(max(span_x, overlap * 2.0), 3), round(width, 3), round(height, 3)),
            "axis": "X",
        }
    if s in ("north", "south"):
        if s == "north":
            start_y = room_a_bbox[4] - overlap
            end_y = room_b_bbox[1] + overlap
        else:
            start_y = room_b_bbox[4] - overlap
            end_y = room_a_bbox[1] + overlap
        span_y = abs(end_y - start_y)
        cx = (a_cx + b_cx) * 0.5
        cy = (start_y + end_y) * 0.5
        return {
            "location": (round(cx, 3), round(cy, 3), round(cz, 3)),
            "dimensions": (round(width, 3), round(max(span_y, overlap * 2.0), 3), round(height, 3)),
            "axis": "Y",
        }
    raise ValueError(f"Unsupported portal side '{side_a}'. Expected north|south|east|west.")
