"""
Comprehensive verification suite for Roadmap Phases 2–5:
  - Phase 2: ValleyBlockoutGate & SkyboxAcceptanceGate
  - Phase 3: LevelDesignSwarm (4 agents, AMTP v3.0 handoffs, Chirpy milestones, DM/CTF/RPG)
  - Phase 4: BotSimulationQA log analysis + PNG heatmap & `tools.uah_build` CLI
  - Phase 5: UniversalLevelTranspiler (UE1 <-> UE2.5, UE1 -> UE5, UE5 -> UE1)
  - MCP integration: `ue_build(swarm_brief=...)`, `ue_build(transpile_from=...)`, `ue_playtest(bot_log_path=...)`
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import core.bootstrap
from core.bot_qa_simulator import BotSimulationQA
from core.config_manager import ConfigManager
from core.engine_controller import EngineController
from core.formula_engine import FormulaEngine
from core.level_transpiler import UniversalLevelTranspiler, rgb_to_ue1_hsv, ue1_hsv_to_rgb
from core.runtime_qa import SkyboxAcceptanceGate, ValleyBlockoutGate
from core.swarm_orchestrator import LevelDesignSwarm
from core.t3d_inspector import T3DSceneGraph
from server.mcp_unrealed import UnrealEdMCPServer


class TestPhase2AcceptanceGates(unittest.TestCase):
    def test_valley_blockout_and_skybox_gates(self):
        from PIL import Image, ImageDraw

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            ctrl = EngineController(ConfigManager())
            FormulaEngine.generate_ut99_valley_fortress(system_dir=tmp_dir, detail_level="standard")
            valley_t3d = tmp_dir / "ValleyFortress_Complete.t3d"
            self.assertTrue(valley_t3d.exists())
            v_gate = ValleyBlockoutGate.verify(valley_t3d, ctrl)
            self.assertTrue(v_gate["ok"], f"ValleyBlockoutGate failed: {v_gate}")

            FormulaEngine.generate_ut99_skybox_showcase(preset="day", system_dir=tmp_dir)
            sky_t3d = tmp_dir / "SkyboxShowcase_Day_Complete.t3d"
            self.assertTrue(sky_t3d.exists())

            sky_img = Image.new("RGB", (128, 128), (35, 50, 75))
            draw = ImageDraw.Draw(sky_img)
            for y in range(44):
                draw.line([(0, y), (127, y)], fill=(40 + y * 3, 90 + y * 2, 180 + y))
            s_gate = SkyboxAcceptanceGate.verify(sky_t3d, screenshot=sky_img)
            self.assertTrue(s_gate["ok"], f"SkyboxAcceptanceGate failed: {s_gate}")

            bad_sky = Image.new("RGB", (128, 128), (220, 10, 10))
            self.assertFalse(SkyboxAcceptanceGate.verify(sky_t3d, screenshot=bad_sky)["ok"])


class TestPhase3CollaborativeSwarm(unittest.TestCase):
    def test_swarm_synthesizes_dm_ctf_and_rpg_levels(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            swarm = LevelDesignSwarm()
            for gametype, theme, brief in (
                ("DM", "industrial", "Orbital foundry tournament arena with sky dome"),
                ("CTF", "cyber", "Symmetrical cyber flag fortresses"),
                ("RPG", "nalitemple", "Ancient Nali crypt expedition"),
            ):
                res = swarm.synthesize_level(
                    brief=brief,
                    gametype=gametype,
                    theme=theme,
                    output_dir=tmp_dir / gametype.lower(),
                    render_preview=True,
                    emit_chirps=False,
                )
                self.assertTrue(res["ok"], f"Swarm failed for {gametype}: {res}")
                self.assertEqual(res["handoff_count"], 3)
                self.assertEqual(res["chirp_count"], 4)
                self.assertTrue(Path(res["t3d_path"]).exists())
                self.assertTrue(Path(res["preview_png"]).exists())
                self.assertTrue(Path(res["blackboard_json"]).exists())
                self.assertEqual(res["lint"]["error_count"], 0)


class TestPhase4HeadlessCIAndBotQA(unittest.TestCase):
    def test_bot_log_analysis_and_heatmap_png(self):
        log_text = "\n".join([
            "Log: KILL Player1 -> Bot3 at X=128.0 Y=64.0 Z=-206.0",
            "Log: DEATH Bot2 at (140.0, 80.0, -206.0)",
            "Log: DEATH Bot5 at X=-512.0 Y=256.0 Z=-206.0",
            "ScriptLog: PICKUP item=Botpack.ShockRifle",
            "ScriptLog: PICKUP item=Botpack.ShockRifle",
            "ScriptLog: PICKUP item=Botpack.UT_ShieldBelt",
            "Warning: Bot7 can't reach PathNode12 at X=400.0 Y=-300.0 Z=-206.0",
        ])
        report = BotSimulationQA.analyze_bot_log(log_text)
        self.assertTrue(report["ok"])
        self.assertEqual(report["death_count"], 3)
        self.assertEqual(report["pickup_frequency"]["Botpack.ShockRifle"], 2)
        self.assertEqual(report["bottleneck_count"], 1)
        self.assertEqual(report["navigability_score"], 90.0)

        with tempfile.TemporaryDirectory() as tmp:
            hm_png = Path(tmp) / "bot_heatmap.png"
            hm_res = BotSimulationQA.render_heatmap_png(report, hm_png, size=512)
            self.assertTrue(hm_res["ok"])
            self.assertTrue(hm_png.exists())
            self.assertTrue(hm_png.read_bytes().startswith(b"\x89PNG"))

            dry = BotSimulationQA.run_headless_botmatch(Path(tmp), "DM-Arena.unr", num_bots=16, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertIn("NumBots=16", " ".join(dry["command"]))

    def test_uah_build_cli_preset_swarm_and_transpile(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out_preset = tmp_dir / "preset_arena.t3d"
            proc1 = subprocess.run(
                [
                    sys.executable, "-m", "tools.uah_build",
                    "--preset", "tournament_arena",
                    "--detail", "standard",
                    "--output", str(out_preset),
                    "--render-preview",
                    "--certify",
                    "--transpile-to", "UE5",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc1.returncode, 0, proc1.stderr or proc1.stdout)
            data1 = json.loads(proc1.stdout)
            self.assertTrue(data1["ok"])
            self.assertTrue(out_preset.exists())
            self.assertTrue(out_preset.with_suffix(".png").exists())
            self.assertTrue(Path(data1["transpiled"]["ue5_import_script"]).exists())

            out_swarm = tmp_dir / "swarm_ctf.t3d"
            proc2 = subprocess.run(
                [
                    sys.executable, "-m", "tools.uah_build",
                    "--swarm", "Headless CTF Bastion",
                    "--gametype", "CTF",
                    "--theme", "cyber",
                    "--output", str(out_swarm),
                    "--certify",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr or proc2.stdout)
            data2 = json.loads(proc2.stdout)
            self.assertTrue(data2["ok"])
            self.assertTrue(out_swarm.exists())


class TestPhase5UniversalLevelTranspiler(unittest.TestCase):
    def test_hsv_rgb_roundtrip_and_bidirectional_transpilation(self):
        rgb = ue1_hsv_to_rgb(32, 160, 200)
        hue, sat, bri = rgb_to_ue1_hsv(*rgb)
        self.assertLessEqual(abs(hue - 32), 2)
        self.assertGreater(bri, 180)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            swarm = LevelDesignSwarm()
            sw = swarm.synthesize_level("Transpile source arena", gametype="DM", output_dir=tmp_dir / "src", render_preview=False)
            src_t3d = Path(sw["t3d_path"])

            # UE1 -> UE2.5
            ue25_res = UniversalLevelTranspiler.transpile_ue1_to_ue25(src_t3d, tmp_dir / "arena_ue25.t3d")
            self.assertTrue(ue25_res["ok"])
            self.assertIn("XWeapons.ShockRifle", Path(ue25_res["out_t3d"]).read_text(encoding="utf-8"))

            # UE2.5 -> UE1
            ue1_back = UniversalLevelTranspiler.transpile_ue25_to_ue1(Path(ue25_res["out_t3d"]), tmp_dir / "arena_ue1_back.t3d")
            self.assertTrue(ue1_back["ok"])
            self.assertIn("Botpack.ShockRifle", Path(ue1_back["out_t3d"]).read_text(encoding="utf-8"))

            # UE1 -> UE5
            ue5_dir = tmp_dir / "ue5_pkg"
            ue5_res = UniversalLevelTranspiler.transpile_legacy_to_ue5(src_t3d, ue5_dir, source_gen="UE1")
            self.assertTrue(ue5_res["ok"])
            self.assertGreater(ue5_res["exported_mesh_count"], 0)
            py_code = Path(ue5_res["ue5_import_script"]).read_text(encoding="utf-8")
            compile(py_code, ue5_res["ue5_import_script"], "exec")

            # UE5 -> UE1 (down-sample to watertight Layer-A-passing CSG T3D)
            ue1_from_ue5 = UniversalLevelTranspiler.transpile_ue5_to_ue1(Path(ue5_res["ue5_scene_json"]), tmp_dir / "from_ue5.t3d")
            self.assertTrue(ue1_from_ue5["ok"], f"UE5->UE1 failed: {ue1_from_ue5}")
            self.assertTrue(ue1_from_ue5["watertight"]["ok"])
            self.assertTrue(ue1_from_ue5["lint"]["ok"])


class TestMCPPhases3To5Integration(unittest.TestCase):
    def test_mcp_swarm_transpile_and_bot_heatmap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            srv = UnrealEdMCPServer(roots=[tmp_dir])

            # Confirm still strictly 7 tools (0 tool-count bloat)
            tools_res = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
            self.assertEqual(len(tools_res["result"]["tools"]), 7)

            # Phase 3 swarm via ue_build
            sw_call = srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "ue_build", "arguments": {"swarm_brief": "MCP Swarm Arena", "gametype": "DM", "dry_run": True}},
            })
            self.assertFalse(sw_call["result"]["isError"])
            sw_payload = json.loads(sw_call["result"]["content"][0]["text"])
            t3d_file = sw_payload["target_t3d"]
            self.assertTrue(Path(t3d_file).exists())

            # Phase 5 transpile via ue_build
            tr_call = srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "ue_build", "arguments": {"transpile_from": t3d_file, "target_generation": "UE5", "dry_run": True}},
            })
            self.assertFalse(tr_call["result"]["isError"])

            # Phase 4 bot log + heatmap via ue_playtest
            bot_log = tmp_dir / "bots.log"
            bot_log.write_text("Log: DEATH Bot1 at X=64.0 Y=64.0 Z=-206.0\nScriptLog: PICKUP item=Botpack.ShockRifle\n", encoding="utf-8")
            hm_out = tmp_dir / "hm.png"
            pt_call = srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "ue_playtest", "arguments": {"bot_log_path": "bots.log", "heatmap_out": "hm.png"}},
            })
            self.assertFalse(pt_call["result"]["isError"])
            self.assertTrue(hm_out.exists())


if __name__ == "__main__":
    unittest.main()
