"""
Win32 Automation Drivers for Unreal Engine 1 (UT99/UTron) and Unreal Engine 2/2.5 (UT2003/UT2004).
Delegates directly to UAH's battle-tested `EngineController`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .base import BaseEngineDriver


class UE1Win32Driver(BaseEngineDriver):
    """Driver for UE1 / OldUnreal 469e (`UnrealEd.exe`, `UTronEditor.exe`)."""

    driver_id = "ue1_win32"
    generation = "UE1"

    def __init__(self, controller: Any, profile: Optional[Dict[str, Any]] = None) -> None:
        self.controller = controller
        self.profile = profile or {}

    def is_connected(self) -> bool:
        return bool(self.controller.is_connected())

    def status(self) -> Dict[str, Any]:
        hwnd, edit_hwnd, pid = self.controller.find_unrealed_window()
        return {
            "driver": self.driver_id,
            "generation": self.generation,
            "connected": hwnd is not None,
            "hwnd": hwnd,
            "edit_hwnd": edit_hwnd,
            "pid": pid,
            "system_dir": str(self.controller.system_dir),
            "capabilities": self.capabilities(),
        }

    def capabilities(self) -> Dict[str, bool]:
        return {
            "csg_t3d": True,
            "transactions": True,
            "live_map_export": True,
            "obj_brush_import": True,
            "viewport_capture": True,
            "playtest_launch": True,
        }

    def execute_command(self, cmd: str) -> Dict[str, Any]:
        return self.controller.execute_command(cmd)

    def execute_batch(self, commands: List[str]) -> List[Dict[str, Any]]:
        return self.controller.execute_batch(commands)

    def inspect_scene(self, **kwargs: Any) -> Dict[str, Any]:
        return self.controller.inspect_live_scene(**kwargs)

    def capture_viewport(self, **kwargs: Any) -> Optional[bytes]:
        return self.controller.capture_viewport_image()

    def tx_begin(self, label: str = "UAH") -> Dict[str, Any]:
        return self.controller.tx_begin(label)

    def tx_end(self) -> Dict[str, Any]:
        return self.controller.tx_end()

    def tx_undo(self) -> Dict[str, Any]:
        return self.controller.tx_undo()

    def tx_redo(self) -> Dict[str, Any]:
        return self.controller.tx_redo()


class UE2Win32Driver(UE1Win32Driver):
    """Driver for UE2.0 / UE2.5 (`UT2003`, `UT2004`)."""

    driver_id = "ue2_win32"
    generation = "UE2.5"

    def capabilities(self) -> Dict[str, bool]:
        caps = super().capabilities()
        caps["static_meshes"] = True
        caps["onslaught_vehicles"] = True
        return caps
