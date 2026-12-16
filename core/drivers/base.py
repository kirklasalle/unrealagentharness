"""
Abstract Base Driver interface for multi-generational Unreal Engine automation.
Unifies UE1 (Win32 / Native Bridge), UE2/UE2.5 (Win32), and UE5 (HTTP MCP / Remote Control).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseEngineDriver(ABC):
    """Common interface implemented by all Unreal Engine drivers."""

    driver_id: str = "base"
    generation: str = "UE1"

    @abstractmethod
    def is_connected(self) -> bool:
        """Returns True if the target editor/runtime endpoint is reachable."""

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        """Returns driver connection status and metadata."""

    @abstractmethod
    def capabilities(self) -> Dict[str, bool]:
        """Returns declared capability flags for the active driver."""

    @abstractmethod
    def execute_command(self, cmd: str) -> Dict[str, Any]:
        """Executes a single engine command or RPC call."""

    def execute_batch(self, commands: List[str]) -> List[Dict[str, Any]]:
        """Executes a list of engine commands sequentially."""
        return [self.execute_command(c) for c in commands if str(c).strip()]

    @abstractmethod
    def inspect_scene(self, **kwargs: Any) -> Dict[str, Any]:
        """Returns structured scene graph summary from the target engine."""

    @abstractmethod
    def capture_viewport(self, **kwargs: Any) -> Optional[bytes]:
        """Captures an editor viewport PNG as raw bytes if available."""

    def tx_begin(self, label: str = "UAH") -> Dict[str, Any]:
        return {"success": False, "error": "Transactions not supported by driver."}

    def tx_end(self) -> Dict[str, Any]:
        return {"success": False, "error": "Transactions not supported by driver."}

    def tx_undo(self) -> Dict[str, Any]:
        return {"success": False, "error": "Undo not supported by driver."}

    def tx_redo(self) -> Dict[str, Any]:
        return {"success": False, "error": "Redo not supported by driver."}
