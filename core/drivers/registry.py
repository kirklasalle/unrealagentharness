"""
Driver Registry selecting the appropriate BaseEngineDriver for any UAH engine profile.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from .base import BaseEngineDriver
from .ue1_native_bridge import UE1NativeBridgeDriver
from .ue1_win32 import UE1Win32Driver, UE2Win32Driver
from .ue5_mcp import UE5MCPDriver


class DriverRegistry:
    """Factory resolving engine profiles to concrete automation drivers."""

    @staticmethod
    def create_driver(profile: Dict[str, Any], controller: Any = None) -> BaseEngineDriver:
        generation = str(profile.get("generation", "UE1")).upper()

        if generation == "UE5":
            return UE5MCPDriver(profile=profile)

        if generation in ("UE2", "UE2.0", "UE2.5"):
            return UE2Win32Driver(controller=controller, profile=profile)

        win32_driver = UE1Win32Driver(controller=controller, profile=profile)
        sys_dir = Path(profile.get("system_dir", str(getattr(controller, "system_dir", "."))))
        native = UE1NativeBridgeDriver(system_dir=sys_dir, fallback_driver=win32_driver)
        if native.read_handshake() is not None and native.ping():
            return native
        return win32_driver
