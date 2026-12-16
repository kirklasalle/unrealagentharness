"""
Phase 2: Multimodal Vision Inspector for UnrealEd Viewports.
Captures UnrealEd viewport framebuffers and provides structured
analysis interfaces for LLM-based spatial reasoning.

Supports:
  - Viewport screenshot capture via Win32 + PIL
  - Viewport region extraction (3D perspective, top/front/side ortho)
  - Screenshot annotation with grid overlays
  - Image encoding for multimodal LLM dispatch (base64 PNG)
"""

import base64
import ctypes
import io
import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageStat
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import win32con
    import win32gui
    import win32ui
    HAS_PYWIN32 = True
except ImportError:
    HAS_PYWIN32 = False

from .bootstrap import get_dpi_scale_factor
from .logger import get_logger
from .reference_analyzer import ReferenceAnalyzer

logger = get_logger("VisionInspector", "vision_inspector.log")

# OldUnreal 469e & UnrealEd Standard Viewport Layout:
# ┌──────────────┬──────────────┬──────────────┐
# │   Top (XY)   │  Front (XZ)  │  Side (YZ)   │
# ├──────────────┴──────────────┴──────────────┤
# │             Dynamic Light (3D)             │
# └────────────────────────────────────────────┘

VIEWPORT_QUADRANTS = {
    "top":           (0.0, 0.0, 1.0 / 3.0, 0.5),     # top-left (x%, y%, w%, h%)
    "front":         (1.0 / 3.0, 0.0, 1.0 / 3.0, 0.5), # top-center
    "side":          (2.0 / 3.0, 0.0, 1.0 / 3.0, 0.5), # top-right
    "perspective":   (0.0, 0.5, 1.0, 0.5),           # bottom full-width
    "dynamic_light": (0.0, 0.5, 1.0, 0.5),           # alias for bottom dynamic light
}


class VisionInspector:
    """
    Multimodal viewport capture and analysis for UnrealEd.
    Provides screenshot acquisition, viewport region extraction,
    and base64 encoding for LLM vision dispatch.
    """

    def __init__(self, screenshots_dir: Optional[str] = None):
        if screenshots_dir:
            self.screenshots_dir = Path(screenshots_dir)
        else:
            self.screenshots_dir = Path(__file__).resolve().parent.parent / "logs" / "screenshots"
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.reference_analyzer = ReferenceAnalyzer(self.screenshots_dir.parent / "reference_artifacts")

    def analyze_reference(self, image_path: str, annotation_regions: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Analyzes a supplied reference and returns its normalized scene graph."""
        graph_path = self.reference_analyzer.analyze_to_json(Path(image_path))
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        graph["scene_graph_path"] = str(graph_path)
        return graph

    def analyze_viewport_quality(self, image: "Image.Image") -> Dict[str, Any]:
        """Runs deterministic visual smoke checks on a captured viewport."""
        if image is None:
            return {"ok": False, "reason": "No viewport image supplied"}
        rgb = image.convert("RGB")
        pixels = list(rgb.get_flattened_data() if hasattr(rgb, "get_flattened_data") else rgb.getdata())
        if not pixels:
            return {"ok": False, "reason": "Empty viewport image"}
        width, height = rgb.size
        upper = pixels[: max(width * max(height // 3, 1), 1)]
        red_like = sum(1 for r, g, b in upper if r > 110 and r > g * 1.35 and r > b * 1.35)
        dark = sum(1 for r, g, b in upper if r < 20 and g < 20 and b < 20)
        upper_count = max(len(upper), 1)
        return {
            "ok": red_like / upper_count < 0.45,
            "upper_red_ratio": round(red_like / upper_count, 4),
            "upper_dark_ratio": round(dark / upper_count, 4),
            "size": {"width": width, "height": height},
            "findings": (["opaque_or_red_upper_surface"] if red_like / upper_count >= 0.45 else []),
        }

    def capture_full_window(self, hwnd: int) -> Optional[Image.Image]:
        """
        Captures the full UnrealEd window content as a PIL Image.

        Uses DPI-aware coordinates so that captures on 4K / multi-monitor
        setups produce pixel-accurate images rather than virtualised blurry
        screenshots.  DPI awareness is initialised at bootstrap import-time.

        Args:
            hwnd: Win32 window handle for the UnrealEd main frame.

        Returns:
            PIL Image or None if capture fails.
        """
        if not HAS_PIL or not HAS_PYWIN32:
            logger.warning("PIL or pywin32 not available for viewport capture.")
            return None

        if not hwnd or hwnd <= 0:
            logger.debug(f"Invalid or null window handle ({hwnd}); skipping window capture.")
            return None

        try:
            if not win32gui.IsWindow(hwnd):
                logger.debug(f"Window handle ({hwnd}) is not an active window; skipping capture.")
                return None
            rect = win32gui.GetWindowRect(hwnd)
            img = self.capture_window_printwindow(hwnd)
            if img is None:
                # Fallback to DPI-aware screen grab when PrintWindow returns blank D3D surface
                bbox = (rect[0], rect[1], rect[2], rect[3])
                img = ImageGrab.grab(bbox=bbox)
            dpi_scale = get_dpi_scale_factor(hwnd)
            logger.info(
                f"Captured full window: {img.size[0]}x{img.size[1]}px "
                f"(DPI scale: {dpi_scale:.2f}x)"
            )
            return img
        except Exception as e:
            logger.debug(f"Full window capture failed for hwnd {hwnd}: {e}")
            return None

    def _resolve_viewport_child_hwnd(self, main_hwnd: int, viewport: str) -> Optional[int]:
        """Matches a requested viewport name ('top', 'front', 'side', 'perspective', 'dynamic_light') to a child HWND."""
        children = self.find_viewport_child_hwnds(main_hwnd)
        if not children:
            return None

        vp = viewport.strip().lower()
        title_hints = {
            "top": ("top", "xy"),
            "front": ("front", "xz"),
            "side": ("side", "yz"),
            "perspective": ("dynamic", "3d", "persp", "textured"),
            "dynamic_light": ("dynamic", "3d", "persp", "textured"),
        }
        hints = title_hints.get(vp, ())
        for child in children:
            title_low = str(child.get("title", "")).lower()
            if any(h in title_low for h in hints):
                return int(child["hwnd"])

        # Spatial layout fallback when >= 4 child viewports exist:
        # top row (3 smallest Y) sorted by X -> top, front, side; bottom/largest -> 3D perspective
        if len(children) >= 4:
            by_y = sorted(children, key=lambda c: (c["rect"][1], c["rect"][0]))
            top_row = sorted(by_y[:3], key=lambda c: c["rect"][0])
            bottom_row = sorted(by_y[3:], key=lambda c: c["width"] * c["height"], reverse=True)
            if vp == "top":
                return int(top_row[0]["hwnd"])
            if vp == "front":
                return int(top_row[1]["hwnd"])
            if vp == "side":
                return int(top_row[2]["hwnd"])
            if vp in ("perspective", "dynamic_light") and bottom_row:
                return int(bottom_row[0]["hwnd"])
        return None

    def capture_viewport(
        self,
        hwnd: int,
        viewport: str = "perspective",
    ) -> Optional[Image.Image]:
        """
        Captures a specific viewport quadrant from the UnrealEd window.
        Prefers direct child-viewport HWND capture when available, falling back
        to DPI-aware quadrant cropping from the full UnrealEd window.
        """
        if viewport in VIEWPORT_QUADRANTS:
            child_hwnd = self._resolve_viewport_child_hwnd(hwnd, viewport)
            if child_hwnd:
                direct = self.capture_window_printwindow(child_hwnd)
                if direct is not None:
                    logger.info(
                        f"Captured '{viewport}' directly from child HWND {child_hwnd}: "
                        f"{direct.size[0]}x{direct.size[1]}px"
                    )
                    return direct

        full_img = self.capture_full_window(hwnd)
        if full_img is None:
            return None

        if viewport not in VIEWPORT_QUADRANTS:
            logger.warning(f"Unknown viewport '{viewport}', defaulting to full window.")
            return full_img

        x_pct, y_pct, w_pct, h_pct = VIEWPORT_QUADRANTS[viewport]
        img_w, img_h = full_img.size

        # Account for title bar and toolbars (approximate offsets).
        # These physical-pixel constants are measured at 96 DPI (100%).
        # On HiDPI displays the OS scales chrome proportionally, so we
        # multiply by the DPI scale factor for pixel-accurate cropping.
        dpi_scale = get_dpi_scale_factor(hwnd)
        toolbar_height = int(80 * dpi_scale)   # toolbar + menu bar
        status_height  = int(24 * dpi_scale)    # status bar
        content_h = img_h - toolbar_height - status_height

        left = int(x_pct * img_w)
        top = toolbar_height + int(y_pct * content_h)
        right = left + int(w_pct * img_w)
        bottom = top + int(h_pct * content_h)

        cropped = full_img.crop((left, top, right, bottom))
        logger.info(
            f"Captured '{viewport}' viewport: {cropped.size[0]}x{cropped.size[1]}px "
            f"(DPI scale: {dpi_scale:.2f}x)"
        )
        return cropped

    def save_screenshot(
        self,
        image: Image.Image,
        name: str = "viewport",
    ) -> str:
        """Saves a screenshot to the logs/screenshots directory. Returns the file path."""
        import time
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{timestamp}.png"
        filepath = self.screenshots_dir / filename
        image.save(str(filepath), format="PNG")
        logger.info(f"Screenshot saved: {filepath}")
        return str(filepath)

    def image_to_base64(self, image: Image.Image, max_width: int = 1024) -> str:
        """
        Encodes a PIL Image as a base64 PNG string for multimodal LLM dispatch.
        Optionally resizes to max_width to stay within token limits.
        """
        # Resize if needed
        if image.size[0] > max_width:
            ratio = max_width / image.size[0]
            new_size = (max_width, int(image.size[1] * ratio))
            image = image.resize(new_size, Image.LANCZOS)

        buf = io.BytesIO()
        image.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        logger.info(f"Encoded image to base64: {len(b64)} chars, {image.size[0]}x{image.size[1]}px")
        return b64

    def annotate_with_grid(
        self,
        image: Image.Image,
        grid_size: int = 64,
        color: str = "cyan",
        opacity: int = 80,
    ) -> Image.Image:
        """
        Overlays a reference grid on a viewport screenshot.
        Useful for spatial orientation in multimodal vision analysis.
        """
        annotated = image.copy().convert("RGBA")
        overlay = Image.new("RGBA", annotated.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Parse color
        color_map = {
            "cyan": (0, 255, 255, opacity),
            "green": (0, 255, 0, opacity),
            "red": (255, 0, 0, opacity),
            "yellow": (255, 255, 0, opacity),
            "white": (255, 255, 255, opacity),
        }
        rgba = color_map.get(color.lower(), (0, 255, 255, opacity))

        w, h = annotated.size
        for x in range(0, w, grid_size):
            draw.line([(x, 0), (x, h)], fill=rgba, width=1)
        for y in range(0, h, grid_size):
            draw.line([(0, y), (w, y)], fill=rgba, width=1)

        result = Image.alpha_composite(annotated, overlay)
        return result.convert("RGB")

    def build_vision_context(
        self,
        hwnd: int,
        viewports: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Captures specified viewports and packages them as a structured
        multimodal context payload for LLM dispatch.

        Args:
            hwnd: UnrealEd window handle.
            viewports: List of viewport names to capture.
                       Defaults to ['perspective'] for minimal token cost.

        Returns:
            Dict with base64-encoded images and metadata.
        """
        if viewports is None:
            viewports = ["perspective"]

        context: Dict[str, Any] = {
            "type": "unrealed_viewport_capture",
            "viewports": {},
            "available": HAS_PIL and HAS_PYWIN32,
        }

        if not context["available"]:
            context["error"] = "PIL or pywin32 not installed"
            return context

        for vp_name in viewports:
            img = self.capture_viewport(hwnd, vp_name)
            if img is not None:
                context["viewports"][vp_name] = {
                    "base64_png": self.image_to_base64(img),
                    "width": img.size[0],
                    "height": img.size[1],
                }

        logger.info(f"Built vision context: {len(context['viewports'])} viewport(s) captured")
        return context

    def capture_all_viewports(self, hwnd: int) -> Dict[str, Optional["Image.Image"]]:
        """
        Captures all 4 standard viewports (top, front, side, perspective/dynamic_light)
        as individual PIL Images.
        """
        return {
            "top": self.capture_viewport(hwnd, "top"),
            "front": self.capture_viewport(hwnd, "front"),
            "side": self.capture_viewport(hwnd, "side"),
            "dynamic_light": self.capture_viewport(hwnd, "dynamic_light"),
        }

    def capture_standard_quad_view(self, hwnd: int) -> Dict[str, Any]:
        """
        Captures all standard viewports (Top, Front, Side, and Dynamic Light)
        and packages them for multimodal LLM spatial evaluation.
        """
        return self.build_vision_context(hwnd, viewports=["top", "front", "side", "dynamic_light"])

    def find_viewport_child_hwnds(self, main_hwnd: int) -> List[Dict[str, Any]]:
        """
        Enumerates UnrealEd child viewport windows so captures can target
        the actual viewport HWND instead of fixed screen percentages.
        """
        if not HAS_PYWIN32 or not main_hwnd or main_hwnd <= 0:
            return []
        try:
            if not win32gui.IsWindow(main_hwnd):
                return []
        except Exception:
            return []

        results: List[Dict[str, Any]] = []

        def _enum_child(chwnd, _extra):
            try:
                if not win32gui.IsWindowVisible(chwnd):
                    return True
                cls = win32gui.GetClassName(chwnd)
                title = win32gui.GetWindowText(chwnd)
                rect = win32gui.GetWindowRect(chwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                cls_low = cls.lower()
                if w >= 120 and h >= 90 and (
                    "viewport" in cls_low
                    or "wwindow" in cls_low
                    or "unreal" in cls_low
                ):
                    if "toolbar" not in cls_low and "edit" not in cls_low and "status" not in cls_low:
                        results.append({
                            "hwnd": chwnd,
                            "class_name": cls,
                            "title": title,
                            "rect": list(rect),
                            "width": w,
                            "height": h,
                        })
            except Exception:
                pass
            return True

        try:
            win32gui.EnumChildWindows(main_hwnd, _enum_child, None)
        except Exception:
            return []

        results.sort(key=lambda item: (item["rect"][1], item["rect"][0]))
        return results

    def capture_window_printwindow(self, hwnd: int) -> Optional["Image.Image"]:
        """
        Captures an HWND using Win32 `PrintWindow(..., PW_RENDERFULLCONTENT)`.
        Returns None if unavailable or if D3D/OpenGL produces a flat blank buffer
        so callers can fall back to `ImageGrab.grab`.
        """
        if not HAS_PIL or not HAS_PYWIN32 or not hwnd or hwnd <= 0:
            return None
        hwnd_dc = None
        mfc_dc = None
        save_dc = None
        bitmap = None
        try:
            if not win32gui.IsWindow(hwnd):
                return None
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            w, h = right - left, bottom - top
            if w <= 0 or h <= 0:
                return None

            hwnd_dc = win32gui.GetWindowDC(hwnd)
            mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
            save_dc = mfc_dc.CreateCompatibleDC()
            bitmap = win32ui.CreateBitmap()
            bitmap.CreateCompatibleBitmap(mfc_dc, w, h)
            save_dc.SelectObject(bitmap)

            # PW_RENDERFULLCONTENT = 0x00000002
            ok = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
            if not ok:
                return None

            bmp_info = bitmap.GetInfo()
            bmp_bits = bitmap.GetBitmapBits(True)
            img = Image.frombuffer(
                "RGB",
                (bmp_info["bmWidth"], bmp_info["bmHeight"]),
                bmp_bits,
                "raw",
                "BGRX",
                0,
                1,
            )
            stat = ImageStat.Stat(img)
            if max(stat.stddev) < 1.0:
                # Flat/blank buffer (common for hardware-accelerated overlays)
                return None
            return img
        except Exception as exc:
            logger.debug(f"PrintWindow capture unavailable for HWND {hwnd}: {exc}")
            return None
        finally:
            try:
                if bitmap is not None:
                    win32gui.DeleteObject(bitmap.GetHandle())
            except Exception:
                pass
            try:
                if save_dc is not None:
                    save_dc.DeleteDC()
            except Exception:
                pass
            try:
                if mfc_dc is not None:
                    mfc_dc.DeleteDC()
            except Exception:
                pass
            try:
                if hwnd_dc is not None:
                    win32gui.ReleaseDC(hwnd, hwnd_dc)
            except Exception:
                pass

    @staticmethod
    def frame_target_commands(
        bbox: Tuple[float, float, float, float, float, float],
        angle_deg: float = 45.0,
        elevation_deg: float = 25.0,
        distance_scale: float = 1.6,
    ) -> List[str]:
        """
        Computes `CAMERA MOVETO` + `VIEWPORT REDRAW` commands orbiting a target
        bounding box so multimodal agents always frame their intended subject.
        """
        cx = (bbox[0] + bbox[3]) * 0.5
        cy = (bbox[1] + bbox[4]) * 0.5
        cz = (bbox[2] + bbox[5]) * 0.5
        dx = max(bbox[3] - bbox[0], 64.0)
        dy = max(bbox[4] - bbox[1], 64.0)
        dz = max(bbox[5] - bbox[2], 64.0)
        radius = math.sqrt(dx * dx + dy * dy + dz * dz) * 0.5
        dist = max(radius * distance_scale, 256.0)

        az_rad = math.radians(angle_deg)
        el_rad = math.radians(elevation_deg)
        horiz = dist * math.cos(el_rad)
        cam_x = cx - horiz * math.cos(az_rad)
        cam_y = cy - horiz * math.sin(az_rad)
        cam_z = cz + dist * math.sin(el_rad)

        # Unreal Rotator: 65536 units = 360 degrees
        yaw_deg = math.degrees(math.atan2(cy - cam_y, cx - cam_x))
        pitch_deg = -math.degrees(math.atan2(cam_z - cz, max(horiz, 1e-6)))
        yaw_uu = int(round((yaw_deg / 360.0) * 65536.0))
        pitch_uu = int(round((pitch_deg / 360.0) * 65536.0))

        return [
            f"CAMERA MOVETO X={cam_x:.1f} Y={cam_y:.1f} Z={cam_z:.1f} PITCH={pitch_uu} YAW={yaw_uu} ROLL=0",
            "VIEWPORT REDRAW",
        ]

    @staticmethod
    def _sample_rgb_pixels(image: "Image.Image", max_dim: int = 256) -> Tuple[List[Tuple[int, int, int]], int, int]:
        rgb = image.convert("RGB")
        w, h = rgb.size
        if max(w, h) > max_dim and min(w, h) > 0:
            scale = max_dim / float(max(w, h))
            rgb = rgb.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BILINEAR)
        pixels = list(rgb.get_flattened_data() if hasattr(rgb, "get_flattened_data") else rgb.getdata())
        return pixels, rgb.size[0], rgb.size[1]

    def analyze_lighting_and_hom(self, image: Optional["Image.Image"]) -> Dict[str, Any]:
        """
        Deterministic visual analyzer evaluating lighting contrast ratios and
        suspected BSP Hall-of-Mirrors (HOM) / missing-texture anomalies.
        """
        if image is None:
            return {"ok": False, "hom_suspected": False, "lighting_grade": "unavailable", "findings": ["no_image"], "metrics": {}}

        pixels, w, h = self._sample_rgb_pixels(image)
        if not pixels:
            return {"ok": False, "hom_suspected": False, "lighting_grade": "empty", "findings": ["empty_image"], "metrics": {}}

        raw_lumas = [int(round(0.299 * r + 0.587 * g + 0.114 * b)) for (r, g, b) in pixels]
        sorted_lumas = sorted(raw_lumas)
        n = len(sorted_lumas)
        mean_luma = sum(sorted_lumas) / n
        p10 = sorted_lumas[min(n - 1, max(0, int(0.10 * n)))]
        p90 = sorted_lumas[min(n - 1, max(0, int(0.90 * n)))]
        contrast_ratio = (p90 + 1.0) / (p10 + 1.0)
        dark_ratio = sum(1 for v in sorted_lumas if v < 12) / n
        overexposed_ratio = sum(1 for v in sorted_lumas if v > 245) / n
        magenta_hom_ratio = sum(1 for r, g, b in pixels if r > 195 and b > 195 and g < 60) / n

        findings: List[str] = []
        hom_suspected = False
        if magenta_hom_ratio >= 0.08:
            hom_suspected = True
            findings.append("suspected_hom_or_missing_texture_magenta")

        # Check flat void strip tearing on image borders using spatial raw_lumas
        border_indices = set()
        for x in range(w):
            border_indices.add(x)
            border_indices.add((h - 1) * w + x)
        for y in range(h):
            border_indices.add(y * w)
            border_indices.add(y * w + (w - 1))
        border_dark = sum(1 for idx in border_indices if raw_lumas[idx] < 6) / max(len(border_indices), 1)
        if border_dark > 0.92 and dark_ratio < 0.70 and mean_luma > 35:
            hom_suspected = True
            findings.append("suspected_void_border_tearing")

        if dark_ratio >= 0.85 or mean_luma < 18.0:
            lighting_grade = "too_dark"
            findings.append("lighting_too_dark")
        elif overexposed_ratio >= 0.65 or mean_luma > 235.0:
            lighting_grade = "overexposed"
            findings.append("lighting_overexposed")
        elif contrast_ratio < 1.35 and (p90 - p10) < 20:
            lighting_grade = "low_contrast"
            findings.append("lighting_low_contrast")
        else:
            lighting_grade = "optimal"

        ok = not hom_suspected and lighting_grade == "optimal"
        return {
            "ok": ok,
            "hom_suspected": hom_suspected,
            "lighting_grade": lighting_grade,
            "findings": findings,
            "metrics": {
                "mean_luma": round(mean_luma, 2),
                "p10_luma": p10,
                "p90_luma": p90,
                "contrast_ratio": round(contrast_ratio, 3),
                "dark_ratio": round(dark_ratio, 4),
                "overexposed_ratio": round(overexposed_ratio, 4),
                "magenta_hom_ratio": round(magenta_hom_ratio, 4),
            },
        }

    def verify_skybox_screenshot(self, image: Optional["Image.Image"]) -> Dict[str, Any]:
        """
        Verifies skybox screenshot content in the upper third of the viewport:
        rejects flat black void, opaque red upper failure, or zero-variance solid fills.
        """
        if image is None:
            return {"ok": False, "findings": ["no_image"], "metrics": {}}
        base = self.analyze_viewport_quality(image)
        if not base.get("ok"):
            return {
                "ok": False,
                "findings": base.get("findings") or [base.get("reason", "viewport_quality_failed")],
                "metrics": base,
            }
        pixels, w, h = self._sample_rgb_pixels(image)
        upper = pixels[: max(w * max(h // 3, 1), 1)]
        upper_n = max(len(upper), 1)
        dark_ratio = sum(1 for r, g, b in upper if r < 18 and g < 18 and b < 18) / upper_n
        mean_r = sum(p[0] for p in upper) / upper_n
        mean_g = sum(p[1] for p in upper) / upper_n
        mean_b = sum(p[2] for p in upper) / upper_n
        var = sum(((p[0] - mean_r) ** 2 + (p[1] - mean_g) ** 2 + (p[2] - mean_b) ** 2) / 3.0 for p in upper) / upper_n
        stddev = math.sqrt(var)

        findings: List[str] = []
        if dark_ratio >= 0.95:
            findings.append("skybox_upper_black_void")
        if stddev < 1.5:
            findings.append("skybox_flat_solid_fill")

        return {
            "ok": len(findings) == 0,
            "findings": findings,
            "metrics": {
                "upper_dark_ratio": round(dark_ratio, 4),
                "upper_red_ratio": base.get("upper_red_ratio", 0.0),
                "upper_stddev": round(stddev, 3),
            },
        }

