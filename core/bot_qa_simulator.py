"""
Phase 4: Automated 16-Bot Headless Simulation & Heatmap QA Analyzer.

Provides:
  - Dedicated-server command builder (`UCC.exe server ...`)
  - Bounded headless botmatch runner (with `dry_run` mode)
  - Log parser generating 2D death heatmaps, weapon/pickup frequency tables,
    navigation bottlenecks, and a 0..100 navigability score
  - Pillow PNG top-down heatmap renderer (`render_heatmap_png`)
"""

from __future__ import annotations

import math
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from PIL import Image, ImageDraw

from .logger import get_logger
from .t3d_inspector import BBox, T3DSceneGraph, UT99_MAX_REACH_DIST

logger = get_logger("BotSimulationQA", "bot_qa_simulator.log")

DEFAULT_GAMETYPES = {
    "ut99_goty": "Botpack.DeathMatchPlus",
    "ut99_utron": "Botpack.DeathMatchPlus",
    "ut2004": "XGame.xDeathMatch",
}


class BotSimulationQA:
    """Headless multi-bot simulation launcher, log telemetry parser, and heatmap generator."""

    @staticmethod
    def build_dedicated_server_cmd(
        system_dir: Path,
        map_name: str,
        engine_id: str = "ut99_goty",
        game_type: Optional[str] = None,
        num_bots: int = 16,
        log_file: str = "BotSimQA.log",
    ) -> List[str]:
        sys_dir = Path(system_dir)
        ucc_exe = sys_dir / "UCC.exe"
        gt = game_type or DEFAULT_GAMETYPES.get(engine_id, "Botpack.DeathMatchPlus")
        clean_map = Path(map_name).name
        url = f"{clean_map}?game={gt}?NumBots={max(0, min(int(num_bots), 32))}"
        return [str(ucc_exe), "server", url, f"-log={log_file}"]

    @classmethod
    def run_headless_botmatch(
        cls,
        system_dir: Path,
        map_name: str,
        engine_id: str = "ut99_goty",
        game_type: Optional[str] = None,
        num_bots: int = 16,
        duration_s: float = 20.0,
        log_file: str = "BotSimQA.log",
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        sys_dir = Path(system_dir)
        cmd = cls.build_dedicated_server_cmd(
            sys_dir, map_name, engine_id=engine_id, game_type=game_type, num_bots=num_bots, log_file=log_file
        )
        log_path = sys_dir / log_file
        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "command": cmd,
                "log_path": str(log_path),
                "num_bots": num_bots,
            }

        ucc_exe = Path(cmd[0])
        if not ucc_exe.exists():
            return {"ok": False, "error": f"UCC.exe not found at {ucc_exe}", "command": cmd}

        proc = subprocess.Popen(cmd, cwd=str(sys_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False)
        try:
            time.sleep(max(1.0, float(duration_s)))
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    proc.kill()

        report = cls.analyze_bot_log(log_path) if log_path.exists() else {"ok": False, "error": "Simulation log missing"}
        return {"ok": bool(report.get("ok")), "dry_run": False, "command": cmd, "log_path": str(log_path), "report": report}

    @staticmethod
    def analyze_bot_log(
        log_source: Union[str, Path],
        graph: Optional[T3DSceneGraph] = None,
        grid_cells: int = 8,
    ) -> Dict[str, Any]:
        if isinstance(log_source, Path) or (
            isinstance(log_source, str)
            and bool(log_source.strip())
            and "\n" not in log_source
            and len(log_source) < 300
            and Path(log_source).is_file()
        ):
            p = Path(log_source)
            if not p.is_file():
                return {"ok": False, "error": f"Log not found: {p}"}
            text = p.read_text(encoding="utf-8", errors="replace")
        else:
            text = str(log_source or "")

        if not text.strip():
            return {
                "ok": False,
                "death_count": 0,
                "deaths": [],
                "heatmap_cells": [],
                "pickup_frequency": {},
                "bottleneck_count": 0,
                "bottlenecks": [],
                "fatal_errors": [],
                "navigability_score": 0.0,
                "error": "Empty bot simulation log",
            }

        deaths: List[Tuple[float, float, float]] = []
        pickup_counts: Dict[str, int] = {}
        bottlenecks: List[Dict[str, Any]] = []
        fatal_errors: List[str] = []

        coord_re = re.compile(
            r"(?:KILL|DEATH)[^\n]*?(?:X=([-+0-9.]+)\s+Y=([-+0-9.]+)\s+Z=([-+0-9.]+)|\(\s*([-+0-9.]+)\s*,\s*([-+0-9.]+)\s*,\s*([-+0-9.]+)\s*\))",
            re.IGNORECASE,
        )
        pickup_re = re.compile(r"PICKUP\s+item=([^\s]+)", re.IGNORECASE)
        bot_warn_re = re.compile(r"(bot\s+stuck|can'?t\s+reach|no\s+path|scout\s+didn'?t\s+fit|failed\s+to\s+reach)", re.IGNORECASE)
        loc_any_re = re.compile(r"X=([-+0-9.]+)\s+Y=([-+0-9.]+)\s+Z=([-+0-9.]+)", re.IGNORECASE)

        for raw_line in text.splitlines():
            line = raw_line.strip()
            low = line.lower()

            m_death = coord_re.search(line)
            if m_death:
                if m_death.group(1) is not None:
                    deaths.append((float(m_death.group(1)), float(m_death.group(2)), float(m_death.group(3))))
                else:
                    deaths.append((float(m_death.group(4)), float(m_death.group(5)), float(m_death.group(6))))

            m_pick = pickup_re.search(line)
            if m_pick:
                item = m_pick.group(1).strip()
                pickup_counts[item] = pickup_counts.get(item, 0) + 1

            if bot_warn_re.search(line):
                m_loc = loc_any_re.search(line)
                loc = [float(m_loc.group(1)), float(m_loc.group(2)), float(m_loc.group(3))] if m_loc else None
                bottlenecks.append({"message": line, "location": loc})

            if any(err in low for err in ("general protection fault", "critical:", "assertion failed")):
                fatal_errors.append(line)

        # Compute 2D heatmap bins over world_bbox or death extents
        if graph and graph.world_bbox:
            min_x, min_y, _, max_x, max_y, _ = graph.world_bbox
        elif deaths:
            xs, ys = [d[0] for d in deaths], [d[1] for d in deaths]
            min_x, max_x = min(xs) - 64.0, max(xs) + 64.0
            min_y, max_y = min(ys) - 64.0, max(ys) + 64.0
        else:
            min_x, min_y, max_x, max_y = -1024.0, -1024.0, 1024.0, 1024.0

        span_x = max(max_x - min_x, 1.0)
        span_y = max(max_y - min_y, 1.0)
        gc = max(2, int(grid_cells))
        bins: Dict[Tuple[int, int], int] = {}
        for dx, dy, _ in deaths:
            bx = min(gc - 1, max(0, int(((dx - min_x) / span_x) * gc)))
            by = min(gc - 1, max(0, int(((dy - min_y) / span_y) * gc)))
            bins[(bx, by)] = bins.get((bx, by), 0) + 1

        heatmap_cells = [
            {
                "cell": [bx, by],
                "count": cnt,
                "center_xy": [
                    round(min_x + ((bx + 0.5) / gc) * span_x, 1),
                    round(min_y + ((by + 0.5) / gc) * span_y, 1),
                ],
            }
            for (bx, by), cnt in sorted(bins.items(), key=lambda item: item[1], reverse=True)
        ]

        penalty = len(bottlenecks) * 10.0 + len(fatal_errors) * 40.0
        navigability_score = max(0.0, round(100.0 - penalty, 1))
        ok = not fatal_errors and navigability_score >= 60.0

        return {
            "ok": ok,
            "death_count": len(deaths),
            "deaths": [list(d) for d in deaths],
            "heatmap_cells": heatmap_cells,
            "pickup_frequency": dict(sorted(pickup_counts.items(), key=lambda kv: kv[1], reverse=True)),
            "bottleneck_count": len(bottlenecks),
            "bottlenecks": bottlenecks,
            "fatal_errors": fatal_errors,
            "navigability_score": navigability_score,
            "bounds_xy": [round(min_x, 1), round(min_y, 1), round(max_x, 1), round(max_y, 1)],
        }

    @staticmethod
    def render_heatmap_png(
        report: Dict[str, Any],
        out_path: Path,
        graph: Optional[T3DSceneGraph] = None,
        size: int = 768,
    ) -> Dict[str, Any]:
        """Renders a top-down death heatmap & navigation bottleneck PNG."""
        dim = max(256, min(int(size), 2048))
        img = Image.new("RGB", (dim, dim), (13, 17, 23))
        draw = ImageDraw.Draw(img)

        bounds = report.get("bounds_xy") or [-1024.0, -1024.0, 1024.0, 1024.0]
        min_x, min_y, max_x, max_y = [float(v) for v in bounds]
        span_x = max(max_x - min_x, 1.0)
        span_y = max(max_y - min_y, 1.0)
        pad = 40
        vw = dim - 2 * pad
        scale = min(vw / span_x, vw / span_y) * 0.92
        mid_x = (min_x + max_x) * 0.5
        mid_y = (min_y + max_y) * 0.5
        cx = dim * 0.5
        cy = dim * 0.5 + 10

        def _xy(x: float, y: float) -> Tuple[int, int]:
            return int(round(cx + (x - mid_x) * scale)), int(round(cy + (y - mid_y) * scale))

        draw.rectangle([0, 0, dim - 1, 28], fill=(24, 32, 44))
        draw.text(
            (10, 8),
            f"UAH 16-BOT QA HEATMAP | Deaths={report.get('death_count', 0)} | NavScore={report.get('navigability_score', 100.0)}",
            fill=(220, 230, 242),
        )

        # Draw T3D geometry & PathNodes if supplied
        if graph is not None:
            for b in graph.level_brushes():
                col = (64, 178, 224) if b.csg_oper == "CSG_Subtract" else (224, 164, 72)
                for poly in b.polygons:
                    verts = poly.get("world_vertices") or poly.get("vertices", [])
                    if len(verts) >= 2:
                        pts = [_xy(v[0], v[1]) for v in verts]
                        pts.append(pts[0])
                        draw.line(pts, fill=col, width=1)
            pns = graph.actors_of_class("PathNode")
            for i, pn in enumerate(pns):
                sx, sy = _xy(pn.location[0], pn.location[1])
                draw.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(64, 212, 255))
                for j, other in enumerate(pns[i + 1:], start=i + 1):
                    if math.dist(pn.location, other.location) <= UT99_MAX_REACH_DIST:
                        draw.line([_xy(pn.location[0], pn.location[1]), _xy(other.location[0], other.location[1])], fill=(38, 120, 140), width=1)

        # Draw death heatmap hotspots
        max_cnt = max((c["count"] for c in report.get("heatmap_cells", [])), default=1)
        for cell in report.get("heatmap_cells", []):
            hx, hy = _xy(cell["center_xy"][0], cell["center_xy"][1])
            ratio = cell["count"] / max(max_cnt, 1)
            r = int(12 + 24 * ratio)
            col = (240, int(190 - 140 * ratio), 48)
            draw.ellipse([hx - r, hy - r, hx + r, hy + r], outline=col, width=2)
        for d in report.get("deaths", []):
            dx, dy = _xy(d[0], d[1])
            draw.ellipse([dx - 4, dy - 4, dx + 4, dy + 4], fill=(239, 68, 68))

        # Draw navigation bottlenecks
        for bn in report.get("bottlenecks", []):
            loc = bn.get("location")
            if loc:
                bx, by = _xy(loc[0], loc[1])
                draw.rectangle([bx - 6, by - 6, bx + 6, by + 6], outline=(255, 255, 0), width=2)

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(out), format="PNG")
        return {"ok": True, "out_path": str(out), "width": img.size[0], "height": img.size[1]}
