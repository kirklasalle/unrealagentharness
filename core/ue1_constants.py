"""
Canonical UE1 / UT99 constants, EPolyFlags bitmasks (verified against UnObjBas.h),
and shared command/path sanitization policy helpers.
"""

from __future__ import annotations

import re
from enum import IntFlag
from pathlib import Path
from typing import Iterable, List, Optional, Tuple


class EPolyFlags(IntFlag):
    """Canonical Unreal Engine 1 EPolyFlags bitmask values (UnObjBas.h)."""

    PF_INVISIBLE = 0x00000001       # 1
    PF_MASKED = 0x00000002          # 2
    PF_TRANSLUCENT = 0x00000004     # 4
    PF_NOT_SOLID = 0x00000008       # 8
    PF_ENVIRONMENT = 0x00000010     # 16
    PF_SEMISOLID = 0x00000020       # 32
    PF_MODULATED = 0x00000040       # 64
    PF_FAKE_BACKDROP = 0x00000080   # 128
    PF_TWO_SIDED = 0x00000100       # 256
    PF_UNLIT = 0x00400000           # 4194304
    PF_PORTAL = 0x04000000          # 67108864
    PF_MIRRORED = 0x08000000        # 134217728


SKY_BACKDROP_FLAGS: int = int(EPolyFlags.PF_FAKE_BACKDROP | EPolyFlags.PF_UNLIT)  # 4194432
ZONE_PORTAL_FLAGS: int = int(
    EPolyFlags.PF_PORTAL | EPolyFlags.PF_NOT_SOLID | EPolyFlags.PF_INVISIBLE
)  # 67108873
WATER_PORTAL_FLAGS: int = int(
    EPolyFlags.PF_PORTAL | EPolyFlags.PF_NOT_SOLID | EPolyFlags.PF_TRANSLUCENT
)  # 67108876
GODRAY_SHEET_FLAGS: int = int(EPolyFlags.PF_TRANSLUCENT | EPolyFlags.PF_NOT_SOLID)  # 12


DESTRUCTIVE_CMD_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"^\s*MAP\s+NEW\b", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*MAP\s+SAVE\b", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*ACTOR\s+DELETE\b", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*DELETE\b", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*OBJ\s+GARBAGE\b", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*EXEC\b", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*(?:QUIT|EXIT)\b", re.IGNORECASE | re.MULTILINE),
)


def find_destructive_command(commands: Iterable[str]) -> Optional[str]:
    """Returns the first command string matching a destructive pattern, or None."""
    for raw_cmd in commands or ():
        cmd = str(raw_cmd or "")
        for pat in DESTRUCTIVE_CMD_PATTERNS:
            if pat.search(cmd):
                return cmd
    return None


def sanitize_filename_stem(raw: Optional[str], default: str = "item") -> str:
    """
    Sanitizes a user- or agent-supplied stem so it cannot introduce path separators,
    drive letters, parent traversals (`..`), or unsafe control characters.
    """
    text = str(raw or "").strip()
    if not text:
        return default
    if any(sep in text for sep in ("/", "\\", ":", "\x00")) or ".." in text:
        raise ValueError(f"Unsafe path characters in identifier '{text}'")
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("._-")
    if not cleaned:
        raise ValueError(f"Invalid identifier '{text}'")
    return cleaned


class PathSandbox:
    """Confines filesystem read/write paths to explicitly configured allowed directories."""

    def __init__(self, roots: Optional[List[Path]] = None) -> None:
        self.roots: List[Path] = []
        for r in (roots or []):
            resolved = Path(r).resolve(strict=False)
            if resolved not in self.roots:
                self.roots.append(resolved)

    @property
    def enabled(self) -> bool:
        return bool(self.roots)

    def check_path(self, raw_path: str) -> Path:
        if not raw_path or not str(raw_path).strip():
            raise PermissionError("Empty path is not allowed.")
        candidate = Path(raw_path)
        if not candidate.is_absolute() and self.roots:
            candidate = self.roots[0] / candidate
        resolved = candidate.resolve(strict=False)
        if not self.roots:
            return resolved
        for root in self.roots:
            if resolved == root or root in resolved.parents:
                return resolved
        raise PermissionError(f"Path '{resolved}' is outside configured --root sandbox.")
