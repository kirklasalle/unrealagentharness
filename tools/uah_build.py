"""
Phase 4 Headless CI/CD Level Synthesis & Validation CLI (`uah-build`).

Usage examples:
  python -m tools.uah_build --preset tournament_arena --output out/DM-Arena.t3d --render-preview --certify --json
  python -m tools.uah_build --swarm "Cyber CTF Sanctuary" --gametype CTF --theme cyber --certify --json
  python -m tools.uah_build --preset tournament_arena --transpile-to UE5 --output out/ue5_export --json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

if "--json" in sys.argv:
    os.environ.setdefault("UAH_MCP_STDIO", "1")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import core.bootstrap
from core.config_manager import ConfigManager
from core.drivers.ue1_native_bridge import UCCCommandletRunner
from core.engine_controller import EngineController
from core.formula_engine import FormulaEngine
from core.runtime_qa import RuntimeQACertifier
from core.swarm_orchestrator import LevelDesignSwarm
from core.t3d_renderer import render_t3d_to_file


def _resolve_preset_cmds(preset: str, detail: str, out_dir: Path) -> List[str]:
    key = preset.strip().lower()
    if key == "tournament_arena":
        return FormulaEngine.generate_ut99_tournament_arena(system_dir=out_dir, detail_level=detail)
    if key == "valley_fortress":
        return FormulaEngine.generate_ut99_valley_fortress(system_dir=out_dir, detail_level=detail)
    if key == "desert_ruins":
        return FormulaEngine.generate_ut99_desert_ruins(system_dir=out_dir)
    if key == "moonbase_crater":
        return FormulaEngine.generate_ut99_moonbase_crater(system_dir=out_dir)
    if key == "unreal1_sanctuary":
        return FormulaEngine.generate_unreal1_sp_sanctuary(system_dir=out_dir, detail_level=detail)
    if key.startswith("skybox_"):
        return FormulaEngine.generate_ut99_skybox_showcase(preset=key.split("skybox_", 1)[1], system_dir=out_dir)
    if key == "utron_disc_arena":
        return FormulaEngine.generate_utron_disc_arena(system_dir=out_dir)
    if key == "utron_hub_city":
        return FormulaEngine.generate_utron_hub_city(system_dir=out_dir)
    if key == "utron_mcp_core":
        return FormulaEngine.generate_utron_mcp_core(system_dir=out_dir)
    if key == "ut2004_arena":
        return FormulaEngine.generate_ut2004_arena(system_dir=out_dir)
    raise ValueError(f"Unsupported headless build preset: '{preset}'")


def _find_primary_t3d(commands: List[str], out_dir: Path, controller: EngineController) -> Optional[Path]:
    # Prefer the specific primary T3D produced by this invocation's commands
    resolved = controller._resolve_monolithic_complete_t3d(commands)
    if resolved is not None and resolved.exists():
        return resolved
    for cmd in commands:
        m = re.search(r'FILE="([^"]+\.t3d)"', cmd, flags=re.IGNORECASE)
        if m:
            p = out_dir / Path(m.group(1)).name
            if p.exists():
                return p
    for cand in sorted(out_dir.glob("*_Complete.t3d")):
        return cand
    return None


def run_build(args: argparse.Namespace) -> Dict[str, Any]:
    cm = ConfigManager()
    if args.engine:
        if args.engine not in cm.get_all_engine_profiles():
            return {"ok": False, "error": f"Unknown engine profile '{args.engine}'."}
        cm.engine_data["active_engine"] = args.engine
    ctrl = EngineController(cm)

    out_path = Path(args.output) if args.output else (REPO_ROOT / "logs" / "headless_builds" / "UAH_Build.t3d")
    if out_path.suffix.lower() == ".t3d":
        work_dir = out_path.parent
        final_t3d = out_path
    else:
        work_dir = out_path
        final_t3d = work_dir / "UAH_Build_Complete.t3d"
    work_dir.mkdir(parents=True, exist_ok=True)

    result: Dict[str, Any] = {"ok": True, "engine_id": cm.get_active_engine_id(), "work_dir": str(work_dir)}

    if args.swarm:
        swarm = LevelDesignSwarm(controller=ctrl)
        sw_res = swarm.synthesize_level(
            brief=args.swarm,
            gametype=args.gametype,
            theme=args.theme,
            engine_id=cm.get_active_engine_id(),
            output_dir=work_dir,
            render_preview=args.render_preview,
            emit_chirps=False,
        )
        src_t3d = Path(sw_res["t3d_path"])
        if src_t3d.resolve() != final_t3d.resolve() and out_path.suffix.lower() == ".t3d":
            shutil.copy2(str(src_t3d), str(final_t3d))
        else:
            final_t3d = src_t3d
        result["swarm"] = sw_res
        result["ok"] = bool(sw_res.get("ok"))
    else:
        cmds = _resolve_preset_cmds(args.preset or "tournament_arena", args.detail, work_dir)
        found = _find_primary_t3d(cmds, work_dir, ctrl)
        if found is None or not found.exists():
            return {"ok": False, "error": "Failed to locate generated primary T3D file."}
        if found.resolve() != final_t3d.resolve() and out_path.suffix.lower() == ".t3d":
            shutil.copy2(str(found), str(final_t3d))
        else:
            final_t3d = found
        result["preset"] = args.preset or "tournament_arena"
        result["command_count"] = len(cmds)

    result["t3d_path"] = str(final_t3d)

    if args.render_preview:
        png_path = final_t3d.with_suffix(".png")
        result["preview"] = render_t3d_to_file(final_t3d, png_path, view="quad", size=768)

    if args.certify:
        cert = RuntimeQACertifier.certify_map_package(final_t3d, ctrl)
        result["certification"] = cert
        result["ok"] = result["ok"] and bool(cert.get("ok"))

    if args.transpile_to:
        from core.level_transpiler import UniversalLevelTranspiler
        tgt = args.transpile_to.upper()
        if tgt == "UE5":
            result["transpiled"] = UniversalLevelTranspiler.transpile_legacy_to_ue5(
                final_t3d, work_dir / f"{final_t3d.stem}_ue5"
            )
        elif tgt == "UE2.5":
            result["transpiled"] = UniversalLevelTranspiler.transpile_ue1_to_ue25(
                final_t3d, work_dir / f"{final_t3d.stem}_ue25.t3d"
            )
        elif tgt == "UE1":
            result["transpiled"] = UniversalLevelTranspiler.transpile_ue25_to_ue1(
                final_t3d, work_dir / f"{final_t3d.stem}_ue1.t3d"
            )
        result["ok"] = result["ok"] and bool(result["transpiled"].get("ok", True))

    if args.ucc_make:
        ucc = UCCCommandletRunner(ctrl.system_dir)
        result["ucc_make"] = ucc.run_make() if ucc.is_available() else {"ok": False, "error": "UCC.exe not found"}

    return result


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="uah-build", description="Headless CI/CD Unreal Level Synthesizer & Validator")
    parser.add_argument("--preset", default=None, help="Procedural level preset (e.g. tournament_arena, valley_fortress).")
    parser.add_argument("--swarm", default=None, help="Synthesize via 4-agent LevelDesignSwarm from a natural-language brief.")
    parser.add_argument("--gametype", default="DM", help="Swarm gametype: DM, CTF, RPG, ONS.")
    parser.add_argument("--theme", default="industrial", help="Swarm texture/HSV lighting theme.")
    parser.add_argument("--engine", default=None, help="Target engine profile ID.")
    parser.add_argument("--detail", default="ultra", choices=["standard", "high", "ultra"])
    parser.add_argument("--output", default=None, help="Output .t3d file or directory path.")
    parser.add_argument("--render-preview", action="store_true", help="Render zero-GPU 4-view quad PNG.")
    parser.add_argument("--certify", action="store_true", help="Run watertight + Layer A QA certification gates.")
    parser.add_argument("--transpile-to", default=None, choices=["UE1", "UE2.5", "UE5"], help="Transpile generated map to target generation.")
    parser.add_argument("--ucc-make", action="store_true", help="Invoke UCC.exe make if installed.")
    parser.add_argument("--json", action="store_true", help="Emit JSON result to stdout.")
    args = parser.parse_args(argv)

    res = run_build(args)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"[uah-build] ok={res.get('ok')} t3d={res.get('t3d_path', '')}")
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
