"""
Configuration Manager for Standalone Multi-Engine Agent Harness.
Manages dynamic engine switching (UT99 UTron, UT99 GOTY, UT2003, UT2004),
LLM provider profiles, and personalities with full disk persistence.
"""

import datetime
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .logger import get_logger

logger = get_logger("ConfigManager", "config_mgr.log")


class ConfigManager:
    """Manages multi-engine targets, LLM profiles, personalities, and system configuration."""

    _UTRON_EXCLUSIVE_PACKAGES: Set[str] = {
        "utron",
        "utronmedia",
        "utronmenu",
        "utronbrowser",
        "utronpackage",
        "utrondeco",
        "utronrecovery",
    }

    _MOD_INDICATOR_SPECS: Dict[str, List[str]] = {
        "ut99_utron": [
            "UTronProject/System/UTron.u",
            "UTronProject/System/UTronMenu.u",
            "UTronProject/System/UTronBrowser.u",
            "System/UTronMedia.u",
            "System/UTronEditor.ini",
        ],
        "ut99_chaosut": [
            "System/ChaosUT.u",
            "System/ChaosGames.u",
        ],
        "ut99_tacticalops": [
            "System/TacticalOps.exe",
            "System/s_SWAT.u",
            "System/TOModels.u",
        ],
        "ut2004_utron2004": [
            "UTron2004",
            "System/UTron2004.u",
        ],
    }

    _PROVIDER_ENV_VARS: Dict[str, Tuple[str, ...]] = {
        "google": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        "openai": ("OPENAI_API_KEY",),
        "anthropic": ("ANTHROPIC_API_KEY",),
        "openrouter": ("OPENROUTER_API_KEY",),
        "groq": ("GROQ_API_KEY",),
        "deepseek": ("DEEPSEEK_API_KEY",),
        "mistral": ("MISTRAL_API_KEY",),
        "xai": ("XAI_API_KEY",),
        "together": ("TOGETHER_API_KEY",),
        "fireworks": ("FIREWORKS_API_KEY",),
    }

    def __init__(self, config_dir: Optional[str] = None):
        if config_dir:
            self.config_dir = Path(config_dir)
        else:
            self.config_dir = Path(__file__).resolve().parent.parent / "config"

        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.engine_file = self.config_dir / "engine_profiles.json"
        self.llm_file = self.config_dir / "llm_profiles.json"
        self.personality_file = self.config_dir / "personality_profiles.json"

        self.engine_data: Dict[str, Any] = self._load_json(self.engine_file)
        self.engine_toml_overlays: Dict[str, Dict[str, Any]] = {}
        self._toml_only_ids: Set[str] = set()
        self._load_toml_engine_overlays()
        self.llm_data: Dict[str, Any] = self._load_json(self.llm_file)
        self.personality_data: Dict[str, Any] = self._load_json(self.personality_file)

        logger.info(f"ConfigManager loaded. Active Engine: '{self.get_active_engine_id()}'")

    def _load_toml_engine_overlays(self) -> None:
        """Discovers optional `config/engines/*.toml` overlays without dirtying persisted `engine_profiles.json`."""
        engines_dir = self.config_dir / "engines"
        if not engines_dir.is_dir():
            return
        try:
            import tomllib  # Python 3.11+
        except ImportError:
            return
        profiles = self.engine_data.setdefault("profiles", {})
        for toml_path in sorted(engines_dir.glob("*.toml")):
            try:
                raw = tomllib.loads(toml_path.read_text(encoding="utf-8", errors="replace"))
                eng = raw.get("engine") if isinstance(raw.get("engine"), dict) else {}
                paths = raw.get("paths") if isinstance(raw.get("paths"), dict) else {}
                raw_id = str(raw.get("id") or eng.get("id") or toml_path.stem).strip()
                if not raw_id:
                    continue
                target_id = "ue5" if (raw_id == "ue5_editor" and "ue5" in profiles) else raw_id

                root_dir = str(raw.get("root_dir") or paths.get("default_root") or "")
                subpath = str(paths.get("system_subpath") or "System")
                system_dir = str(raw.get("system_dir") or (str(Path(root_dir) / subpath) if root_dir else ""))
                normalized: Dict[str, Any] = {
                    "id": target_id,
                    "name": str(raw.get("name") or eng.get("name") or target_id),
                    "generation": str(raw.get("generation") or eng.get("generation") or "UE1"),
                    "category": str(raw.get("category") or eng.get("category") or "Custom Environment"),
                    "icon": str(raw.get("icon") or eng.get("icon") or ""),
                    "root_dir": root_dir,
                    "system_dir": system_dir,
                    "editor_exe": str(raw.get("editor_exe") or paths.get("editor_exe") or "UnrealEd.exe"),
                    "game_exe": str(raw.get("game_exe") or paths.get("game_exe") or ""),
                    "game_args": str(raw.get("game_args") or paths.get("game_args") or ""),
                }
                if isinstance(raw.get("process"), dict):
                    normalized["process"] = raw["process"]
                if isinstance(raw.get("signatures"), dict):
                    normalized["signatures"] = raw["signatures"]
                if isinstance(raw.get("geometry"), dict):
                    normalized["geometry"] = raw["geometry"]

                self.engine_toml_overlays[target_id] = normalized
                if target_id not in profiles:
                    profiles[target_id] = normalized
                    self._toml_only_ids.add(target_id)
            except Exception as e:
                logger.warning(f"Skipping invalid TOML engine overlay '{toml_path.name}': {e}")

    def _load_json(self, path: Path) -> Dict[str, Any]:
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading {path}: {e}")
        return {}

    def _save_json(self, path: Path, data: Dict[str, Any]) -> bool:
        tmp_path: Optional[Path] = None
        try:
            payload = data
            if path == self.engine_file and self._toml_only_ids:
                payload = dict(data)
                payload["profiles"] = {
                    k: v for k, v in data.get("profiles", {}).items() if k not in self._toml_only_ids
                }
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}_", suffix=".tmp", dir=str(path.parent))
            tmp_path = Path(tmp_name)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
            return True
        except Exception as e:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            logger.error(f"Error saving {path}: {e}")
            return False

    # -------------------------------------------------------------------------
    # ENGINE PROFILE ACCESSORS & PERSISTENT INITIALIZATION
    # -------------------------------------------------------------------------
    def get_active_engine_id(self) -> str:
        return self.engine_data.get("active_engine", "ut99_goty")

    def set_active_engine_id(self, engine_id: str) -> bool:
        if engine_id in self.engine_data.get("profiles", {}):
            self.engine_data["active_engine"] = engine_id
            self._save_json(self.engine_file, self.engine_data)
            logger.info(f"Active Engine Profile switched to: '{engine_id}' and saved to disk.")
            return True
        logger.warning(f"Engine profile '{engine_id}' not found.")
        return False

    def is_engine_initialized(self, engine_id: Optional[str] = None) -> bool:
        """Checks whether the specified engine profile has completed initialization."""
        eid = engine_id or self.get_active_engine_id()
        prof = self.engine_data.get("profiles", {}).get(eid, {})
        status = prof.get("status", {})
        return bool(status.get("initialized", False))

    def get_engine_status(self, engine_id: Optional[str] = None) -> Dict[str, Any]:
        """Returns the persisted verification status of an engine profile."""
        eid = engine_id or self.get_active_engine_id()
        prof = self.engine_data.get("profiles", {}).get(eid, {})
        return prof.get("status", {
            "initialized": False,
            "verified": False,
            "summary": "Not initialized",
        })

    def verify_and_initialize_engine(
        self,
        engine_id: Optional[str] = None,
        force_recheck: bool = False,
    ) -> Dict[str, Any]:
        """
        Verifies filesystem paths, executables, and package signatures for an engine profile.
        Persists the initialization state and verified metadata directly to engine_profiles.json.
        Only performs the filesystem scan once unless force_recheck is True.
        """
        eid = engine_id or self.get_active_engine_id()
        if eid not in self.engine_data.get("profiles", {}):
            return {"initialized": False, "verified": False, "error": f"Engine profile '{eid}' not found."}

        prof = self.engine_data["profiles"][eid]
        curr_status = prof.get("status", {})

        ini_audit = self.audit_and_sync_ini_edit_packages(eid, auto_repair=True)
        supported_mods = ini_audit.get("supported_mods", {})

        # If already initialized and not forced, return cached persistent status with fresh preflight
        if curr_status.get("initialized") and not force_recheck:
            logger.debug(f"Engine '{eid}' is already verified and initialized (using persistent state).")
            cached = dict(curr_status)
            cached["ini_audit"] = ini_audit
            cached["supported_mods"] = supported_mods
            return cached

        logger.info(f"Checking and initializing engine profile '{eid}' ({prof.get('name')})...")
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        root_dir = Path(prof.get("root_dir", ""))
        system_dir = Path(prof.get("system_dir", ""))
        editor_exe_name = prof.get("editor_exe", "UnrealEd.exe")
        game_exe_name = prof.get("game_exe", "")

        root_exists = root_dir.exists()
        sys_exists = system_dir.exists()
        editor_exe_path = system_dir / editor_exe_name if sys_exists else None
        editor_exists = editor_exe_path.exists() if editor_exe_path else False

        game_exe_path = system_dir / game_exe_name if (sys_exists and game_exe_name) else None
        game_exists = game_exe_path.exists() if game_exe_path else False

        is_verified = sys_exists and editor_exists

        if is_verified:
            summary = f"Verified: {editor_exe_name} ready in {system_dir}"
        elif sys_exists and not editor_exists:
            summary = f"Warning: System dir exists but {editor_exe_name} was not found"
        else:
            summary = f"Not Found: System dir {system_dir} does not exist"

        status_data = {
            "initialized": True,
            "verified": is_verified,
            "root_exists": root_exists,
            "system_dir_exists": sys_exists,
            "editor_exe_exists": editor_exists,
            "game_exe_exists": game_exists,
            "last_checked": now_str,
            "summary": summary,
            "ini_audit": ini_audit,
            "supported_mods": supported_mods,
        }

        # Store in profile and save to config/engine_profiles.json
        self.engine_data["profiles"][eid]["status"] = status_data
        self.engine_data["active_engine"] = eid
        self._save_json(self.engine_file, self.engine_data)

        logger.info(f"Engine '{eid}' initialized -> Verified: {is_verified} ({summary})")
        return status_data

    # -------------------------------------------------------------------------
    # SUPPORTED MODS INVENTORY & EDITOR INI PREFLIGHT SANITIZER
    # -------------------------------------------------------------------------
    def check_supported_mods_status(
        self, active_engine_id: Optional[str] = None
    ) -> Dict[str, Dict[str, Any]]:
        """Inspects registered game mods on disk without activating inactive mods."""
        active_id = active_engine_id or self.get_active_engine_id()
        mods = self.get_game_mods()
        results: Dict[str, Dict[str, Any]] = {}

        for mod_id, prof in mods.items():
            root_str = prof.get("root_dir", "")
            sys_str = prof.get("system_dir", "")
            root_dir = Path(root_str) if root_str else None
            system_dir = Path(sys_str) if sys_str else None

            found_packages: List[str] = []
            indicators = self._MOD_INDICATOR_SPECS.get(mod_id, [])
            if root_dir and root_dir.exists():
                for rel in indicators:
                    if (root_dir / rel).exists():
                        found_packages.append(rel)

            # Fallback check against signature_classes package prefixes in system_dir
            if not found_packages and system_dir and system_dir.exists():
                checked_stems: Set[str] = set()
                for cls_ref in (prof.get("signature_classes") or {}).values():
                    if "." in str(cls_ref):
                        stem = str(cls_ref).split(".", 1)[0]
                        if stem.lower() in {"engine", "botpack", "xweapons", "xgame", "xpickups", "onslaught"}:
                            continue
                        if stem.lower() not in checked_stems and (system_dir / f"{stem}.u").is_file():
                            checked_stems.add(stem.lower())
                            found_packages.append(f"System/{stem}.u")

            installed = bool(found_packages)
            is_active = mod_id == active_id
            state = "ACTIVE" if is_active else ("READY (STANDBY)" if installed else "NOT INSTALLED")
            results[mod_id] = {
                "id": mod_id,
                "name": prof.get("name", mod_id),
                "installed": installed,
                "active": is_active,
                "state": state,
                "found_packages": found_packages,
            }

        return results

    @staticmethod
    def _resolve_editor_ini_path(profile: Dict[str, Any], engine_id: str) -> Optional[Path]:
        """Resolves the target editor INI file from profile args and generation."""
        sys_str = profile.get("system_dir", "")
        if not sys_str:
            return None
        system_dir = Path(sys_str)
        editor_args = str(profile.get("editor_args", ""))
        match = re.search(r"(?:^|\s)INI=([^\s]+)", editor_args, re.IGNORECASE)
        if match:
            ini_name = match.group(1).strip('"').strip("'")
        elif engine_id.startswith("ut99"):
            ini_name = "UnrealTournament.ini"
        elif engine_id.startswith("ut2004"):
            ini_name = "UT2004.ini"
        elif engine_id == "ut2003":
            ini_name = "UT2003.ini"
        else:
            ini_name = "UnrealTournament.ini"
        return system_dir / ini_name

    @staticmethod
    def _collect_u_package_stems(
        root_dir: Path, system_dir: Path, include_mod_system: bool = False
    ) -> Set[str]:
        """Returns lowercase `.u` code package stems visible to the active profile."""
        stems: Set[str] = set()
        if system_dir.is_dir():
            stems.update(p.stem.lower() for p in system_dir.glob("*.u"))
        if include_mod_system and root_dir.is_dir():
            mod_sys = root_dir / "UTronProject" / "System"
            if mod_sys.is_dir():
                stems.update(p.stem.lower() for p in mod_sys.glob("*.u"))
        return stems

    @staticmethod
    def _read_ini_lines_preserving_encoding(ini_path: Path):
        """Reads an Unreal INI file preserving encoding and line ending style."""
        raw_bytes = ini_path.read_bytes()
        try:
            text = raw_bytes.decode("utf-8")
            encoding = "utf-8"
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1")
            encoding = "latin-1"
        newline = "\r\n" if "\r\n" in text else "\n"
        had_trailing_nl = text.endswith(("\n", "\r"))
        return text.splitlines(), encoding, newline, had_trailing_nl

    def _sanitize_user_ini_default_player(
        self,
        system_dir: Path,
        is_base_engine: bool,
        auto_repair: bool,
    ) -> Dict[str, Any]:
        """Resets inactive UTron player/voice defaults in User.ini for base UT99 runs."""
        result: Dict[str, Any] = {
            "user_ini_file": "",
            "user_ini_modified": False,
            "sanitized_user_player": False,
        }
        if not is_base_engine:
            return result

        user_ini_path = system_dir / "User.ini"
        if not user_ini_path.is_file():
            return result
        result["user_ini_file"] = str(user_ini_path)

        lines, encoding, newline, had_trailing_nl = self._read_ini_lines_preserving_encoding(user_ini_path)
        current_section = ""
        section_start = -1
        section_end = len(lines)
        has_utron_player = False

        for idx, line in enumerate(lines):
            sec_match = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
            if sec_match:
                if current_section == "defaultplayer" and section_start >= 0:
                    section_end = idx
                    break
                current_section = sec_match.group(1).strip().lower()
                if current_section == "defaultplayer":
                    section_start = idx
                continue
            if current_section == "defaultplayer":
                kv_match = re.match(r"^\s*(Class|Voice|skin|Face)\s*=\s*(.+)$", line, re.IGNORECASE)
                if kv_match and "utron" in kv_match.group(2).lower():
                    has_utron_player = True

        if section_start < 0 or not has_utron_player:
            return result

        result["sanitized_user_player"] = True
        defaults = {
            "class": ("Class", "Botpack.TMale2"),
            "team": ("team", "255"),
            "skin": ("skin", "SoldierSkins.blkt"),
            "face": ("Face", "SoldierSkins.Othello"),
            "voice": ("Voice", "Botpack.VoiceMaleTwo"),
        }
        seen_keys: Set[str] = set()
        updated_lines = list(lines)

        for idx in range(section_start + 1, section_end):
            kv_match = re.match(r"^(\s*)(Class|team|skin|Face|Voice)\s*=.*$", updated_lines[idx], re.IGNORECASE)
            if not kv_match:
                continue
            indent, orig_key = kv_match.groups()
            key_low = orig_key.lower()
            seen_keys.add(key_low)
            _, val = defaults[key_low]
            updated_lines[idx] = f"{indent}{orig_key}={val}"

        insert_pos = section_end
        while insert_pos > section_start + 1 and not updated_lines[insert_pos - 1].strip():
            insert_pos -= 1
        missing_lines = [
            f"{orig_key}={val}"
            for key_low, (orig_key, val) in defaults.items()
            if key_low not in seen_keys
        ]
        if missing_lines:
            updated_lines = updated_lines[:insert_pos] + missing_lines + updated_lines[insert_pos:]

        if updated_lines != lines and auto_repair:
            backup_path = user_ini_path.with_name(user_ini_path.name + ".uah_bak")
            if not backup_path.exists():
                shutil.copy2(user_ini_path, backup_path)
                logger.info(f"Created INI safety backup: {backup_path}")
            rendered = newline.join(updated_lines) + (newline if had_trailing_nl else "")
            user_ini_path.write_bytes(rendered.encode(encoding))
            result["user_ini_modified"] = True
            logger.info(f"Sanitized [DefaultPlayer] in {user_ini_path.name} to Botpack.TMale2 defaults.")

        return result

    def audit_and_sync_ini_edit_packages(
        self,
        engine_id: Optional[str] = None,
        auto_repair: bool = True,
    ) -> Dict[str, Any]:
        """Audits `[Editor.EditorEngine]` EditPackages, `[Engine.GameEngine]` ServerPackages,
        `[Core.System]` Paths ordering, and `User.ini` `[DefaultPlayer]` defaults.

        When a Base Game Engine (such as ``ut99_goty``) runs, inactive mod
        ``EditPackages=UTron*``, ``ServerPackages=UTron*``, and missing ``.u``
        packages are commented out, ``Paths=*.u`` entries in ``[Core.System]``
        are ordered ahead of ``Paths=*.utx``, and ``User.ini`` ``[DefaultPlayer]``
        UTron player/voice overrides are restored to ``Botpack.TMale2``.
        """
        eid = engine_id or self.get_active_engine_id()
        supported_mods = self.check_supported_mods_status(eid)
        prof = self.engine_data.get("profiles", {}).get(eid, {})
        ini_path = self._resolve_editor_ini_path(prof, eid)

        report: Dict[str, Any] = {
            "engine_id": eid,
            "ini_file": str(ini_path) if ini_path else "",
            "modified": False,
            "isolated_mod_packages": [],
            "isolated_server_packages": [],
            "missing_packages": [],
            "paths_reordered": False,
            "user_ini_file": "",
            "user_ini_modified": False,
            "sanitized_user_player": False,
            "supported_mods": supported_mods,
        }

        if not ini_path or not ini_path.is_file():
            return report

        root_dir = Path(prof.get("root_dir", "")) if prof.get("root_dir") else ini_path.parent.parent
        system_dir = ini_path.parent
        is_utron_profile = eid == "ut99_utron"
        is_base_engine = prof.get("category", "Base Game Engine") == "Base Game Engine"
        available_stems = self._collect_u_package_stems(
            root_dir, system_dir, include_mod_system=is_utron_profile
        )

        lines, encoding, newline, had_trailing_nl = self._read_ini_lines_preserving_encoding(ini_path)
        updated_lines = list(lines)

        current_section = ""
        core_path_indices: List[int] = []

        for idx, line in enumerate(updated_lines):
            sec_match = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
            if sec_match:
                current_section = sec_match.group(1).strip().lower()
                continue

            if current_section == "core.system":
                if re.match(r"^\s*Paths\s*=", line, re.IGNORECASE):
                    core_path_indices.append(idx)
            elif current_section == "engine.gameengine":
                sp_match = re.match(r"^(\s*)ServerPackages\s*=\s*([^\s;#]+)(.*)$", line, re.IGNORECASE)
                if not sp_match:
                    continue
                indent, pkg_name, trailing = sp_match.groups()
                if is_base_engine and pkg_name.lower() in self._UTRON_EXCLUSIVE_PACKAGES:
                    report["isolated_server_packages"].append(pkg_name)
                    if auto_repair:
                        updated_lines[idx] = f"{indent};ServerPackages={pkg_name}{trailing}"
            elif current_section == "editor.editorengine":
                ep_match = re.match(r"^(\s*)EditPackages\s*=\s*([^\s;#]+)(.*)$", line, re.IGNORECASE)
                if not ep_match:
                    continue
                indent, pkg_name, trailing = ep_match.groups()
                pkg_low = pkg_name.lower()

                should_isolate_mod = is_base_engine and pkg_low in self._UTRON_EXCLUSIVE_PACKAGES
                is_missing_pkg = bool(available_stems) and (pkg_low not in available_stems)

                if should_isolate_mod:
                    report["isolated_mod_packages"].append(pkg_name)
                    if auto_repair:
                        updated_lines[idx] = f"{indent};EditPackages={pkg_name}{trailing}"
                elif is_missing_pkg:
                    report["missing_packages"].append(pkg_name)
                    if auto_repair:
                        updated_lines[idx] = f"{indent};EditPackages={pkg_name}{trailing}"

        # Reorder Paths= inside [Core.System] so *.u paths precede *.utx paths
        if core_path_indices:
            path_vals = [updated_lines[i] for i in core_path_indices]
            utx_positions = [pos for pos, val in enumerate(path_vals) if val.strip().lower().endswith(".utx")]
            u_positions = [pos for pos, val in enumerate(path_vals) if val.strip().lower().endswith(".u")]
            if utx_positions and u_positions and max(u_positions) > min(utx_positions):
                report["paths_reordered"] = True
                if auto_repair:
                    u_lines = [val for val in path_vals if val.strip().lower().endswith(".u")]
                    other_lines = [val for val in path_vals if not val.strip().lower().endswith(".u")]
                    for slot, new_val in zip(core_path_indices, u_lines + other_lines):
                        updated_lines[slot] = new_val

        changed = updated_lines != lines
        if changed and auto_repair:
            backup_path = ini_path.with_name(ini_path.name + ".uah_bak")
            if not backup_path.exists():
                shutil.copy2(ini_path, backup_path)
                logger.info(f"Created INI safety backup: {backup_path}")
            rendered = newline.join(updated_lines) + (newline if had_trailing_nl else "")
            ini_path.write_bytes(rendered.encode(encoding))
            report["modified"] = True
            logger.info(
                f"Sanitized {ini_path.name} for '{eid}': "
                f"isolated_mods={report['isolated_mod_packages']}, "
                f"isolated_server_pkgs={report['isolated_server_packages']}, "
                f"missing={report['missing_packages']}, paths_reordered={report['paths_reordered']}"
            )

        user_report = self._sanitize_user_ini_default_player(system_dir, is_base_engine, auto_repair)
        report.update(user_report)
        if report["user_ini_modified"]:
            report["modified"] = True

        return report

    def get_active_engine_profile(self) -> Dict[str, Any]:
        engine_id = self.get_active_engine_id()
        return self.engine_data.get("profiles", {}).get(engine_id, {})

    def get_all_engine_profiles(self) -> Dict[str, Any]:
        return self.engine_data.get("profiles", {})

    def get_base_engines(self) -> Dict[str, Any]:
        """Returns only Base Game Engine profiles (UT99 GOTY, UT2003, UT2004, UE5)."""
        profiles = self.get_all_engine_profiles()
        return {
            k: v for k, v in profiles.items()
            if v.get("category") == "Base Game Engine" or "category" not in v
        }

    def get_game_mods(self) -> Dict[str, Any]:
        """Returns all Game Mods & Total Conversion profiles (e.g. UTron, ChaosUT, Tactical Ops)."""
        profiles = self.get_all_engine_profiles()
        return {
            k: v for k, v in profiles.items()
            if "Mod" in v.get("category", "") or v.get("mod_type") is not None
        }

    def register_game_mod(self, mod_id: str, mod_info: Dict[str, Any]) -> bool:
        """Registers a new Game Mod / Total Conversion profile into the engine registry."""
        if "profiles" not in self.engine_data:
            self.engine_data["profiles"] = {}

        mod_info["id"] = mod_id
        if "category" not in mod_info:
            mod_info["category"] = "Game Mod (Total Conversion)"
        if "mod_type" not in mod_info:
            mod_info["mod_type"] = "Total Conversion"

        self.engine_data["profiles"][mod_id] = mod_info
        success = self._save_json(self.engine_file, self.engine_data)
        if success:
            logger.info(f"Registered new Game Mod: '{mod_id}' ({mod_info.get('name')})")
        return success

    def delete_game_mod(self, mod_id: str) -> bool:
        """Deletes a custom Game Mod profile (Base Game engines cannot be deleted)."""
        profiles = self.engine_data.get("profiles", {})
        if mod_id in profiles and profiles[mod_id].get("category") != "Base Game Engine":
            del self.engine_data["profiles"][mod_id]
            if self.get_active_engine_id() == mod_id:
                self.set_active_engine_id("ut99_goty")
            self._save_json(self.engine_file, self.engine_data)
            logger.info(f"Deleted Game Mod profile: '{mod_id}'")
            return True
        return False

    def apply_scan_results(self, discovered: Dict[str, Dict[str, Any]]) -> int:
        """
        Updates paths of existing engine/mod profiles and registers newly discovered targets.
        Saves changes to disk immediately.
        """
        if "profiles" not in self.engine_data:
            self.engine_data["profiles"] = {}

        updated_count = 0
        for target_id, disc in discovered.items():
            if target_id in self.engine_data["profiles"]:
                # Update existing profile paths
                prof = self.engine_data["profiles"][target_id]
                prof["root_dir"] = disc.get("root_dir", prof.get("root_dir"))
                prof["system_dir"] = disc.get("system_dir", prof.get("system_dir"))
                if "editor_exe" in disc:
                    prof["editor_exe"] = disc["editor_exe"]
                if "game_exe" in disc:
                    prof["game_exe"] = disc["game_exe"]
                updated_count += 1
            else:
                # Add newly discovered engine or mod
                self.engine_data["profiles"][target_id] = disc
                updated_count += 1

        self._save_json(self.engine_file, self.engine_data)
        logger.info(f"Applied scan results: updated/registered {updated_count} engine/mod profiles.")
        return updated_count

    def run_engine_scan(self, progress_cb: Optional[Callable[[str, int], None]] = None) -> Dict[str, Dict[str, Any]]:
        """Invokes EngineScanner and automatically applies results to the active configuration."""
        from .engine_scanner import EngineScanner
        discovered = EngineScanner.scan_all(progress_cb=progress_cb)
        if discovered:
            self.apply_scan_results(discovered)
        return discovered

    def quick_engine_inventory(self) -> Dict[str, Dict[str, Any]]:
        """Returns fast configured/common-path inventory without deep scanning."""
        from .engine_scanner import EngineScanner
        return EngineScanner.quick_inventory(self.get_all_engine_profiles())

    def verify_engine_profile(self, engine_id: str) -> Dict[str, Any]:
        """Verifies a single engine profile and persists its status."""
        from .engine_scanner import EngineScanner
        profile = self.engine_data.get("profiles", {}).get(engine_id, {})
        result = EngineScanner.verify_profile(profile)
        result["initialized"] = True
        result["summary"] = (
            f"Verified: {profile.get('editor_exe', 'Editor')} ready in {profile.get('system_dir', '')}"
            if result["verified"] else
            f"Not verified: check {profile.get('system_dir', '')}"
        )
        if engine_id in self.engine_data.get("profiles", {}):
            self.engine_data["profiles"][engine_id]["status"] = result
            self._save_json(self.engine_file, self.engine_data)
        return result

    # -------------------------------------------------------------------------
    # LLM PROFILE ACCESSORS
    # -------------------------------------------------------------------------
    def get_active_llm_profile_id(self) -> str:
        configured = self.llm_data.get("active_profile")
        profiles = self.llm_data.get("profiles", {})
        if configured in profiles:
            return configured
        # Keep older configuration files usable after profile renames.
        for fallback in ("google-gemini-flash", "google-gemini", "ollama-local"):
            if fallback in profiles:
                return fallback
        return next(iter(profiles), "")

    def set_active_llm_profile_id(self, profile_id: str) -> bool:
        if "profiles" not in self.llm_data:
            self.llm_data["profiles"] = {}
        self.llm_data["active_profile"] = profile_id
        self._save_json(self.llm_file, self.llm_data)
        logger.info(f"Active LLM Profile switched to: '{profile_id}'")
        return True

    def _load_local_llm_overrides(self) -> Dict[str, Any]:
        local_path = self.config_dir / "llm_profiles.local.json"
        if not local_path.exists():
            return {}
        data = self._load_json(local_path)
        return data.get("profiles", data) if isinstance(data, dict) else {}

    def _resolve_llm_profile(self, profile: Dict[str, Any], profile_id: Optional[str] = None) -> Dict[str, Any]:
        """Returns a shallow copy resolving missing api_key from gitignored local file or environment variables."""
        resolved = dict(profile or {})
        if not resolved.get("api_key"):
            local_overrides = self._load_local_llm_overrides()
            if profile_id and isinstance(local_overrides.get(profile_id), dict):
                local_key = local_overrides[profile_id].get("api_key", "")
                if local_key:
                    resolved["api_key"] = local_key
        if not resolved.get("api_key"):
            provider = str(resolved.get("provider", profile_id or "")).strip().lower()
            env_candidates = list(self._PROVIDER_ENV_VARS.get(provider, ()))
            if provider:
                env_candidates.append(f"UAH_API_KEY_{provider.upper()}")
            for env_name in env_candidates:
                val = os.getenv(env_name, "").strip()
                if val:
                    resolved["api_key"] = val
                    break
        return resolved

    def get_active_llm_profile(self) -> Dict[str, Any]:
        profile_id = self.get_active_llm_profile_id()
        raw = self.llm_data.get("profiles", {}).get(profile_id, {})
        return self._resolve_llm_profile(raw, profile_id=profile_id)

    def update_llm_profile(self, profile_id: str, updates: Dict[str, Any]) -> bool:
        if "profiles" not in self.llm_data:
            self.llm_data["profiles"] = {}
        if profile_id not in self.llm_data["profiles"]:
            self.llm_data["profiles"][profile_id] = {
                "name": profile_id,
                "provider": profile_id,
                "base_url": "",
                "api_key": "",
                "model": "",
                "temperature": 0.2,
                "max_tokens": 8192,
                "enable_tools": True,
                "enable_vision": True,
            }
        self.llm_data["profiles"][profile_id].update(updates)
        return self._save_json(self.llm_file, self.llm_data)

    def get_llm_capabilities(self, profile_id: Optional[str] = None) -> Dict[str, Any]:
        """Returns declared provider capabilities for UI and adapter routing."""
        pid = profile_id or self.get_active_llm_profile_id()
        raw = self.llm_data.get("profiles", {}).get(pid, {})
        profile = self._resolve_llm_profile(raw, profile_id=pid)
        return {
            "provider": profile.get("provider", "unknown"),
            "model": profile.get("model", ""),
            "tool_calling": bool(profile.get("enable_tools", False)),
            "vision": bool(profile.get("enable_vision", False)),
            "configured": bool(profile.get("api_key") or profile.get("provider") in {"ollama", "lmstudio"}),
        }

    def get_all_llm_profiles(self) -> Dict[str, Any]:
        profiles = self.llm_data.get("profiles", {})
        return {pid: self._resolve_llm_profile(prof, profile_id=pid) for pid, prof in profiles.items()}

    # -------------------------------------------------------------------------
    # PERSONALITY ACCESSORS
    # -------------------------------------------------------------------------
    def get_active_personality_id(self) -> str:
        return self.personality_data.get("active_personality", "architect")

    def set_active_personality_id(self, personality_id: str) -> bool:
        if personality_id in self.personality_data.get("personalities", {}):
            self.personality_data["active_personality"] = personality_id
            self._save_json(self.personality_file, self.personality_data)
            logger.info(f"Active Personality switched to: '{personality_id}'")
            return True
        return False

    def get_active_personality(self) -> Dict[str, Any]:
        pid = self.get_active_personality_id()
        return self.personality_data.get("personalities", {}).get(pid, {})

    def get_all_personalities(self) -> Dict[str, Any]:
        return self.personality_data.get("personalities", {})
