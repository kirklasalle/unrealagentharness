"""
Iterative Multi-Angle Live-Viewport VLM Art-Direction Loop for Unreal Agent Harness (MIT).

Closes the visual quality loop across 3 capture backends:
  1. Live attached UnrealEd viewport capture (`CAMERA MOVETO` + `VisionInspector.capture_viewport`)
  2. Custom VLM / test capture hook (`capture_fn`)
  3. Zero-GPU headless T3D software preview (`core.t3d_renderer.render_t3d_to_image`)

Inspects lighting contrast, HOM/void tearing, skybox zeniths, and Layer A geometry,
produces structured corrective directives, and optionally applies non-destructive
T3D lighting/contrast polish + re-evaluates across multiple passes.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .formula_engine import _generate_actor_t3d
from .logger import get_logger
from .t3d_inspector import LayerALevelCritic, T3DSceneGraph
from .vision_inspector import VisionInspector

logger = get_logger("ArtDirector", "art_director.log")


class VisualArtDirector:
    """Automated multi-angle visual critique and lighting/vista polish engine."""

    @staticmethod
    def _largest_add_bbox(graph: T3DSceneGraph) -> Tuple[float, float, float, float, float, float]:
        adds = [b for b in graph.level_brushes() if b.csg_oper == "CSG_Add"]
        if not adds:
            return graph.world_bbox or (-512.0, -512.0, -256.0, 512.0, 512.0, 256.0)
        best = max(
            adds,
            key=lambda b: (b.bbox[3] - b.bbox[0]) * (b.bbox[4] - b.bbox[1]) * max(b.bbox[5] - b.bbox[2], 1.0),
        )
        return best.bbox

    @classmethod
    def plan_vista_shots(
        cls,
        graph: T3DSceneGraph,
        preset: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Computes 4 framed camera shots (hero, landmark, interior/start, tactical overview)."""
        vi = VisionInspector()
        world_box = graph.world_bbox or (-1024.0, -1024.0, -512.0, 1024.0, 1024.0, 512.0)
        landmark_box = cls._largest_add_bbox(graph)

        starts = graph.actors_of_class("PlayerStart")
        if starts:
            px, py, pz = starts[0].location
            interior_box = (px - 256.0, py - 256.0, pz - 128.0, px + 256.0, py + 256.0, pz + 192.0)
        else:
            interior_box = landmark_box

        specs = [
            ("hero_vista", world_box, 45.0, 24.0, 1.55, "iso", True),
            ("landmark_closeup", landmark_box, 210.0, 18.0, 1.35, "front", True),
            ("interior_contrast", interior_box, 35.0, 12.0, 1.25, "side", False),
            ("overview_tactical", world_box, 135.0, 58.0, 1.80, "top", False),
        ]

        shots: List[Dict[str, Any]] = []
        for name, bbox, az, el, dist_scale, offline_view, outdoor in specs:
            shots.append({
                "name": name,
                "preset": preset or "custom",
                "bbox": [round(float(v), 2) for v in bbox],
                "angle_deg": az,
                "elevation_deg": el,
                "distance_scale": dist_scale,
                "offline_view": offline_view,
                "outdoor": outdoor,
                "camera_commands": vi.frame_target_commands(
                    bbox, angle_deg=az, elevation_deg=el, distance_scale=dist_scale
                ),
            })
        return shots

    @staticmethod
    def critique_shot(
        image: Any,
        shot: Dict[str, Any],
        require_skybox: bool = True,
    ) -> Dict[str, Any]:
        """Scores a single shot `[0..100]` and generates corrective lighting/BSP directives."""
        vi = VisionInspector()
        vis = vi.analyze_lighting_and_hom(image)
        sky: Optional[Dict[str, Any]] = None
        if require_skybox and shot.get("outdoor", False):
            sky = vi.verify_skybox_screenshot(image)

        score = 100
        directives: List[Dict[str, Any]] = []
        grade = vis.get("lighting_grade", "unavailable")

        if vis.get("hom_suspected"):
            score -= 40
            directives.append({
                "action": "rebuild_bsp_fix_hom",
                "shot": shot.get("name"),
                "reason": "Suspected HOM or void border tearing detected in viewport.",
                "findings": vis.get("findings", []),
            })

        if grade == "too_dark":
            score -= 35
            directives.append({
                "action": "boost_fill_lighting",
                "shot": shot.get("name"),
                "reason": "Mean luminance or shadow floor is too dark for readable combat.",
                "metrics": vis.get("metrics", {}),
            })
        elif grade == "overexposed":
            score -= 25
            directives.append({
                "action": "reduce_overexposure",
                "shot": shot.get("name"),
                "reason": "Viewport highlights are clipped/overexposed.",
                "metrics": vis.get("metrics", {}),
            })
        elif grade == "low_contrast":
            score -= 20
            directives.append({
                "action": "enhance_contrast_hsv",
                "shot": shot.get("name"),
                "reason": "Dynamic contrast ratio is flat (< 1.35); needs key-to-fill HSV separation.",
                "metrics": vis.get("metrics", {}),
            })
        elif grade == "unavailable" or grade == "empty":
            score -= 60
            directives.append({
                "action": "capture_retry",
                "shot": shot.get("name"),
                "reason": "Viewport image unavailable.",
            })

        if sky is not None and not sky.get("ok"):
            score -= 20
            directives.append({
                "action": "repair_skybox",
                "shot": shot.get("name"),
                "reason": "Upper-third skybox check failed (void/red failure).",
                "findings": sky.get("findings", []),
            })

        score = max(0, min(100, score))
        ok = bool(vis.get("ok")) and (sky is None or bool(sky.get("ok")))
        return {
            "shot": shot.get("name"),
            "ok": ok,
            "score": score,
            "lighting_hom": vis,
            "skybox": sky,
            "directives": directives,
        }

    @staticmethod
    def apply_directives_to_t3d(
        t3d_path: Path,
        directives: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Applies deterministic lighting and contrast improvements directly to `t3d_path`
        based on Art-Director critique directives while preserving watertight CSG.
        """
        path = Path(t3d_path)
        if not path.exists():
            return {"ok": False, "applied_count": 0, "changes": [], "error": f"Missing T3D: {path}"}

        text = path.read_text(encoding="utf-8", errors="replace")
        actions = {d.get("action") for d in directives}
        changes: List[str] = []
        live_exec_commands: List[str] = []

        if "boost_fill_lighting" in actions:
            text = re.sub(
                r"(LightBrightness\s*=\s*)(\d+)",
                lambda m: f"{m.group(1)}{min(255, int(round(int(m.group(2)) * 1.25 + 24)))}",
                text,
            )
            text = re.sub(
                r"(AmbientBrightness\s*=\s*)(\d+)",
                lambda m: f"{m.group(1)}{min(112, int(m.group(2)) + 16)}",
                text,
            )
            if "Name=ArtDirFillBounce0" not in text:
                fill_light = _generate_actor_t3d(
                    "Engine.Light",
                    "ArtDirFillBounce0",
                    (0.0, 0.0, 128.0),
                    {
                        "LightBrightness": 195,
                        "LightHue": 148,
                        "LightSaturation": 145,
                        "LightRadius": 128,
                        "bCorona": "True",
                    },
                )
                if "End Map" in text:
                    idx = text.rfind("End Map")
                    text = text[:idx] + fill_light + "\n" + text[idx:]
                else:
                    text = text.rstrip() + "\n" + fill_light + "\n"
            changes.append("Boosted LightBrightness (+25%), raised AmbientBrightness (+16), and injected ArtDirFillBounce0 corona light.")
            live_exec_commands.extend(["LIGHT APPLY", "VIEWPORT REDRAW"])

        if "reduce_overexposure" in actions:
            text = re.sub(
                r"(LightBrightness\s*=\s*)(\d+)",
                lambda m: f"{m.group(1)}{max(96, int(round(int(m.group(2)) * 0.80)))}",
                text,
            )
            changes.append("Scaled LightBrightness by 0.80x to recover highlight headroom.")
            live_exec_commands.extend(["LIGHT APPLY", "VIEWPORT REDRAW"])

        if "enhance_contrast_hsv" in actions:
            text = re.sub(
                r"(LightSaturation\s*=\s*)(\d+)",
                lambda m: f"{m.group(1)}{max(16, int(m.group(2)) - 28)}",
                text,
            )
            text = re.sub(
                r"(AmbientBrightness\s*=\s*)(\d+)",
                lambda m: f"{m.group(1)}{max(28, int(m.group(2)) - 8)}",
                text,
            )
            changes.append("Enhanced HSV chroma separation (LightSaturation -28 in UE1 inverted scale) and deepened ambient shadow floor (-8).")
            live_exec_commands.extend(["LIGHT APPLY", "VIEWPORT REDRAW"])

        if "rebuild_bsp_fix_hom" in actions:
            live_exec_commands.extend(["MAP REBUILD", "LIGHT APPLY", "VIEWPORT REDRAW"])
            changes.append("Scheduled full BSP/Lighting rebuild (`MAP REBUILD` + `LIGHT APPLY`) to clear HOM.")

        if changes and path.exists():
            path.write_text(text, encoding="utf-8")

        dedup_cmds: List[str] = []
        for cmd in live_exec_commands:
            if cmd not in dedup_cmds:
                dedup_cmds.append(cmd)

        return {
            "ok": True,
            "applied_count": len(changes),
            "changes": changes,
            "live_exec_commands": dedup_cmds,
            "t3d_path": str(path),
        }

    @classmethod
    def run_art_direction_loop(
        cls,
        t3d_path: Optional[Path] = None,
        controller: Any = None,
        max_passes: int = 2,
        auto_apply: bool = False,
        output_dir: Optional[Path] = None,
        capture_fn: Optional[Callable[[Dict[str, Any], int], Any]] = None,
        require_skybox: bool = True,
    ) -> Dict[str, Any]:
        """
        Executes multi-angle visual critique and optional automated polish iterations.
        Returns structured `uah.art_direction_report.v1` JSON.
        """
        out_dir = Path(output_dir) if output_dir else (Path(__file__).resolve().parent.parent / "logs" / "screenshots" / "art_direction")
        out_dir.mkdir(parents=True, exist_ok=True)

        resolved_t3d: Optional[Path] = Path(t3d_path) if t3d_path else None
        is_live = bool(controller is not None and getattr(controller, "is_connected", lambda: False)())

        if resolved_t3d is None and is_live and hasattr(controller, "export_live_scene_t3d"):
            export_res = controller.export_live_scene_t3d(out_dir / "live_art_dir_scene.t3d")
            if isinstance(export_res, (str, Path)):
                resolved_t3d = Path(export_res)
            elif isinstance(export_res, dict) and export_res.get("success") and export_res.get("t3d_path"):
                resolved_t3d = Path(export_res["t3d_path"])

        if resolved_t3d is not None and resolved_t3d.exists():
            graph = T3DSceneGraph.from_file(resolved_t3d)
        else:
            graph = T3DSceneGraph.from_text("", source="<empty>")

        passes_cap = max(1, min(int(max_passes), 4))
        passes: List[Dict[str, Any]] = []
        saved_screenshots: List[str] = []
        vi = VisionInspector()

        for pass_idx in range(1, passes_cap + 1):
            if resolved_t3d is not None and resolved_t3d.exists():
                graph = T3DSceneGraph.from_file(resolved_t3d)

            lint = LayerALevelCritic.lint(graph, include_contacts=False)
            shots = cls.plan_vista_shots(graph)
            shot_reports: List[Dict[str, Any]] = []
            pass_directives: List[Dict[str, Any]] = []

            for shot in shots:
                img = None
                capture_source = "none"
                if capture_fn is not None:
                    img = capture_fn(shot, pass_idx)
                    capture_source = "custom_hook"
                elif is_live:
                    try:
                        controller.execute_batch(shot["camera_commands"])
                        hwnd, _, _ = controller.find_unrealed_window()
                        if hwnd:
                            img = vi.capture_viewport(hwnd, "perspective")
                            capture_source = "live_unrealed"
                    except Exception as exc:
                        logger.debug(f"Live viewport capture fallback for {shot['name']}: {exc}")

                if img is None and resolved_t3d is not None and resolved_t3d.exists():
                    from .t3d_renderer import render_t3d_preview
                    img = render_t3d_preview(graph, view=shot["offline_view"], size=512)
                    capture_source = "offline_t3d_renderer"

                shot_png: Optional[str] = None
                if img is not None:
                    png_path = out_dir / f"pass{pass_idx}_{shot['name']}.png"
                    try:
                        img.save(str(png_path))
                        shot_png = str(png_path)
                        saved_screenshots.append(shot_png)
                    except Exception:
                        pass

                crit = cls.critique_shot(img, shot, require_skybox=require_skybox)
                crit["capture_source"] = capture_source
                crit["screenshot"] = shot_png
                shot_reports.append(crit)
                pass_directives.extend(crit["directives"])

            avg_score = round(sum(s["score"] for s in shot_reports) / max(len(shot_reports), 1), 2)
            patch_result: Optional[Dict[str, Any]] = None

            if auto_apply and pass_directives and pass_idx < passes_cap:
                if is_live and hasattr(controller, "tx_checkpoint"):
                    try:
                        controller.tx_checkpoint(tag=f"art_dir_pass_{pass_idx}")
                    except Exception:
                        pass
                if resolved_t3d is not None and resolved_t3d.exists():
                    patch_result = cls.apply_directives_to_t3d(resolved_t3d, pass_directives)
                    live_cmds = list(patch_result.get("live_exec_commands") or [])
                    if patch_result.get("applied_count", 0) > 0:
                        live_cmds = ["MAP NEW", f'MAP IMPORT FILE="{resolved_t3d}"', *live_cmds]
                        patch_result["live_exec_commands"] = live_cmds
                    if is_live and live_cmds:
                        try:
                            controller.execute_batch(live_cmds)
                        except Exception:
                            pass

            passes.append({
                "pass": pass_idx,
                "score": avg_score,
                "layer_a_errors": lint.get("error_count", 0),
                "shots": shot_reports,
                "directives": pass_directives,
                "patch_applied": patch_result,
            })

            if not pass_directives:
                break

        initial_score = passes[0]["score"] if passes else 0.0
        final_score = passes[-1]["score"] if passes else 0.0
        final_directives = passes[-1]["directives"] if passes else []

        return {
            "schema": "uah.art_direction_report.v1",
            "ok": len(final_directives) == 0 and final_score >= 70.0,
            "t3d_path": str(resolved_t3d) if resolved_t3d else None,
            "live_connected": is_live,
            "passes_run": len(passes),
            "initial_score": initial_score,
            "final_score": final_score,
            "score_delta": round(final_score - initial_score, 2),
            "passes": passes,
            "final_directives": final_directives,
            "saved_screenshots": saved_screenshots,
        }
