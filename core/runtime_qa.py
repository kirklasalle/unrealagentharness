"""
End-to-End Runtime QA & Game-Boot Certification for Unreal Agent Harness.

Unifies:
  1. T3D watertight geometry validation
  2. Layer A level craftsmanship & PlayerStart capsule-fit assertions
  3. Visual lighting/HOM & skybox screenshot checks (`VisionInspector`)
  4. UnrealTournament / UnrealEd runtime log verification (map load + player login + crash scan)
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .logger import get_logger
from .t3d_inspector import LayerALevelCritic, T3DSceneGraph, _point_in_bbox

logger = get_logger("RuntimeQA", "runtime_qa.log")

BLOCKING_GAME_LOG_PATTERNS = (
    "general protection fault",
    "assertion failed",
    "critical:",
    "failed to spawn player actor",
    "no valid start found",
    "can't find file",
    "failed loading",
    "appError",
)


class RuntimeQACertifier:
    """Deterministic runtime QA and boot certification suite."""

    @staticmethod
    def certify_game_log(
        log_source: Union[str, Path],
        expected_map: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Inspects UnrealTournament.log / UnrealEd.log content or path for:
          - Successful map load (`LoadMap:` / `Browse:`) matching `expected_map`
          - Successful player login (`Login:` / `Join succeeded` / `Possessed` / `GameInfo::Login`)
          - Zero blocking engine crashes or spawn/asset failures
        """
        if isinstance(log_source, Path) or (
            isinstance(log_source, str) and "\n" not in log_source and len(log_source) < 300 and Path(log_source).exists()
        ):
            p = Path(log_source)
            if not p.exists():
                return {
                    "ok": False,
                    "map_loaded": False,
                    "player_logged_in": False,
                    "matched_map": "",
                    "blocking_errors": [f"Log file not found: {p}"],
                }
            text = p.read_text(encoding="utf-8", errors="replace")
        else:
            text = str(log_source or "")

        lines = text.splitlines()
        matched_map = ""
        map_loaded = False
        player_logged_in = False
        blocking_errors: List[str] = []

        exp_stem = Path(expected_map).stem.lower() if expected_map else ""

        for raw_line in lines:
            line = raw_line.strip()
            low = line.lower()

            m_load = re.search(r"(?:LoadMap|Browse):\s*([^\s?]+)", line, flags=re.IGNORECASE)
            if m_load:
                cand = Path(m_load.group(1)).stem
                matched_map = cand
                if not exp_stem or exp_stem in cand.lower():
                    map_loaded = True

            if any(tok in low for tok in ("login:", "join succeeded", "gameinfo::login", "possessed")):
                player_logged_in = True

            for pat in BLOCKING_GAME_LOG_PATTERNS:
                if pat.lower() in low:
                    blocking_errors.append(line)
                    break

        ok = map_loaded and player_logged_in and not blocking_errors
        return {
            "ok": ok,
            "map_loaded": map_loaded,
            "player_logged_in": player_logged_in,
            "matched_map": matched_map,
            "blocking_errors": blocking_errors,
        }

    @classmethod
    def certify_map_package(
        cls,
        t3d_path: Path,
        controller: Any,
        screenshot: Any = None,
        game_log_path: Optional[Path] = None,
        expected_map: Optional[str] = None,
        require_skybox: bool = False,
    ) -> Dict[str, Any]:
        """Runs all offline & runtime certification gates and emits `uah.runtime_certification.v1`."""
        from .vision_inspector import VisionInspector

        p = Path(t3d_path)
        gates: Dict[str, Any] = {}
        all_ok = True

        # Gate 1: Watertight T3D geometry & texture sanity
        wt = controller.validate_t3d_geometry_watertight(p)
        gates["watertight_geometry"] = wt
        all_ok = all_ok and bool(wt.get("ok"))

        # Gate 2: Layer A level critic & capsule-fit / grounding assertions
        if p.exists():
            graph = T3DSceneGraph.from_file(p)
            lint = LayerALevelCritic.lint(graph, include_contacts=False)
            assertions_list = [
                "has_playerstart",
                "grounded(PlayerStart)",
                "capsule_fit(PlayerStart)",
                "within_budget",
            ]
            if require_skybox:
                assertions_list.append("has_skybox")
            assert_res = LayerALevelCritic.evaluate_assertions(graph, assertions_list)
            gates["layer_a_lint"] = lint
            gates["spatial_assertions"] = assert_res
            all_ok = all_ok and bool(lint.get("errors_ok")) and bool(assert_res.get("ok"))
        else:
            gates["layer_a_lint"] = {"ok": False, "error": f"Missing T3D: {p}"}
            all_ok = False

        # Gate 3: Visual HOM, lighting contrast & optional skybox screenshot check
        if screenshot is not None:
            vi = VisionInspector()
            visual = vi.analyze_lighting_and_hom(screenshot)
            gates["visual_lighting_hom"] = visual
            all_ok = all_ok and bool(visual.get("ok"))
            if require_skybox:
                sky_vis = vi.verify_skybox_screenshot(screenshot)
                gates["skybox_visual"] = sky_vis
                all_ok = all_ok and bool(sky_vis.get("ok"))

        # Gate 4: Runtime game-boot & player-login log certification
        if game_log_path is not None:
            boot_cert = cls.certify_game_log(Path(game_log_path), expected_map=expected_map)
            gates["game_boot"] = boot_cert
            all_ok = all_ok and bool(boot_cert.get("ok"))

        passed_names = [
            k for k, v in gates.items()
            if isinstance(v, dict) and (bool(v.get("errors_ok", v.get("ok"))) if k == "layer_a_lint" else bool(v.get("ok")))
        ]
        failed_names = [
            k for k, v in gates.items()
            if isinstance(v, dict) and not (bool(v.get("errors_ok", v.get("ok"))) if k == "layer_a_lint" else bool(v.get("ok")))
        ]
        all_ok = all_ok and (len(failed_names) == 0)
        return {
            "schema": "uah.runtime_certification.v1",
            "ok": all_ok,
            "t3d_path": str(p),
            "passed_gates": passed_names,
            "failed_gates": failed_names,
            "gates": gates,
            "summary": f"Certification {'PASSED' if all_ok else 'FAILED'} ({len(passed_names)}/{len(gates)} gates OK).",
        }


class ValleyBlockoutGate:
    """Acceptance gate for the Phase 2 Valley Fortress measured macro blockout."""

    MIN_VALLEY_SPAN_UU = 2560.0

    @classmethod
    def verify(cls, t3d_path: Path, controller: Any) -> Dict[str, Any]:
        p = Path(t3d_path)
        if not p.exists():
            return {"ok": False, "error": f"Valley blockout T3D not found: {p}", "checks": {}}

        wt = controller.validate_t3d_geometry_watertight(p)
        graph = T3DSceneGraph.from_file(p)
        bbox = graph.world_bbox or (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]

        lvl_brushes = graph.level_brushes()
        has_east_mass = any(b.bbox[3] > 0.0 for b in lvl_brushes)
        has_west_mass = any(b.bbox[0] < 0.0 for b in lvl_brushes)
        assertions = LayerALevelCritic.evaluate_assertions(
            graph,
            ["has_playerstart", "grounded(PlayerStart)", "capsule_fit(PlayerStart)", "has_skybox"],
        )

        checks = {
            "watertight": bool(wt.get("ok")),
            "macro_span": span_x >= cls.MIN_VALLEY_SPAN_UU and span_y >= cls.MIN_VALLEY_SPAN_UU,
            "east_west_balance": has_east_mass and has_west_mass,
            "spatial_assertions": bool(assertions.get("ok")),
        }
        return {
            "ok": all(checks.values()),
            "checks": checks,
            "span_uu": [round(span_x, 1), round(span_y, 1)],
            "watertight": wt,
            "assertions": assertions,
        }


class SkyboxAcceptanceGate:
    """Acceptance gate verifying isolated SkyZoneInfo chamber, FakeBackdrop surfaces, and skybox screenshot."""

    @staticmethod
    def verify(t3d_path: Path, screenshot: Any = None) -> Dict[str, Any]:
        from .vision_inspector import VisionInspector

        p = Path(t3d_path)
        if not p.exists():
            return {"ok": False, "error": f"Skybox T3D not found: {p}", "checks": {}}

        graph = T3DSceneGraph.from_file(p)
        skyzones = graph.actors_of_class("SkyZoneInfo")
        sub_brushes = [b for b in graph.level_brushes() if b.csg_oper == "CSG_Subtract"]
        fake_backdrop_brushes = [b for b in graph.level_brushes() if b.has_fake_backdrop]

        isolated_chamber = False
        starts = graph.actors_of_class("PlayerStart")
        if skyzones and sub_brushes:
            sz_loc = skyzones[0].location
            for sb in sub_brushes:
                if _point_in_bbox(sz_loc, sb.bbox, margin=0.0):
                    shares_playerstart = any(_point_in_bbox(ps.location, sb.bbox, margin=0.0) for ps in starts)
                    if not shares_playerstart:
                        isolated_chamber = True
                        break

        checks: Dict[str, bool] = {
            "has_skyzone": len(skyzones) > 0,
            "isolated_sky_chamber": isolated_chamber,
            "has_fake_backdrop": len(fake_backdrop_brushes) > 0,
            "no_deprecated_textures": len(graph.deprecated_textures) == 0,
        }
        visual_report: Optional[Dict[str, Any]] = None
        if screenshot is not None:
            visual_report = VisionInspector().verify_skybox_screenshot(screenshot)
            checks["screenshot_valid"] = bool(visual_report.get("ok"))

        return {
            "ok": all(checks.values()),
            "checks": checks,
            "skyzone_count": len(skyzones),
            "fake_backdrop_brush_count": len(fake_backdrop_brushes),
            "deprecated_textures": graph.deprecated_textures,
            "visual": visual_report,
        }
