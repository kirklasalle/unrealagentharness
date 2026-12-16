"""
Comprehensive test suite for the Standalone Multi-Engine Agent Harness.
Uses unittest with proper assertions for CI/verification.
"""

import sys
import unittest
from pathlib import Path

# Add AgentHarness parent directory and bootstrap for package imports
import core.bootstrap
from core.config_manager import ConfigManager
from core.engine_controller import EngineController
from core.formula_engine import FormulaEngine
from core.memory_engine import MemoryEngine
from core.nexus_bridge import NexusBridge
from core.tools_schema import UNREALED_TOOLS
from core.logger import (
    get_logger,
    TRACE_LEVEL_NUM,
    set_global_log_level,
    flush_all_logs,
    write_crash_report,
    LOGS_DIR,
)


class TestConfigManager(unittest.TestCase):
    """Tests for the ConfigManager profile loading and switching (hermetic temp copy)."""

    def setUp(self):
        import shutil
        import tempfile

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._tmp_cfg = Path(self._tmp_dir.name) / "config"
        src_cfg = Path(__file__).resolve().parent / "config"
        shutil.copytree(src_cfg, self._tmp_cfg)
        self.cm = ConfigManager(config_dir=str(self._tmp_cfg))

    def tearDown(self):
        self._tmp_dir.cleanup()

    def test_active_engine_id_is_string(self):
        engine_id = self.cm.get_active_engine_id()
        self.assertIsInstance(engine_id, str)
        self.assertIn(engine_id, self.cm.get_all_engine_profiles())

    def test_active_engine_profile_has_required_keys(self):
        profile = self.cm.get_active_engine_profile()
        required_keys = ["id", "name", "generation", "root_dir", "system_dir", "editor_exe"]
        for key in required_keys:
            self.assertIn(key, profile, f"Engine profile missing required key: {key}")

    def test_all_engine_profiles_present(self):
        profiles = self.cm.get_all_engine_profiles()
        expected = {"ut99_goty", "ut99_utron", "ut99_chaosut", "ut99_tacticalops", "ut2003", "ut2004", "ue5"}
        self.assertTrue(expected.issubset(set(profiles.keys())))

    def test_get_base_engines(self):
        base = self.cm.get_base_engines()
        self.assertIn("ut99_goty", base)
        self.assertIn("ut2004", base)
        self.assertNotIn("ut99_utron", base)

    def test_get_game_mods(self):
        mods = self.cm.get_game_mods()
        self.assertIn("ut99_utron", mods)
        self.assertIn("ut99_chaosut", mods)
        self.assertNotIn("ut99_goty", mods)

    def test_register_and_delete_custom_game_mod(self):
        mod_id = "test_custom_tc"
        mod_data = {
            "name": "Test Custom TC",
            "parent_engine": "ut99_goty",
            "generation": "UE1"
        }
        self.assertTrue(self.cm.register_game_mod(mod_id, mod_data))
        mods = self.cm.get_game_mods()
        self.assertIn(mod_id, mods)
        self.assertEqual(mods[mod_id]["category"], "Game Mod (Total Conversion)")

        # Cleanup
        self.assertTrue(self.cm.delete_game_mod(mod_id))
        self.assertNotIn(mod_id, self.cm.get_game_mods())

    def test_active_llm_profile_id_is_string(self):
        profile_id = self.cm.get_active_llm_profile_id()
        self.assertIsInstance(profile_id, str)
        self.assertTrue(len(profile_id) > 0)

    def test_active_personality_id_is_string(self):
        personality_id = self.cm.get_active_personality_id()
        self.assertIsInstance(personality_id, str)
        self.assertTrue(len(personality_id) > 0)

    def test_engine_profile_switch_valid(self):
        original = self.cm.get_active_engine_id()
        self.assertTrue(self.cm.set_active_engine_id("ut99_goty"))
        self.assertEqual(self.cm.get_active_engine_id(), "ut99_goty")
        # Restore original
        self.cm.set_active_engine_id(original)

    def test_engine_profile_switch_invalid(self):
        self.assertFalse(self.cm.set_active_engine_id("nonexistent_engine"))

    def test_verify_and_initialize_engine(self):
        import tempfile

        with tempfile.TemporaryDirectory() as ut_td:
            ut_root = Path(ut_td) / "UT"
            ut_sys = ut_root / "System"
            ut_sys.mkdir(parents=True)
            (ut_sys / "UnrealEd.exe").write_text("", encoding="utf-8")
            (ut_sys / "UnrealTournament.ini").write_text("[Engine.Engine]\n", encoding="utf-8")
            prof = self.cm.engine_data["profiles"]["ut99_goty"]
            prof["root_dir"] = str(ut_root)
            prof["system_dir"] = str(ut_sys)
            status = self.cm.verify_and_initialize_engine("ut99_goty", force_recheck=True)
            self.assertIsInstance(status, dict)
            self.assertTrue(status.get("initialized"))
            self.assertIn("verified", status)
            self.assertIn("summary", status)
            self.assertTrue(self.cm.is_engine_initialized("ut99_goty"))

    def test_active_engine_persists_across_instances(self):
        original = self.cm.get_active_engine_id()
        self.cm.set_active_engine_id("ut2004")

        # Create a fresh ConfigManager instance reading from the isolated test config dir
        new_cm = ConfigManager(config_dir=str(self._tmp_cfg))
        self.assertEqual(new_cm.get_active_engine_id(), "ut2004")

        # Restore original
        self.cm.set_active_engine_id(original)

    def test_llm_engine_prompt_adapts_dynamically(self):
        from core.llm_engine import LLMEngine
        llm = LLMEngine(self.cm)

        # Test UT99 GOTY prompt
        self.cm.set_active_engine_id("ut99_goty")
        llm._refresh_context()
        prompt_goty = llm._build_system_prompt()
        self.assertIn("Botpack.ShockRifle", prompt_goty)
        self.assertNotIn("UTron.diffuser", prompt_goty)

        # Test UTron prompt
        self.cm.set_active_engine_id("ut99_utron")
        llm._refresh_context()
        prompt_utron = llm._build_system_prompt()
        self.assertIn("UTron.IdentityDisc", prompt_utron)
        self.assertIn("UTron.diffuser", prompt_utron)

        # Test UT2004 prompt
        self.cm.set_active_engine_id("ut2004")
        llm._refresh_context()
        prompt_ut2004 = llm._build_system_prompt()
        self.assertIn("XWeapons.ShockRiflePickup", prompt_ut2004)
        self.assertNotIn("UTron.diffuser", prompt_ut2004)

        # Restore
        self.cm.set_active_engine_id("ut99_goty")
        llm._refresh_context()

    def test_supported_mods_check_and_ini_editpackages_isolation(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_dir = root / "config"
            cfg_dir.mkdir(parents=True)
            ut_root = root / "UT"
            sys_dir = ut_root / "System"
            utron_sys = ut_root / "UTronProject" / "System"
            sys_dir.mkdir(parents=True)
            utron_sys.mkdir(parents=True)

            # Minimal core/base packages and UTron mod files
            for pkg in ("Core", "Engine", "Editor", "Botpack"):
                (sys_dir / f"{pkg}.u").write_text("", encoding="utf-8")
            (sys_dir / "UnrealEd.exe").write_text("", encoding="utf-8")
            (sys_dir / "UTronEditor.ini").write_text("[Engine.Engine]\n", encoding="utf-8")
            (utron_sys / "UTron.u").write_text("", encoding="utf-8")
            (utron_sys / "UTronMenu.u").write_text("", encoding="utf-8")

            ini_file = sys_dir / "UnrealTournament.ini"
            ini_file.write_text(
                "\n".join([
                    "[URL]",
                    "Map=Entry.unr",
                    "",
                    "[Core.System]",
                    "Paths=../System/*.u",
                    "Paths=../Textures/*.utx",
                    "Paths=../UTronProject/System/*.u",
                    "",
                    "[Engine.GameEngine]",
                    "ServerPackages=Botpack",
                    "ServerPackages=UTronMedia",
                    "ServerPackages=UTronMenu",
                    "ServerPackages=UTron",
                    "",
                    "[Editor.EditorEngine]",
                    "EditPackages=Core",
                    "EditPackages=Engine",
                    "EditPackages=Botpack",
                    "EditPackages=UTron",
                    "EditPackages=UTronMenu",
                    "EditPackages=UTRONPackage",
                    "",
                    "[UTron.DeadlyDiscmatch]",
                    "FragLimit=30",
                    "",
                ]),
                encoding="utf-8",
            )

            user_ini_file = sys_dir / "User.ini"
            user_ini_file.write_text(
                "\n".join([
                    "[DefaultPlayer]",
                    "Name=Player",
                    "Class=UTron.Tron",
                    "team=1",
                    "skin=",
                    "Face=",
                    "Voice=UTronMedia.TronVoice",
                    "",
                    "[Engine.Input]",
                    "Aliases[0]=(Command=\"Button bFire | Fire\",Alias=\"Fire\")",
                    "",
                ]),
                encoding="utf-8",
            )

            profiles = {
                "active_engine": "ut99_goty",
                "profiles": {
                    "ut99_goty": {
                        "id": "ut99_goty",
                        "name": "UT99 GOTY",
                        "category": "Base Game Engine",
                        "generation": "UE1",
                        "root_dir": str(ut_root),
                        "system_dir": str(sys_dir),
                        "editor_exe": "UnrealEd.exe",
                        "editor_args": "",
                    },
                    "ut99_utron": {
                        "id": "ut99_utron",
                        "name": "UTron: Total Conversion Mod (UE1 / 469e)",
                        "category": "Game Mod (Total Conversion)",
                        "mod_type": "Total Conversion",
                        "parent_engine": "ut99_goty",
                        "generation": "UE1",
                        "root_dir": str(ut_root),
                        "system_dir": str(sys_dir),
                        "editor_exe": "UnrealEd.exe",
                        "editor_args": "INI=UTronEditor.ini",
                    },
                },
            }
            (cfg_dir / "engine_profiles.json").write_text(json.dumps(profiles), encoding="utf-8")

            cm_tmp = ConfigManager(config_dir=str(cfg_dir))
            mods = cm_tmp.check_supported_mods_status("ut99_goty")
            self.assertIn("ut99_utron", mods)
            self.assertTrue(mods["ut99_utron"]["installed"])
            self.assertFalse(mods["ut99_utron"]["active"])
            self.assertEqual(mods["ut99_utron"]["state"], "READY (STANDBY)")

            audit = cm_tmp.audit_and_sync_ini_edit_packages("ut99_goty", auto_repair=True)
            self.assertTrue(audit["modified"])
            self.assertTrue(audit["paths_reordered"])
            self.assertTrue(audit["user_ini_modified"])
            self.assertTrue(audit["sanitized_user_player"])
            self.assertEqual(audit["isolated_mod_packages"], ["UTron", "UTronMenu", "UTRONPackage"])
            self.assertEqual(audit["isolated_server_packages"], ["UTronMedia", "UTronMenu", "UTron"])
            self.assertTrue((sys_dir / "UnrealTournament.ini.uah_bak").exists())
            self.assertTrue((sys_dir / "User.ini.uah_bak").exists())

            repaired = ini_file.read_text(encoding="utf-8")
            self.assertIn(";EditPackages=UTron\n", repaired)
            self.assertIn(";EditPackages=UTronMenu\n", repaired)
            self.assertIn(";EditPackages=UTRONPackage\n", repaired)
            self.assertIn(";ServerPackages=UTronMedia\n", repaired)
            self.assertIn(";ServerPackages=UTronMenu\n", repaired)
            self.assertIn(";ServerPackages=UTron\n", repaired)
            self.assertIn("ServerPackages=Botpack\n", repaired)
            self.assertIn("EditPackages=Botpack\n", repaired)
            self.assertLess(
                repaired.index("Paths=../UTronProject/System/*.u"),
                repaired.index("Paths=../Textures/*.utx"),
            )
            self.assertIn("[UTron.DeadlyDiscmatch]\nFragLimit=30", repaired)

            repaired_user = user_ini_file.read_text(encoding="utf-8")
            self.assertIn("Class=Botpack.TMale2\n", repaired_user)
            self.assertIn("skin=SoldierSkins.blkt\n", repaired_user)
            self.assertIn("Face=SoldierSkins.Othello\n", repaired_user)
            self.assertIn("Voice=Botpack.VoiceMaleTwo\n", repaired_user)
            self.assertIn("team=255\n", repaired_user)
            self.assertIn("[Engine.Input]\n", repaired_user)


class TestFormulaEngine(unittest.TestCase):
    """Tests for the FormulaEngine procedural level generators."""

    def setUp(self):
        self.fe = FormulaEngine()

    def test_utron_disc_arena_generates_commands(self):
        cmds = self.fe.generate_utron_disc_arena()
        self.assertIsInstance(cmds, list)
        self.assertIn("MAP NEW", cmds[0])
        self.assertTrue(any("MAP IMPORT" in c for c in cmds))
        self.assertIn("PATHS BUILD", cmds)

    def test_utron_diffuser_bus_generates_commands(self):
        cmds = self.fe.generate_utron_diffuser_bus((0, 0, -200), count=8)
        self.assertIsInstance(cmds, list)
        self.assertGreater(len(cmds), 0, "Diffuser bus should generate at least 1 command")

    def test_ut99_tournament_arena_generates_commands(self):
        cmds = self.fe.generate_ut99_tournament_arena()
        self.assertIsInstance(cmds, list)
        self.assertIn("MAP NEW", cmds[0])
        self.assertTrue(any("MAP IMPORT" in c for c in cmds))
        self.assertIn("PATHS BUILD", cmds)

    def test_ut99_ctf_base_generates_commands(self):
        for color in ["Red", "Blue"]:
            cmds = self.fe.generate_ut99_ctf_base(base_color=color)
            self.assertIsInstance(cmds, list)
            self.assertTrue(any("MAP IMPORT" in c for c in cmds))

    def test_ue5_modular_arena_generates_actors(self):
        actors = self.fe.generate_ue5_modular_arena()
        self.assertIsInstance(actors, list)
        self.assertGreater(len(actors), 0, "UE5 arena should generate at least 1 actor")

    def test_disc_arena_contains_player_starts(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_disc_arena(system_dir=Path(tmp))
            t3d_file = Path(tmp) / "UTronDiscActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("PlayerStart", content)

    def test_ut99_arena_contains_weapons(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut99_tournament_arena(system_dir=Path(tmp))
            t3d_file = Path(tmp) / "ArenaActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Botpack.ShockRifle", content)
            self.assertIn("Botpack.UT_FlakCannon", content)

    def test_utron_mcp_core_generates_actors(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_mcp_core(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "MCPActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UTron.Central_Scrutiniser", content)
            self.assertIn("UTron.DeadlyDisc", content)
            self.assertIn("UTron.diffuser", content)

    def test_utron_tank_maze_grid_generates_actors(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_tank_maze_grid(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "TankMazeActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UTron.TankGun", content)
            self.assertIn("UTron.Recognizer", content)

    def test_utron_sarks_carrier_generates_actors(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_sarks_carrier(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "SarksCarrierActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UTron.RecoDrivable", content)
            self.assertIn("UTron.DeadlyDisc", content)

    def test_utron_living_grid_generates_automata_matrix(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_living_grid(center_pos=(0, 0, -200), rows=8, cols=8, pattern="glider", system_dir=Path(tmp))
            self.assertTrue(any("MAP IMPORT" in c for c in cmds))
            t3d_file = Path(tmp) / "LivingGridActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UTron.LifeTileClock", content)
            self.assertIn("UTron.lifetile", content)
            self.assertIn("InitialState=Alive", content)
            self.assertIn("InitialState=Dead", content)

    def test_utron_living_grid_arena_generates_playable_colosseum(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_living_grid_arena(system_dir=Path(tmp), rows=10, cols=10, pattern="glider")
            self.assertIn("MAP NEW", cmds[0])
            self.assertTrue(any("BRUSH SUBTRACT" in c for c in cmds))
            self.assertTrue(any("PATHS BUILD" in c for c in cmds))
            t3d_file = Path(tmp) / "LivingGridArenaActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UTron.LifeTileClock", content)
            self.assertIn("UTron.DeadlyDisc", content)
            self.assertIn("UTron.DiscAmmo", content)
            self.assertIn("UTron.lifetile", content)
            self.assertIn("Engine.PlayerStart", content)
            self.assertIn("Engine.PathNode", content)

    def test_utron_hub_city_generates_social_metropolis_and_io_ports(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_utron_hub_city(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            self.assertTrue(any("BRUSH SUBTRACT" in c for c in cmds))
            t3d_file = Path(tmp) / "HubCityActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UTron.UTronCustomIOPort", content)
            self.assertIn("UTron.UTronRandomIOPort", content)
            self.assertIn("UTron.UTronIOPort", content)
            self.assertIn("UTron.UTronAIMLBridge", content)
            self.assertIn("UTron.UTronHubGame", content)
            self.assertIn("Engine.PlayerStart", content)
            self.assertIn("Engine.PathNode", content)

    def test_ut99_verdant_mountain_valley_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut99_verdant_mountain_valley(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            self.assertTrue(any("OBJ LOAD" in c for c in cmds))
            t3d_file = Path(tmp) / "ValleyActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UnrealShare.Tree1", content)
            self.assertIn("UnrealI.BigRock", content)
            self.assertIn("Botpack.ShockRifle", content)
            self.assertIn("Engine.PathNode", content)
            # Verify continuous corridor and ramps
            corridor_file = Path(tmp) / "CastleCorridor.t3d"
            self.assertTrue(corridor_file.exists())
            ramp_file = Path(tmp) / "MountainRidgeRamp.t3d"
            self.assertTrue(ramp_file.exists())

    def test_ut99_desert_canyon_ruins_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut99_desert_canyon_ruins(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "DesertActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("UnrealShare.Plant5", content)
            self.assertIn("UnrealShare.MonkStatue", content)
            self.assertIn("Botpack.UT_FlakCannon", content)

    def test_ut99_orbital_asteroid_outpost_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut99_orbital_asteroid_outpost(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "AsteroidActors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("ZoneGravity", content)
            self.assertIn("UnrealI.BigRock", content)
            self.assertIn("Botpack.WarheadLauncher", content)

    # -------------------------------------------------------------------------
    # UT2004 Procedural World & Component Tests
    # -------------------------------------------------------------------------
    def test_ut2004_tournament_colosseum_generates_valid_build(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_tournament_colosseum(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            self.assertTrue(any("BRUSH SUBTRACT" in c for c in cmds))
            self.assertTrue(any("PATHS DEFINE" in c for c in cmds))
            t3d_file = Path(tmp) / "UT2k4_Colosseum_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("XPickups.UDamagePack", content)
            self.assertIn("XWeapons.ShockRiflePickup", content)
            self.assertIn("XGame.xJumpPad", content)

    def test_ut2004_onslaught_canyon_outpost_generates_powercores_and_vehicles(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_onslaught_canyon_outpost(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            self.assertTrue(any("OBJ LOAD" in c and "AntalusTextures" in c for c in cmds))
            t3d_file = Path(tmp) / "UT2k4_ONS_Canyon_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Onslaught.ONSPowerCore", content)
            self.assertIn("Onslaught.ONSPowerNodeNeutral", content)
            self.assertIn("Onslaught.ONSHoverCraftFactory", content)
            self.assertIn("Onslaught.ONSRVFactory", content)
            self.assertIn("Onslaught.ONSAttackCraftFactory", content)
            self.assertIn("Onslaught.ONSTankFactory", content)
            self.assertIn("Onslaught.ONSAVRiLPickup", content)
            self.assertIn("Engine.RoadPathNode", content)
            self.assertIn("Engine.FlyingPathNode", content)

    def test_ut2004_arctic_glacier_facility_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_arctic_glacier_facility(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            self.assertTrue(any("OBJ LOAD" in c and "ArboreaArchitecture" in c for c in cmds))
            t3d_file = Path(tmp) / "UT2k4_Glacier_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Onslaught.ONSPRVFactory", content)
            self.assertIn("Onslaught.ONSHoverCraftFactory", content)
            self.assertIn("Onslaught.ONSPowerNodeNeutral", content)

    def test_ut2004_orbital_asteroid_mining_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_orbital_asteroid_mining(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "UT2k4_Space_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Engine.LevelInfo", content)
            self.assertIn("XWeapons.RedeemerPickup", content)
            self.assertIn("Space_Zone", content)

    def test_ut2004_volcanic_magma_foundry_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_volcanic_magma_foundry(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "UT2k4_Magma_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Engine.LevelInfo", content)
            self.assertIn("UDamage_Foundry", content)

    def test_ut2004_anubis_egyptian_temple_generates_world_elements(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_anubis_egyptian_temple(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "UT2k4_Anubis_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Engine.LevelInfo", content)
            self.assertIn("Anubis_UDamage", content)

    def test_ut2004_invasion_monster_arena_generates_skaarjpack_creatures(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = self.fe.generate_ut2004_invasion_monster_arena(system_dir=Path(tmp))
            self.assertIn("MAP NEW", cmds[0])
            t3d_file = Path(tmp) / "UT2k4_Invasion_Actors.t3d"
            self.assertTrue(t3d_file.exists())
            content = t3d_file.read_text(encoding="utf-8")
            self.assertIn("Engine.LevelInfo", content)
            self.assertIn("SkaarjPack.Skaarj", content)
            self.assertIn("SkaarjPack.Krall", content)
            self.assertIn("SkaarjPack.Titan", content)
            self.assertIn("SkaarjPack.Brute", content)
            self.assertIn("SkaarjPack.Pupae", content)

    def test_ut2004_palette_exhaustive_categories(self):
        from ui.palette_ut2004 import get_ut2004_palette
        palette = get_ut2004_palette()
        self.assertIsInstance(palette, list)
        self.assertGreaterEqual(len(palette), 8, "UT2004 palette should contain at least 8 rich categories")

        # Verify items in every category
        total_items = sum(len(cat.get("items", [])) for cat in palette)
        self.assertGreaterEqual(total_items, 30, "UT2004 palette should contain 30+ items")

        categories = [cat.get("category", "") for cat in palette]
        self.assertTrue(any("WORLD" in c.upper() for c in categories))
        self.assertTrue(any("VEHICLE" in c.upper() for c in categories))
        self.assertTrue(any("WEAPON" in c.upper() for c in categories))
        self.assertTrue(any("CREATURE" in c.upper() or "PEOPLE" in c.upper() for c in categories))


class TestToolsSchema(unittest.TestCase):
    """Tests for the LLM tool-calling schema definitions."""

    def test_tools_schema_is_list(self):
        self.assertIsInstance(UNREALED_TOOLS, list)
        self.assertGreater(len(UNREALED_TOOLS), 0)

    def test_each_tool_has_function_definition(self):
        for tool in UNREALED_TOOLS:
            self.assertIn("type", tool)
            self.assertEqual(tool["type"], "function")
            self.assertIn("function", tool)
            self.assertIn("name", tool["function"])
            self.assertIn("parameters", tool["function"])

    def test_core_tools_present(self):
        tool_names = {t["function"]["name"] for t in UNREALED_TOOLS}
        expected = {"execute_unrealed_commands", "create_bsp_room", "spawn_actor"}
        self.assertTrue(expected.issubset(tool_names),
                        f"Missing core tools: {expected - tool_names}")


class TestNexusBridge(unittest.TestCase):
    """Tests for the .nexus Post Office integration bridge."""

    def test_nexus_bridge_initializes(self):
        nb = NexusBridge()
        self.assertIsInstance(nb.is_available, bool)

    def test_nexus_bridge_detects_nexus_dir(self):
        nb = NexusBridge()
        # On Kirk's machine, .nexus should exist at d:\projects\.nexus
        if nb.nexus_root.exists():
            self.assertTrue(nb.is_available)
        else:
            self.assertFalse(nb.is_available)

    def test_nexus_bridge_has_agent_identity(self):
        nb = NexusBridge()
        self.assertIsInstance(nb.agent_name, str)
        self.assertIsInstance(nb.agent_address, str)
        self.assertTrue(len(nb.agent_name) > 0)


class TestEngineController(unittest.TestCase):
    """Tests for the Win32 engine controller (non-destructive, no live UnrealEd needed)."""

    def setUp(self):
        self.cm = ConfigManager()
        self.ctrl = EngineController(self.cm)

    def test_system_dir_is_valid_path(self):
        self.assertIsInstance(self.ctrl.system_dir, (str, Path))
        # Should point to a System directory
        self.assertTrue(str(self.ctrl.system_dir).endswith("System"))

    def test_is_connected_returns_bool(self):
        result = self.ctrl.is_connected()
        self.assertIsInstance(result, bool)

    def test_validate_generated_map_actor_manifest(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            actor_file = Path(tmp) / "Actors.t3d"
            actor_file.write_text(
                "Begin Map\n"
                "Begin Actor Class=Engine.PlayerStart Name=StartA\n"
                "    Location=(X=0.000000,Y=0.000000,Z=50.000000)\n"
                "End Actor\n"
                "Begin Actor Class=Engine.PlayerStart Name=StartB\n"
                "    Location=(X=512.000000,Y=0.000000,Z=50.000000)\n"
                "End Actor\nEnd Map\n",
                encoding="utf-8",
            )
            report = self.ctrl.validate_generated_map(actor_file)
            self.assertTrue(report["ok"])
            self.assertEqual(report["checks"]["actors"]["player_start_count"], 2)

    def test_execute_batch_staged_stops_on_failure(self):
        original = self.ctrl.execute_command
        try:
            self.ctrl.execute_command = lambda command: {"success": command != "FAIL"}
            report = self.ctrl.execute_batch_staged(["MAP NEW", "FAIL", "FLUSH"])
            self.assertFalse(report["ok"])
            self.assertEqual(report["stage"], "world")
            self.assertEqual(len(report["results"]), 2)
        finally:
            self.ctrl.execute_command = original

    def test_validate_t3d_actor_manifest(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            actor_file = Path(tmp) / "Actors.t3d"
            actor_file.write_text(
                "Begin Map\n"
                "Begin Actor Class=Engine.PlayerStart Name=StartA\n"
                "    Location=(X=0.000000,Y=0.000000,Z=50.000000)\n"
                "End Actor\n"
                "Begin Actor Class=Engine.PlayerStart Name=StartB\n"
                "    Location=(X=512.000000,Y=0.000000,Z=50.000000)\n"
                "End Actor\nEnd Map\n",
                encoding="utf-8",
            )
            result = self.ctrl.validate_generated_map(actor_file)
            self.assertTrue(result["ok"])
            self.assertEqual(result["checks"]["actors"]["player_start_count"], 2)

    def test_validate_t3d_actor_manifest_rejects_close_starts(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            actor_file = Path(tmp) / "Actors.t3d"
            actor_file.write_text(
                "Begin Map\n"
                "Begin Actor Class=Engine.PlayerStart Name=StartA\n"
                "    Location=(X=0.000000,Y=0.000000,Z=50.000000)\n"
                "End Actor\n"
                "Begin Actor Class=Engine.PlayerStart Name=StartB\n"
                "    Location=(X=32.000000,Y=0.000000,Z=50.000000)\n"
                "End Actor\nEnd Map\n",
                encoding="utf-8",
            )
            result = self.ctrl.validate_generated_map(actor_file)
            self.assertFalse(result["ok"])
            self.assertTrue(result["checks"]["actors"]["warnings"])


# ═══════════════════════════════════════════════════════════════════════
# PHASE 2: Bot Pathing & Multimodal Vision Tests
# ═══════════════════════════════════════════════════════════════════════

from core.pathing_engine import PathingEngine
from core.vision_inspector import VisionInspector


class TestPathingEngine(unittest.TestCase):
    """Tests for the Phase 2 PathingEngine bot navigation module."""

    def setUp(self):
        self.pe = PathingEngine()

    def test_path_lattice_generates_correct_node_count(self):
        # 3x3 grid at spacing 512 in a 1024x1024 box = 9 nodes (18 commands: MOVETO + ADD)
        cmds = self.pe.generate_path_lattice(
            bounds=(-512, -512, -200, 512, 512, -200),
            spacing=512,
        )
        self.assertIsInstance(cmds, list)
        self.assertEqual(len(cmds), 18)
        actor_adds = [c for c in cmds if "ACTOR ADD CLASS=Engine.PathNode" in c]
        self.assertEqual(len(actor_adds), 9)

    def test_path_lattice_single_node(self):
        cmds = self.pe.generate_path_lattice(
            bounds=(0, 0, 0, 0, 0, 0), spacing=512
        )
        self.assertEqual(len(cmds), 2)
        self.assertIn("ACTOR ADD CLASS=Engine.PathNode", cmds[1])

    def test_perimeter_nodes_count(self):
        cmds = self.pe.generate_perimeter_nodes(
            center=(0, 0, -200), radius=1024, count=8
        )
        self.assertEqual(len(cmds), 16)
        actor_adds = [c for c in cmds if "PathNode" in c]
        self.assertEqual(len(actor_adds), 8)

    def test_jumppad_pair_generates_two_actors(self):
        cmds = self.pe.generate_jumppad_pair(
            launch_pos=(0, 0, -200),
            landing_pos=(0, 0, 400),
        )
        self.assertEqual(len(cmds), 4)

    def test_teleporter_pair_generates_two_actors(self):
        cmds = self.pe.generate_teleporter_pair(
            entry_pos=(0, 0, 0),
            exit_pos=(2000, 2000, 0),
        )
        self.assertEqual(len(cmds), 4)
        actor_adds = [c for c in cmds if "Teleporter" in c]
        self.assertEqual(len(actor_adds), 2)

    def test_lift_system_generates_three_actors(self):
        cmds = self.pe.generate_lift_system(
            bottom_pos=(0, 0, -200),
            top_pos=(0, 0, 600),
        )
        self.assertEqual(len(cmds), 6)

    def test_parse_paths_build_log_empty(self):
        result = self.pe.parse_paths_build_log([])
        self.assertEqual(result["total_nodes"], 0)
        self.assertEqual(result["paths_defined"], 0)

    def test_parse_paths_build_log_with_data(self):
        log_lines = [
            "Log: 47 navigation nodes",
            "Log: 142 paths defined",
            "Warning: 3 unreachable navigation nodes found",
        ]
        result = self.pe.parse_paths_build_log(log_lines)
        self.assertEqual(result["total_nodes"], 47)
        self.assertEqual(result["paths_defined"], 142)
        self.assertEqual(result["unreachable_nodes"], 3)
        self.assertEqual(result["reachable_nodes"], 44)

    def test_reachability_report_excellent(self):
        log = ["Log: 20 navigation nodes", "Log: 45 paths defined"]
        report = self.pe.generate_reachability_report(log, player_start_count=4)
        self.assertEqual(report["assessment"], "EXCELLENT")

    def test_reachability_report_needs_work(self):
        log = ["Log: 20 navigation nodes", "Warning: 5 unreachable"]
        report = self.pe.generate_reachability_report(log, player_start_count=4)
        self.assertEqual(report["assessment"], "NEEDS_WORK")
        self.assertTrue(len(report["recommendations"]) > 0)

    def test_fill_path_gaps_identifies_gaps(self):
        # Two nodes 1500 UU apart should need a bridge (2 cmds: MOVETO + ADD)
        nodes = [(0, 0, 0), (1500, 0, 0)]
        bridges = self.pe.fill_path_gaps(nodes, max_reachable_distance=700)
        self.assertEqual(len(bridges), 2)
        self.assertIn("750", bridges[0])  # midpoint MOVETO

    def test_fill_path_gaps_no_gaps(self):
        # Two nodes 400 UU apart should NOT need a bridge
        nodes = [(0, 0, 0), (400, 0, 0)]
        bridges = self.pe.fill_path_gaps(nodes, max_reachable_distance=700)
        self.assertEqual(len(bridges), 0)

    def test_audit_commands_include_paths_build(self):
        cmds = self.pe.generate_audit_commands()
        self.assertIn("PATHS BUILD", cmds)
        self.assertIn("MAP CHECK", cmds)

    def test_multi_level_nodes(self):
        levels = [
            ((-512, -512, 512, 512), -200),
            ((-512, -512, 512, 512), 200),
        ]
        cmds = self.pe.generate_multi_level_nodes(levels, spacing=512)
        # 3x3 per level x 2 levels = 18 nodes = 36 commands
        self.assertEqual(len(cmds), 36)


class TestVisionInspector(unittest.TestCase):
    """Tests for the Phase 2 VisionInspector module (no live UnrealEd required)."""

    def test_vision_inspector_initializes(self):
        vi = VisionInspector()
        self.assertTrue(vi.screenshots_dir.exists())

    def test_viewport_quality_detects_red_upper_surface(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow (PIL) not installed in active environment")
        vi = VisionInspector()
        image = Image.new("RGB", (20, 20), (20, 20, 20))
        for y in range(8):
            for x in range(20):
                image.putpixel((x, y), (180, 20, 20))
        report = vi.analyze_viewport_quality(image)
        self.assertFalse(report["ok"])
        self.assertIn("opaque_or_red_upper_surface", report["findings"])

    def test_reference_graph_contains_edge_profile(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow (PIL) not installed in active environment")
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            image_path = Path(tmp) / "valley.png"
            Image.new("RGB", (24, 16), (80, 100, 120)).save(image_path)
            graph = VisionInspector().reference_analyzer.build_scene_graph(image_path)
            self.assertEqual(len(graph["source"]["edge_column_profile"]), 12)
            self.assertIn("clean_edge_density", graph["source"])

    def test_viewport_quadrants_defined(self):
        from core.vision_inspector import VIEWPORT_QUADRANTS
        self.assertIn("perspective", VIEWPORT_QUADRANTS)
        self.assertIn("dynamic_light", VIEWPORT_QUADRANTS)
        self.assertIn("top", VIEWPORT_QUADRANTS)
        self.assertIn("front", VIEWPORT_QUADRANTS)
        self.assertIn("side", VIEWPORT_QUADRANTS)
        # Verify 3-top-1-bottom percentage structure
        top_box = VIEWPORT_QUADRANTS["top"]
        front_box = VIEWPORT_QUADRANTS["front"]
        side_box = VIEWPORT_QUADRANTS["side"]
        persp_box = VIEWPORT_QUADRANTS["perspective"]
        self.assertAlmostEqual(top_box[0], 0.0)
        self.assertAlmostEqual(top_box[3], 0.5)
        self.assertAlmostEqual(front_box[3], 0.5)
        self.assertAlmostEqual(side_box[3], 0.5)
        self.assertAlmostEqual(persp_box[1], 0.5)
        self.assertAlmostEqual(persp_box[2], 1.0)

    def test_capture_all_viewports_methods(self):
        vi = VisionInspector()
        self.assertTrue(hasattr(vi, "capture_all_viewports"))
        self.assertTrue(hasattr(vi, "capture_standard_quad_view"))

    def test_build_vision_context_without_window(self):
        vi = VisionInspector()
        # With an invalid hwnd, should return empty viewports
        context = vi.build_vision_context(hwnd=0, viewports=["perspective"])
        self.assertIn("viewports", context)
        # Won't capture anything since hwnd=0 is invalid
        self.assertEqual(len(context["viewports"]), 0)



class TestEngineScanner(unittest.TestCase):
    """Tests for the Universal Unreal Engine and Game Mod Auto-Discovery Engine."""

    def test_get_available_drives(self):
        from core.engine_scanner import EngineScanner
        drives = EngineScanner.get_available_drives()
        self.assertIsInstance(drives, list)
        self.assertTrue(len(drives) > 0)

    def test_inspect_directory_with_valid_ut99(self):
        import tempfile
        from core.engine_scanner import EngineScanner
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sys_dir = tmp_path / "System"
            sys_dir.mkdir()
            (sys_dir / "UnrealTournament.exe").touch()
            (sys_dir / "Botpack.u").touch()

            info = EngineScanner.inspect_directory(tmp_path)
            self.assertIsNotNone(info)
            self.assertEqual(info["id"], "ut99_goty")
            self.assertEqual(info["category"], "Base Game Engine")

    def test_inspect_mods_with_valid_utron(self):
        import tempfile
        from core.engine_scanner import EngineScanner
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sys_dir = tmp_path / "System"
            sys_dir.mkdir()
            (sys_dir / "UTron.u").touch()

            mods = EngineScanner.inspect_mods_in_directory(tmp_path)
            self.assertTrue(any(m["id"] == "ut99_utron" for m in mods))

    def test_scan_all_finds_targets(self):
        from core.engine_scanner import EngineScanner
        res = EngineScanner.scan_all()
        self.assertIsInstance(res, dict)
        # Should detect local UT99 or UT2004 installation
        self.assertTrue(len(res) > 0)


class TestUpdateEngine(unittest.TestCase):
    """Tests for the UpdateEngine auto-updater and version management module."""

    def test_current_version_string(self):
        from core.update_engine import UpdateEngine
        ver = UpdateEngine.get_current_version()
        self.assertIsInstance(ver, str)
        self.assertTrue(len(ver) > 0)

    def test_parse_semver(self):
        from core.update_engine import UpdateEngine
        self.assertEqual(UpdateEngine.parse_semver("v2.10.0"), (2, 10, 0))
        self.assertEqual(UpdateEngine.parse_semver("2.9.1"), (2, 9, 1))
        self.assertEqual(UpdateEngine.parse_semver("3.0.0-beta"), (3, 0, 0))
        self.assertTrue(UpdateEngine.parse_semver("2.11.0") > UpdateEngine.parse_semver("2.10.0"))

    def test_is_git_repository(self):
        from core.update_engine import UpdateEngine
        is_git = UpdateEngine.is_git_repository()
        self.assertIsInstance(is_git, bool)
        if (Path(__file__).parent / ".git").exists():
            self.assertTrue(is_git)
        else:
            self.assertFalse(is_git)

    def test_check_for_updates_returns_dict(self):
        from unittest.mock import patch, MagicMock
        from core.update_engine import UpdateEngine
        fake_proc = MagicMock(returncode=0, stdout="", stderr="")
        with patch("core.update_engine.subprocess.run", return_value=fake_proc), \
             patch("core.update_engine.urllib.request.urlopen", side_effect=OSError("offline")):
            res = UpdateEngine.check_for_updates(timeout=3.0)
        self.assertIsInstance(res, dict)
        self.assertIn("update_available", res)
        self.assertIn("current_version", res)
        self.assertIn("latest_version", res)


class TestLoggerAndDiagnostics(unittest.TestCase):
    """Tests for the world-class TRACE logging and crash capture system."""

    def test_trace_level_and_method(self):
        import logging
        self.assertEqual(logging.TRACE, 5)
        self.assertEqual(TRACE_LEVEL_NUM, 5)
        logger = get_logger("TestTraceLogger", "test_trace.log")
        self.assertTrue(hasattr(logger, "trace"))

    def test_log_file_written(self):
        logger = get_logger("TestFileLogger", "agent_harness.log")
        test_msg = "World-class trace logging test message"
        logger.info(test_msg)
        flush_all_logs()

        master_log = LOGS_DIR / "agent_harness.log"
        self.assertTrue(master_log.exists())
        with open(master_log, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        self.assertIn(test_msg, content)

    def test_crash_report_generation(self):
        try:
            raise ValueError("Simulated crash exception for diagnostic test")
        except ValueError as err:
            crash_file = write_crash_report(
                type(err), err, err.__traceback__, context="Unit Test Crash Test"
            )
            self.assertTrue(crash_file.exists())
            with open(crash_file, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            self.assertIn("Simulated crash exception for diagnostic test", content)
            self.assertIn("Unit Test Crash Test", content)
            self.assertIn("ENVIRONMENT DUMP", content)


class TestBootstrapDPI(unittest.TestCase):
    """Tests for the Win32 DPI awareness bootstrap (v2.15.0)."""

    def test_dpi_awareness_level_string(self):
        from core.bootstrap import get_dpi_awareness_level
        level = get_dpi_awareness_level()
        self.assertIsInstance(level, str)
        self.assertIn(
            level,
            {"per_monitor_v2", "per_monitor", "system_aware", "unavailable"},
        )

    def test_dpi_scale_factor_returns_float(self):
        from core.bootstrap import get_dpi_scale_factor
        scale = get_dpi_scale_factor(0)
        self.assertIsInstance(scale, float)
        # Scale should be at least 1.0 (96 DPI baseline)
        self.assertGreaterEqual(scale, 1.0)

    def test_dpi_scale_factor_with_invalid_hwnd(self):
        from core.bootstrap import get_dpi_scale_factor
        # An invalid hwnd should gracefully fall back to system DPI or 1.0
        scale = get_dpi_scale_factor(0xDEAD)
        self.assertIsInstance(scale, float)
        self.assertGreaterEqual(scale, 1.0)


class TestUpdateEngineResourceSafety(unittest.TestCase):
    """Tests for the UpdateEngine ResourceWarning fix (v2.15.0)."""

    def test_check_for_updates_no_resource_warning(self):
        import warnings
        from unittest.mock import patch, MagicMock
        from core.update_engine import UpdateEngine
        fake_proc = MagicMock(returncode=0, stdout="", stderr="")
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            with patch("core.update_engine.subprocess.run", return_value=fake_proc), \
                 patch("core.update_engine.urllib.request.urlopen", side_effect=OSError("offline")):
                UpdateEngine.check_for_updates(timeout=3.0)
            resource_warnings = [x for x in w if issubclass(x.category, ResourceWarning)]
            self.assertEqual(
                len(resource_warnings), 0,
                f"ResourceWarning raised during check_for_updates: {resource_warnings}",
            )

    def test_apply_update_source_uses_context_manager(self):
        """Verify apply_update's ZIP download path uses urllib.request.urlopen
        via a with-block rather than the deprecated urlretrieve."""
        import inspect
        from core.update_engine import UpdateEngine
        source = inspect.getsource(UpdateEngine.apply_update)
        # The old pattern was `urlretrieve(zip_url, ...)` — ensure it's gone
        self.assertNotIn(
            "urlretrieve",
            source,
            "apply_update still uses urlretrieve — expected urlopen with context manager",
        )
        # The new pattern should use `urlopen(req, ...)` inside a with-block
        self.assertIn("urlopen", source)


class TestTargetAndPaletteSystem(unittest.TestCase):
    """Audits the Target Engine profiles, tab mappings, and quick action Palettes."""

    def setUp(self):
        self.cm = ConfigManager()

    def test_engine_profiles_validity(self):
        profiles = self.cm.get_all_engine_profiles()
        self.assertGreaterEqual(len(profiles), 6)
        for p_id, p_data in profiles.items():
            self.assertIn("id", p_data)
            self.assertIn("name", p_data)
            self.assertIn("system_dir", p_data)

    def test_tab_map_coverage(self):
        tab_map = {
            "ut99_goty": 0,
            "ut99_chaosut": 0,
            "ut99_tacticalops": 0,
            "ut99_utron": 1,
            "ut2004": 2,
            "ut2003": 2,
            "ut2004_utron2004": 2,
        }
        for p_id in self.cm.get_all_engine_profiles():
            if p_id != "ue5":
                self.assertIn(p_id, tab_map, f"Engine {p_id} missing in palette tab map")

    def test_ut99_goty_palette_evaluation(self):
        from ui.palette_ut99_goty import get_ut99_goty_palette
        palette = get_ut99_goty_palette()
        self.assertIsInstance(palette, list)
        self.assertGreaterEqual(len(palette), 4)
        for cat in palette:
            self.assertIn("category", cat)
            for itm in cat.get("items", []):
                self.assertTrue(itm.get("title") or itm.get("name"))
                cf = itm.get("commands_factory")
                if cf:
                    cmds = cf()
                    self.assertIsInstance(cmds, list)
                    self.assertGreater(len(cmds), 0)

    def test_ut99_utron_palette_evaluation(self):
        from ui.palette_ut99_utron import get_ut99_utron_palette
        palette = get_ut99_utron_palette()
        self.assertIsInstance(palette, list)
        self.assertGreaterEqual(len(palette), 3)
        for cat in palette:
            for itm in cat.get("items", []):
                cf = itm.get("commands_factory")
                if cf:
                    cmds = cf()
                    self.assertIsInstance(cmds, list)
                    self.assertGreater(len(cmds), 0)

    def test_ut2004_palette_evaluation(self):
        from ui.palette_ut2004 import get_ut2004_palette
        palette = get_ut2004_palette()
        self.assertIsInstance(palette, list)
        self.assertGreaterEqual(len(palette), 8)
        for cat in palette:
            for itm in cat.get("items", []):
                cf = itm.get("commands_factory")
                if cf:
                    cmds = cf()
                    self.assertIsInstance(cmds, list)
                    self.assertGreater(len(cmds), 0)

    def test_ut2004_palette_vehicle_factory_safety(self):
        """Verifies no vehicle in the UT2004 palette spawns live pawns that crash USkeletalMeshInstance in editor."""
        import re
        from ui.palette_ut2004 import get_ut2004_palette
        palette = get_ut2004_palette()
        dangerous_pattern = re.compile(r"CLASS=(?:Onslaught|OnslaughtFull)\.(?:ONSHoverTank|ONSHoverBike|ONSRV|ONSPRV|ONSAttackCraft|ONSBomber|ONSPowerNode|ONSAVRiL)\b(?!(?:Factory|Pickup))")
        for cat in palette:
            for itm in cat.get("items", []):
                for cmd in itm.get("commands", []):
                    m = dangerous_pattern.search(cmd)
                    self.assertIsNone(m, f"Palette item '{itm.get('title')}' uses unsafe live vehicle/actor class: '{cmd}'")

    def test_ut2004_all_generators_preload_textures(self):
        """Verifies all UT2004 formula builders preload required texture packages via OBJ LOAD."""
        from core.formula_engine import FormulaEngine
        import tempfile
        generators = [
            FormulaEngine.generate_ut2004_tournament_colosseum,
            FormulaEngine.generate_ut2004_onslaught_canyon_outpost,
            FormulaEngine.generate_ut2004_arctic_glacier_facility,
            FormulaEngine.generate_ut2004_orbital_asteroid_mining,
            FormulaEngine.generate_ut2004_volcanic_magma_foundry,
            FormulaEngine.generate_ut2004_anubis_egyptian_temple,
            FormulaEngine.generate_ut2004_invasion_monster_arena,
            FormulaEngine.generate_ut2004_reactor_core_chamber,
            FormulaEngine.generate_ut2004_biohazard_quarantine_lab,
            FormulaEngine.generate_ut2004_fortified_forward_base,
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for gen in generators:
                cmds = gen(system_dir=Path(tmp))
                self.assertIn("MAP NEW", cmds[0])
                self.assertTrue(any(c.startswith("OBJ LOAD FILE=") for c in cmds), f"{gen.__name__} missing OBJ LOAD commands")

    def test_ut2004_navigation_nodes_have_no_duplicate_locations(self):
        """Verifies no two NavigationPoints/PlayerStarts share identical or near-identical coordinates (<50 UU)."""
        from core.formula_engine import FormulaEngine
        import tempfile
        import re
        generators = [
            FormulaEngine.generate_ut2004_tournament_colosseum,
            FormulaEngine.generate_ut2004_onslaught_canyon_outpost,
            FormulaEngine.generate_ut2004_arctic_glacier_facility,
            FormulaEngine.generate_ut2004_orbital_asteroid_mining,
            FormulaEngine.generate_ut2004_volcanic_magma_foundry,
            FormulaEngine.generate_ut2004_anubis_egyptian_temple,
            FormulaEngine.generate_ut2004_invasion_monster_arena,
            FormulaEngine.generate_ut2004_reactor_core_chamber,
            FormulaEngine.generate_ut2004_biohazard_quarantine_lab,
            FormulaEngine.generate_ut2004_fortified_forward_base,
        ]
        loc_pattern = re.compile(r"Location=\(X=([-\d.]+),Y=([-\d.]+),Z=([-\d.]+)\)")
        with tempfile.TemporaryDirectory() as tmp:
            for gen in generators:
                gen(system_dir=Path(tmp))
                for t3d in Path(tmp).glob("*.t3d"):
                    content = t3d.read_text(encoding="utf-8")
                    actors = content.split("Begin Actor")
                    nav_locs = []
                    for act in actors:
                        if any(k in act for k in ["PathNode", "PlayerStart", "JumpPad", "RoadPathNode", "FlyingPathNode"]):
                            m = loc_pattern.search(act)
                            if m:
                                x, y, z = float(m.group(1)), float(m.group(2)), float(m.group(3))
                                for (ox, oy, oz) in nav_locs:
                                    dist = ((x - ox)**2 + (y - oy)**2 + (z - oz)**2)**0.5
                                    self.assertGreater(dist, 10.0, f"Generator {gen.__name__} produced overlapping nav nodes in {t3d.name} at ({x}, {y}, {z}) vs ({ox}, {oy}, {oz})")
                                nav_locs.append((x, y, z))

    def test_tools_schema_detail_level_presence(self):
        tool_names = {t["function"]["name"]: t["function"] for t in UNREALED_TOOLS}
        self.assertIn("build_tournament_arena", tool_names)
        self.assertIn("detail_level", tool_names["build_tournament_arena"]["parameters"]["properties"])
        self.assertIn("build_unreal1_sanctuary", tool_names)
        self.assertIn("build_outdoor_world", tool_names)


class TestFormulaEngineUltraGeometry(unittest.TestCase):
    """Tests for the Ultra Geometry Detail Engine, Semi-Solid Brushes, and Unreal 1 RPG generators."""

    def test_detail_presets_structure(self):
        from core.formula_engine import DETAIL_PRESETS
        self.assertIn("standard", DETAIL_PRESETS)
        self.assertIn("high", DETAIL_PRESETS)
        self.assertIn("ultra", DETAIL_PRESETS)
        self.assertEqual(DETAIL_PRESETS["ultra"]["pillar_sides"], 32)
        self.assertEqual(DETAIL_PRESETS["ultra"]["tower_sides"], 24)
        self.assertTrue(DETAIL_PRESETS["ultra"]["semisolid_decoration"])
        self.assertTrue(DETAIL_PRESETS["ultra"]["rich_story_elements"])

    def test_primitive_shapes_generate_polylists(self):
        from core.formula_engine import _generate_brush_polylist_t3d
        shapes = ["BeveledBox", "Arch", "Buttress", "TrimStrip", "Cylinder", "HexColumn"]
        for s in shapes:
            t3d = _generate_brush_polylist_t3d((256.0, 256.0, 256.0), shape=s, sides=12)
            self.assertIn("Begin PolyList", t3d)
            self.assertIn("End PolyList", t3d)
            self.assertIn("Vertex", t3d)

    def test_semisolid_flag_output(self):
        from core.formula_engine import _generate_brush_polylist_t3d
        t3d_solid = _generate_brush_polylist_t3d((128.0, 128.0, 128.0), shape="Box", is_semisolid=False)
        t3d_semi = _generate_brush_polylist_t3d((128.0, 128.0, 128.0), shape="Box", is_semisolid=True)
        self.assertNotIn("Flags=32", t3d_solid)
        self.assertIn("Flags=32", t3d_semi)

    def test_unreal1_sp_sanctuary_generation(self):
        cmds = FormulaEngine.generate_unreal1_sp_sanctuary(detail_level="ultra")
        self.assertIsInstance(cmds, list)
        self.assertGreater(len(cmds), 15)
        cmd_str = "\n".join(cmds)
        self.assertIn("MAP NEW", cmd_str)
        self.assertIn("MAP REBUILD", cmd_str)
        self.assertIn("NaliCast", cmd_str)

    def test_verdant_mountain_valley_ultra_generation(self):
        cmds = FormulaEngine.generate_ut99_verdant_mountain_valley(detail_level="ultra")
        self.assertIsInstance(cmds, list)
        self.assertGreater(len(cmds), 20)
        cmd_str = "\n".join(cmds)
        self.assertIn("BridgeArchRib.t3d", cmd_str)
        self.assertIn("CastleButtress.t3d", cmd_str)

    def test_verdant_valley_ultra_contains_world_detail_layers(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = FormulaEngine.generate_ut99_verdant_mountain_valley(
                system_dir=Path(tmp), detail_level="ultra"
            )
            command_text = "\n".join(cmds)
            for asset in [
                "ValleyRockTerrace.t3d", "CastleMerlon.t3d", "CastleWindowFrame.t3d",
                "BridgeStonePier.t3d", "RiverSurface.t3d", "WaterfallSheet.t3d",
            ]:
                self.assertIn(asset, command_text)
                self.assertTrue((Path(tmp) / asset).exists())

            actors = (Path(tmp) / "ValleyActors.t3d").read_text(encoding="utf-8")
            self.assertGreaterEqual(actors.count("Class=Engine.PathNode"), 50)
            self.assertGreaterEqual(actors.count("Name=TreeDetail"), 16)
            self.assertGreaterEqual(actors.count("Name=FernDetail"), 8)
            self.assertIn("CastleWindowGlowL", actors)
            self.assertIn("RiverBounceNorth", actors)

    def test_verdant_valley_runtime_safety_assets(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = FormulaEngine.generate_ut99_verdant_mountain_valley(system_dir=Path(tmp), detail_level="ultra")
            command_text = "\n".join(cmds)
            self.assertIn("ValleySkyOpening.t3d", command_text)
            self.assertIn("CastleBattleTowerInterior.t3d", command_text)
            self.assertIn("CastleTowerTopPlatform.t3d", command_text)
            actors = (Path(tmp) / "ValleyActors.t3d").read_text(encoding="utf-8")
            self.assertIn("PlayerStart3", actors)
            self.assertIn("X=1024.000000,Y=1536.000000,Z=-960.000000", actors)

    def test_scene_graph_layout_drives_macro_coordinates(self):
        graph = {
            "landmarks": [
                {"id": "river_axis", "bounds": {"left": 0.40, "top": 0.30, "right": 0.60, "bottom": 0.90}},
                {"id": "east_fortress_mass", "bounds": {"left": 0.70, "top": 0.20, "right": 0.90, "bottom": 0.50}},
                {"id": "west_cliff_mass", "bounds": {"left": 0.00, "top": 0.20, "right": 0.30, "bottom": 0.70}},
            ]
        }
        layout = FormulaEngine.valley_layout_from_scene_graph(graph)
        self.assertLess(layout["west_cliff"][0], 0)
        self.assertGreater(layout["castle"][0], 0)
        self.assertAlmostEqual(layout["river"][0], 0, delta=1)

    def test_reference_valley_blockout_consumes_scene_graph(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            graph = {"landmarks": [
                {"id": "river_axis", "bounds": {"left": 0.45, "top": 0.30, "right": 0.55, "bottom": 0.90}},
                {"id": "east_fortress_mass", "bounds": {"left": 0.70, "top": 0.20, "right": 0.90, "bottom": 0.50}},
                {"id": "west_cliff_mass", "bounds": {"left": 0.00, "top": 0.20, "right": 0.30, "bottom": 0.70}},
            ]}
            cmds = FormulaEngine.generate_ut99_verdant_mountain_valley(
                system_dir=Path(tmp), detail_level="standard", scene_graph=graph
            )
            command_text = "\n".join(cmds)
            self.assertIn("ValleyReferenceMacro.t3d", command_text)
            self.assertIn("ValleyReferenceCastleMass.t3d", command_text)
            self.assertIn("ValleyReferenceRiverChannel.t3d", command_text)

    def test_verdant_valley_standard_avoids_optional_detail_brushes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cmds = FormulaEngine.generate_ut99_verdant_mountain_valley(
                system_dir=Path(tmp), detail_level="standard"
            )
            command_text = "\n".join(cmds)
            self.assertNotIn("ValleyRockTerrace.t3d", command_text)
            self.assertNotIn("RiverSurface.t3d", command_text)

    def test_tournament_arena_ultra_vs_standard(self):
        cmds_standard = FormulaEngine.generate_ut99_tournament_arena(detail_level="standard")
        cmds_ultra = FormulaEngine.generate_ut99_tournament_arena(detail_level="ultra")
        # Ultra adds fluted semi-solid columns, perimeter moldings, crown cornices, and alcoves (56 vs 26 commands)
        self.assertGreater(len(cmds_ultra), len(cmds_standard))
        self.assertGreaterEqual(len(cmds_ultra), 50)
        self.assertLessEqual(len(cmds_standard), 30)

    def test_ut2004_verdant_mountain_valley_generation(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cmds = FormulaEngine.generate_ut2004_verdant_mountain_valley(system_dir=tmp_path, detail_level="ultra")
            self.assertIsInstance(cmds, list)
            self.assertGreaterEqual(len(cmds), 10)
            cmd_str = "\n".join(cmds)
            self.assertIn("MAP NEW", cmd_str)
            self.assertIn("AbaddonTerrain", cmd_str)
            self.assertIn("AbaddonArchitecture", cmd_str)
            self.assertIn("HumanoidArchitecture", cmd_str)
            self.assertIn("PATHS DEFINE", cmd_str)
            self.assertIn("MAP REBUILD", cmd_str)
            self.assertIn("UT2k4_ValleyActors.t3d", cmd_str)
            self.assertIn("CAMERA MOVETO", cmd_str)

            # 1. Verify Complete Monolithic T3D Map File
            complete_map_path = tmp_path / "UT2k4_ValleyFortress_Complete.t3d"
            self.assertTrue(complete_map_path.exists())
            map_content = complete_map_path.read_text(encoding="utf-8")
            self.assertGreater(len(map_content), 100000)

            # 2. Verify Builder Brush (Actors(1) - UnLevel.h Line 507) and CSG Operations in monolithic map
            self.assertIn("Begin Actor Class=Brush Name=Brush0", map_content)
            self.assertIn("CsgOper=CSG_Active", map_content)
            self.assertIn("Brush=Model'Brush0_Model'", map_content)
            self.assertIn("Begin Actor Class=Brush Name=ValleySkybox", map_content)
            self.assertIn("Brush=Model'ValleySkybox_Model'", map_content)
            self.assertIn("Begin Actor Class=Brush Name=ValleyMain", map_content)
            self.assertIn("Begin Actor Class=Brush Name=ValleySkyOpening", map_content)
            self.assertIn("Begin Actor Class=Brush Name=RiverGorge", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CastleBluffBase", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CliffSkirt", map_content)
            self.assertIn("Begin Actor Class=Brush Name=TerrainRamp_W", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CastleKeepBastion", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CastleGreatHall", map_content)
            self.assertIn("Begin Actor Class=Brush Name=TowerNW", map_content)
            self.assertIn("Begin Actor Class=Brush Name=TowerNW_Inner", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CitadelSpire", map_content)
            self.assertIn("Begin Actor Class=Brush Name=LowerStoneBridge", map_content)
            self.assertIn("Begin Actor Class=Brush Name=UpperDrawbridge", map_content)
            self.assertIn("Begin Actor Class=Brush Name=MountainLookout", map_content)

            # 3. Verify FakeBackdrop flags and translucent flags in monolithic map
            self.assertIn("Flags=4194432", map_content)
            self.assertIn("Flags=36", map_content)

            # 4. Verify Semi-Solid Decorative Brushes in monolithic map
            self.assertIn("Begin Actor Class=Brush Name=RockTerrace_N", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CastleButtress_N", map_content)
            self.assertIn("Begin Actor Class=Brush Name=CastleMerlon_NW", map_content)
            self.assertIn("Begin Actor Class=Brush Name=BridgeStonePier", map_content)
            self.assertIn("Begin Actor Class=Brush Name=BridgeArchRib", map_content)
            self.assertIn("Begin Actor Class=Brush Name=WaterfallSheet_Upper", map_content)
            self.assertIn("Begin Actor Class=Brush Name=RiverSurface", map_content)

            # 5. Verify Gameplay Actors, Pickups, Weapons & Navigation
            self.assertIn("XGame.xDeathMatch", map_content)
            self.assertIn("XWeapons.ShockRiflePickup", map_content)
            self.assertIn("XWeapons.FlakCannonPickup", map_content)
            self.assertIn("XWeapons.RocketLauncherPickup", map_content)
            self.assertIn("XPickups.SuperShieldPack", map_content)
            self.assertIn("XPickups.xJumpPad", map_content)
            self.assertGreaterEqual(map_content.count("Class=Engine.PathNode"), 20)
            self.assertGreaterEqual(map_content.count("Class=Engine.PlayerStart"), 8)



class TestMemoryEngine(unittest.TestCase):
    """Tests for the SQLite Persistent Memory, Wisdom Recorder, and Dynamic RAG Engine."""

    def setUp(self):
        import tempfile
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_db = Path(self.tmp_dir.name) / "test_memory.db"
        from core.memory_engine import MemoryEngine
        self.memory = MemoryEngine(db_path=str(self.tmp_db))

    def tearDown(self):
        self.memory = None
        import gc
        gc.collect()
        try:
            self.tmp_dir.cleanup()
        except Exception:
            pass

    def test_database_initialization_and_seeding(self):
        wisdom = self.memory.query_wisdom("", limit=50)
        self.assertGreaterEqual(len(wisdom), 5)
        titles = [w["title"] for w in wisdom]
        self.assertTrue(any("Watertight Brush" in t for t in titles))
        self.assertTrue(any("UT2004 Navigation" in t for t in titles))
        self.assertTrue(any("UnLevel.h Actors(1)" in t for t in titles))

    def test_record_and_query_wisdom(self):
        ok = self.memory.record_wisdom(
            category="custom_test",
            title="Custom Lighting Philosophy",
            content="Use amber key lights at hue 32 with violet shadows at hue 210.",
            tags="lighting,philosophy,colors",
        )
        self.assertTrue(ok)

        results = self.memory.query_wisdom("lighting amber", limit=5)
        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Custom Lighting Philosophy")

    def test_record_and_get_build_telemetry(self):
        ok = self.memory.record_build_event(
            engine_id="ut99_goty",
            build_type="Verdant Mountain Valley",
            command_count=42,
            entity_count=28,
            details="Successfully synthesized valley fortress with 20 path nodes."
        )
        self.assertTrue(ok)

        recent = self.memory.get_recent_builds(limit=5)
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0]["engine_id"], "ut99_goty")
        self.assertEqual(recent[0]["command_count"], 42)

    def test_knowledge_base_indexing_and_search(self):
        docs_dir = Path(__file__).resolve().parent / "docs"
        if docs_dir.exists():
            count = self.memory.index_documentation_directory(str(docs_dir))
            self.assertGreater(count, 0)

            results = self.memory.search_knowledge_base("UnrealScript syntax", limit=3)
            self.assertIsInstance(results, list)

    def test_build_augmented_context(self):
        ctx = self.memory.build_augmented_context("How do I build lights and path nodes?", "ut99_goty")
        self.assertIsInstance(ctx, str)
        self.assertIn("RETRIEVED ARCHITECTURAL WISDOM", ctx)


class TestLLMNativeToolFormatters(unittest.TestCase):
    """Tests for multi-provider native tool schema formatting."""

    def test_gemini_schema_formatter(self):
        from core.llm_engine import _tools_to_gemini_schema
        from core.tools_schema import UNREALED_TOOLS

        gemini_tools = _tools_to_gemini_schema(UNREALED_TOOLS)
        self.assertIsInstance(gemini_tools, list)
        self.assertEqual(len(gemini_tools), 1)
        self.assertIn("functionDeclarations", gemini_tools[0])

        decls = gemini_tools[0]["functionDeclarations"]
        self.assertGreater(len(decls), 5)
        names = [d["name"] for d in decls]
        self.assertIn("execute_unrealed_commands", names)
        self.assertIn("build_outdoor_world", names)
        self.assertIn("build_tournament_arena", names)

    def test_anthropic_schema_formatter(self):
        from core.llm_engine import _tools_to_anthropic_schema
        from core.tools_schema import UNREALED_TOOLS

        claude_tools = _tools_to_anthropic_schema(UNREALED_TOOLS)
        self.assertIsInstance(claude_tools, list)
        self.assertGreater(len(claude_tools), 5)

        for ct in claude_tools:
            self.assertIn("name", ct)
            self.assertIn("description", ct)
            self.assertIn("input_schema", ct)


class TestMindSynthesizer(unittest.TestCase):
    """Tests for the SOTA Mind-to-World Neuro-Symbolic Synthesizer."""

    def test_intent_analysis(self):
        from core.mind_synthesizer import MindSynthesizer
        intent = MindSynthesizer.analyze_design_intent("Huge ancient gothic temple with snipers and jump pads")
        self.assertEqual(intent["theme"], "ancient")
        self.assertEqual(intent["scale"], "large")
        self.assertTrue(intent["has_jump_pad"])
        self.assertTrue(intent["has_sniper_perch"])

    def test_synthesize_level_from_mind(self):
        from core.mind_synthesizer import MindSynthesizer
        cmds = MindSynthesizer.synthesize_level_from_mind("Cybernetic neon combat arena with central dais")
        self.assertIsInstance(cmds, list)
        self.assertGreater(len(cmds), 10)
        cmd_str = "\n".join(cmds)
        self.assertIn("MAP NEW", cmd_str)
        self.assertIn("OBJ LOAD", cmd_str)
        self.assertIn("BRUSH SUBTRACT", cmd_str)
        self.assertIn("MAP REBUILD", cmd_str)

    def test_generate_procedural_compound(self):
        from core.mind_synthesizer import MindSynthesizer
        cmds = MindSynthesizer.generate_procedural_compound(room_count=3)
        self.assertIsInstance(cmds, list)
        self.assertGreater(len(cmds), 12)
        cmd_str = "\n".join(cmds)
        self.assertIn("HubRoom.t3d", cmd_str)
        self.assertIn("EastRoom.t3d", cmd_str)
        self.assertIn("WestRoom.t3d", cmd_str)


class TestSkillGenesis(unittest.TestCase):
    """Tests for lifelong autonomous skill discovery and registration."""

    def setUp(self):
        import tempfile
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_db = Path(self.tmp_dir.name) / "test_skills.db"
        from core.memory_engine import MemoryEngine
        from core.skill_genesis import SkillGenesis
        self.memory = MemoryEngine(db_path=str(self.tmp_db))
        self.genesis = SkillGenesis(self.memory)

    def tearDown(self):
        self.memory = None
        self.genesis = None
        import gc
        gc.collect()
        try:
            self.tmp_dir.cleanup()
        except Exception:
            pass

    def test_distill_and_list_skills(self):
        ok = self.genesis.distill_and_register_skill(
            skill_name="TestCathedralVault",
            category="geometry",
            description="Vaulted cathedral ceiling with fluted buttresses.",
            parameters={"vault_height": 1024, "arch_radius": 512},
            command_template=["BRUSH IMPORT FILE=Vault.t3d", "BRUSH SUBTRACT"],
            tags="cathedral,vault,gothic",
        )
        self.assertTrue(ok)

        skills = self.genesis.list_learned_skills()
        self.assertGreaterEqual(len(skills), 1)
        self.assertTrue(any(s["skill_name"] == "TestCathedralVault" for s in skills))

    def test_seeded_standard_skills(self):
        skills = self.genesis.list_learned_skills()
        names = [s["skill_name"] for s in skills]
        self.assertIn("unrealed_viewport_setup", names)
        self.assertIn("valley_fortress_synthesis", names)

    def test_record_skill_training_event(self):
        ok = self.genesis.record_skill_training_event(
            skill_name="unrealed_viewport_setup",
            build_id="build_test_001",
            success=True,
            metrics={"alignment_verified": True},
        )
        self.assertTrue(ok)
        nodes = self.memory.query_graph("build_test_001")
        self.assertGreaterEqual(len(nodes), 1)

    def test_procedural_technology_graph_nodes_seeded(self):
        pcg_node = self.memory.query_graph("procedural:pcg_csg_stack")
        self.assertGreaterEqual(len(pcg_node), 1)
        math_node = self.memory.query_graph("procedural:watertight_bsp_math")
        self.assertGreaterEqual(len(math_node), 1)
        terrain_node = self.memory.query_graph("procedural:stepped_terrain_heightfield")
        self.assertGreaterEqual(len(terrain_node), 1)
        lighting_node = self.memory.query_graph("procedural:atmospheric_radiosity_lighting")
        self.assertGreaterEqual(len(lighting_node), 1)

    def test_learning_engine_procedural_curriculum(self):
        from core.learning_engine import LearningEngine
        le = LearningEngine(self.memory)
        tutorials = le.get_all_entries_by_category("tutorials")
        self.assertTrue(any("Hierarchical Procedural CSG Stack" in t["title"] for t in tutorials))
        self.assertTrue(any("Procedural Heightfield" in t["title"] for t in tutorials))




class TestUnrealWizardBuilder(unittest.TestCase):
    """Tests for the Unreal Architect Wizard Builder dual-mode generator."""

    def test_unreal1_campaign_level_generation(self):
        import tempfile
        from core.wizard_builder import UnrealWizardBuilder
        with tempfile.TemporaryDirectory() as td:
            cmds = UnrealWizardBuilder.build_unreal1_rpg_campaign_level(
                preset_key="chizra_temple",
                system_dir=Path(td),
                include_secret_crypt=True,
                detail_level="ultra",
            )
            self.assertIsInstance(cmds, list)
            self.assertGreater(len(cmds), 15)
            cmd_str = "\n".join(cmds)
            self.assertIn("MAP NEW", cmd_str)
            self.assertIn("WizNave.t3d", cmd_str)
            self.assertIn("WizActors.t3d", cmd_str)
            self.assertIn("MAP REBUILD", cmd_str)

    def test_inject_wing_into_existing_map(self):
        import tempfile
        from core.wizard_builder import UnrealWizardBuilder
        with tempfile.TemporaryDirectory() as td:
            cmds = UnrealWizardBuilder.inject_wing_into_existing_map(
                anchor_location=(1000.0, 500.0, 0.0),
                wing_type="secret_crypt",
                direction="North",
                system_dir=Path(td),
            )
            self.assertIsInstance(cmds, list)
            self.assertGreater(len(cmds), 8)
            cmd_str = "\n".join(cmds)
            # Injection MUST NOT wipe the existing map with MAP NEW
            self.assertNotIn("MAP NEW", cmd_str)
            self.assertIn("InjectHall.t3d", cmd_str)
            self.assertIn("InjectWing.t3d", cmd_str)
            self.assertIn("MAP REBUILD", cmd_str)


class TestLearningEngine(unittest.TestCase):
    """Tests for the Unreal Academy research and learning ingestion engine."""

    def setUp(self):
        import tempfile
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_db = Path(self.tmp_dir.name) / "test_academy.db"
        from core.memory_engine import MemoryEngine
        from core.learning_engine import LearningEngine
        self.memory = MemoryEngine(db_path=str(self.tmp_db))
        self.academy = LearningEngine(self.memory)

    def tearDown(self):
        self.memory = None
        self.academy = None
        import gc
        gc.collect()
        try:
            self.tmp_dir.cleanup()
        except Exception:
            pass

    def test_academy_seeding_and_categories(self):
        entries = self.academy.get_all_entries_by_category("artistic_illusions_fx")
        self.assertGreaterEqual(len(entries), 2)
        titles = [e["title"] for e in entries]
        self.assertTrue(any("Skybox" in t or "Mirror" in t or "Light" in t for t in titles))

    def test_ingest_knowledge_entry(self):
        ok = self.academy.ingest_knowledge_entry(
            category="tips_and_tricks",
            title="Custom Lens Flare Trigger",
            summary="Attaching LensFlare sprites to ceiling light actors for dramatic bloom.",
            engine_target="UE1 / UT99",
            step_by_step=["1. Spawn Engine.Light", "2. Set bSpecialLit=True", "3. Add LensFlare sprite"],
            technical_trick="Ensure actor is within player FOV to avoid rendering overhead.",
            tags="lighting,bloom,lensflare",
        )
        self.assertTrue(ok)

        results = self.academy.query_academy("Lens Flare")
        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Custom Lens Flare Trigger")

    def test_classic_map_deconstructions_available(self):
        maps = self.academy.get_all_entries_by_category("classic_map_deconstructions")
        self.assertGreaterEqual(len(maps), 2)
        titles = [m["title"] for m in maps]
        self.assertTrue(any("Face" in t or "Deck" in t for t in titles))


class TestUKSUniversalKnowledgeSystem(unittest.TestCase):
    """Verifies the Universal Knowledge System (UKS) cognitive graph memory, ontologies, and reasoning."""

    def setUp(self):
        import tempfile
        self.tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmp_dir.name) / "test_uks.db"
        self.memory = MemoryEngine(db_path=str(db_path))

    def tearDown(self):
        import gc
        gc.collect()
        try:
            self.tmp_dir.cleanup()
        except Exception:
            pass

    def test_uks_seeding_completeness(self):
        """Verifies that the foundational UKS ontology is fully seeded across all 4 core pillars."""
        doric = self.memory.uks_get_concept("uks:arch:doric_order")
        self.assertIsNotNone(doric)
        self.assertEqual(doric["node_type"], "architecture")
        self.assertIn("uks:arch:classical_order", doric["parents"])

        gothic = self.memory.uks_get_concept("uks:arch:pointed_arch")
        self.assertIsNotNone(gothic)
        self.assertIn("uks:arch:gothic_grammar", gothic["parents"])

        bsp_math = self.memory.uks_get_concept("uks:3d:csg_bsp_math")
        self.assertIsNotNone(bsp_math)
        self.assertIn("Ax + By + Cz + D = 0", bsp_math["attributes"].get("plane_equation", ""))

        utx_pkg = self.memory.uks_get_concept("uks:mat:utx_package_architecture")
        self.assertIsNotNone(utx_pkg)
        self.assertIn("GenEarth.utx", utx_pkg["attributes"].get("canonical_packages", []))

        semisolid = self.memory.uks_get_concept("uks:ued:semisolid_brush")
        self.assertIsNotNone(semisolid)
        self.assertEqual(semisolid["attributes"].get("flags"), 32)

    def test_uks_register_and_get_concept(self):
        """Tests registering a new concept with attributes and relations."""
        ok = self.memory.uks_register_concept(
            concept_id="test:fortress:keep_sanctuary",
            category="architecture",
            label="Sanctuary Inner Keep",
            attributes={"clearance_uu": 512, "lighting": "LE_TorchWaver"},
            parents=["uks:arch:medieval_fortress"],
            relations=[("illuminated_by", "procedural:atmospheric_radiosity_lighting", {"intensity": "high"})],
        )
        self.assertTrue(ok)

        concept = self.memory.uks_get_concept("test:fortress:keep_sanctuary")
        self.assertIsNotNone(concept)
        self.assertEqual(concept["label"], "Sanctuary Inner Keep")
        self.assertEqual(concept["attributes"]["clearance_uu"], 512)
        self.assertIn("uks:arch:medieval_fortress", concept["parents"])

    def test_uks_property_inheritance(self):
        """Tests hierarchical attribute inheritance via subclass_of links."""
        self.memory.uks_register_concept(
            concept_id="test:pillar:corinthian_fluted",
            category="architecture",
            label="Fluted Corinthian Pillar",
            attributes={"flute_segments": 16, "custom_color": "gold"},
            parents=["uks:arch:corinthian_order"],
        )

        inherited = self.memory.uks_infer_properties("test:pillar:corinthian_fluted")
        self.assertIn("flute_segments", inherited)
        self.assertIn("column_ratio", inherited)
        self.assertEqual(inherited["column_ratio"], "1:10")

    def test_uks_graph_traversal(self):
        """Tests breadth-first multi-hop graph traversal around a concept."""
        subgraph = self.memory.uks_traverse_graph("uks:arch:gothic_grammar", max_depth=2)
        self.assertGreaterEqual(subgraph["node_count"], 3)
        self.assertGreaterEqual(subgraph["edge_count"], 2)
        node_ids = [n["id"] for n in subgraph["nodes"]]
        self.assertIn("uks:arch:pointed_arch", node_ids)

    def test_uks_constraint_validation(self):
        """Tests architectural constraint validation against 75% budget, coplanarity, and skybox flags."""
        bad_props = {
            "brush_count": 450,
            "actor_count": 600,
            "coplanar": False,
            "floor_offset_uu": 10,
            "is_outdoor": True,
            "fake_backdrop": False,
        }
        report = self.memory.uks_validate_constraints("room_generation", bad_props)
        self.assertFalse(report["valid"])
        self.assertGreaterEqual(len(report["violations"]), 4)
        self.assertGreaterEqual(len(report["recommendations"]), 4)

        good_props = {
            "brush_count": 80,
            "actor_count": 120,
            "coplanar": True,
            "floor_offset_uu": 30,
            "is_outdoor": True,
            "fake_backdrop": True,
        }
        good_report = self.memory.uks_validate_constraints("room_generation", good_props)
        self.assertTrue(good_report["valid"])
        self.assertEqual(len(good_report["violations"]), 0)

    def test_uks_jsonld_export(self):
        """Tests JSON-LD semantic export of the UKS knowledge graph."""
        jsonld = self.memory.uks_export_jsonld(category_filter="architecture")
        self.assertIn("@context", jsonld)
        self.assertIn("@graph", jsonld)
        self.assertGreater(len(jsonld["@graph"]), 5)


class TestThreeWorld3DPrinterSuite(unittest.TestCase):
    """End-to-end audit verification for The Valley, Moonbase, Desert, and the 3D-Printer pipeline."""

    DEPRECATED_TEXTURES = (
        "ShaneSky.DaySky1",
        "ShaneSky.Stars1",
        "GenEarth.Cble1",
        "GenEarth.Water1",
        "GenFluid.water2",
        "NaliCast.Bwood",
        "Basicrok2",
        "Ceiling3",
        "COLUMN3",
        "mlbPipeWall7TES",
    )

    def _make_controller(self, tmp_dir: Path):
        from core.config_manager import ConfigManager
        from core.engine_controller import EngineController
        ctrl = EngineController(ConfigManager())
        ctrl.system_dir = tmp_dir
        ctrl.script_file = tmp_dir / "AgentExec.txt"
        return ctrl

    def test_valley_fortress_watertight_and_complete_t3d(self):
        import tempfile
        from core.formula_engine import FormulaEngine
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cmds = FormulaEngine.generate_ut99_valley_fortress(system_dir=tmp)
            cmd_text = "\n".join(cmds)
            self.assertIn("ShaneDay", cmd_text)

            complete = tmp / "ValleyFortress_Complete.t3d"
            self.assertTrue(complete.exists())
            self.assertTrue((tmp / "ValleyActors.t3d").exists())
            self.assertTrue((tmp / "ValleyRockTerrace.t3d").exists())

            complete_text = complete.read_text(encoding="utf-8")
            self.assertIn("LowerStoneBridgeArchCut", complete_text)
            self.assertIn("WestCausewayShoulder", complete_text)
            for bad_tex in self.DEPRECATED_TEXTURES:
                self.assertNotIn(bad_tex, complete_text)
                self.assertNotIn(bad_tex, cmd_text)

            ctrl = self._make_controller(tmp)
            report = ctrl.validate_t3d_geometry_watertight(complete)
            self.assertTrue(report["ok"], f"Valley T3D failed watertight check: {report}")
            self.assertTrue(report["watertight"])
            self.assertLessEqual(report["max_vertices_seen"], 12)
            self.assertGreater(report["brush_count"], 10)

    def test_moonbase_crater_watertight_and_complete_t3d(self):
        import tempfile
        from core.formula_engine import FormulaEngine
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cmds = FormulaEngine.generate_ut99_moonbase_crater(system_dir=tmp)
            cmd_text = "\n".join(cmds)
            complete = tmp / "MoonbaseCrater_Complete.t3d"
            self.assertTrue(complete.exists())
            self.assertTrue((tmp / "AsteroidActors.t3d").exists())
            self.assertTrue((tmp / "CommRelayDais.t3d").exists())

            complete_text = complete.read_text(encoding="utf-8")
            self.assertIn("CommandHubDome", complete_text)
            for bad_tex in self.DEPRECATED_TEXTURES:
                self.assertNotIn(bad_tex, complete_text)
                self.assertNotIn(bad_tex, cmd_text)
            self.assertIn("SpaceFX.nebula3", complete_text)
            self.assertIn("ShaneSky.STARS", complete_text)

            ctrl = self._make_controller(tmp)
            report = ctrl.validate_t3d_geometry_watertight(complete)
            self.assertTrue(report["ok"], f"Moonbase T3D failed watertight check: {report}")
            self.assertTrue(report["watertight"])
            self.assertLessEqual(report["max_vertices_seen"], 16)

    def test_desert_ruins_watertight_and_complete_t3d(self):
        import tempfile
        from core.formula_engine import FormulaEngine
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cmds = FormulaEngine.generate_ut99_desert_ruins(system_dir=tmp)
            cmd_text = "\n".join(cmds)
            complete = tmp / "DesertRuins_Complete.t3d"
            self.assertTrue(complete.exists())
            self.assertTrue((tmp / "DesertActors.t3d").exists())

            complete_text = complete.read_text(encoding="utf-8")
            for bad_tex in self.DEPRECATED_TEXTURES:
                self.assertNotIn(bad_tex, complete_text)
                self.assertNotIn(bad_tex, cmd_text)
            self.assertIn("Ancient.Deco.COLUMN2A", complete_text)
            self.assertIn("GenFluid.Water.Water1", complete_text)

            ctrl = self._make_controller(tmp)
            report = ctrl.validate_t3d_geometry_watertight(complete)
            self.assertTrue(report["ok"], f"Desert T3D failed watertight check: {report}")
            self.assertTrue(report["watertight"])
            self.assertLessEqual(report["max_vertices_seen"], 12)

    def test_3d_printer_repair_and_self_heal_loop(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            broken = tmp / "Broken_Complete.t3d"
            broken.write_text(
                "\n".join([
                    "Begin Map",
                    "   Begin Actor Class=Brush Name=BrokenBox",
                    "      Begin Brush Name=Model1",
                    "         Begin PolyList",
                    "            Begin Polygon Texture=ShaneSky.DaySky1 Flags=0",
                    "               Origin   +00000.000000,+00000.000000,+00064.000000",
                    "               Normal   +00000.000000,+00000.000000,+00009.000000",
                    "               TextureU +00001.000000,+00000.000000,+00000.000000",
                    "               TextureV +00000.000000,-00001.000000,+00000.000000",
                    "               Vertex   -00064.000000,-00064.000000,+00064.000000",
                    "               Vertex   +00064.000000,-00064.000000,+00064.000000",
                    "               Vertex   +00064.000000,-00064.000000,+00064.000000",
                    "               Vertex   +00064.000000,+00064.000000,+00064.000000",
                    "               Vertex   -00064.000000,+00064.000000,+00064.000000",
                    "            End Polygon",
                    "         End PolyList",
                    "      End Brush",
                    "   End Actor",
                    "End Map",
                ]),
                encoding="utf-8",
            )
            ctrl = self._make_controller(tmp)
            bad_report = ctrl.validate_t3d_geometry_watertight(broken)
            self.assertFalse(bad_report["ok"])
            self.assertIn("ShaneSky.DaySky1", bad_report["deprecated_textures"])

            heal = ctrl.verify_and_self_heal_build([broken], max_passes=2)
            self.assertTrue(heal["ok"], f"Self-heal failed: {heal}")

            healed_report = ctrl.validate_t3d_geometry_watertight(broken)
            self.assertTrue(healed_report["ok"])
            self.assertTrue(healed_report["watertight"])
            self.assertIn("ShaneDay.Daysky", broken.read_text(encoding="utf-8"))

            complete_marker = tmp / "ValleyFortress_Complete.t3d"
            complete_marker.write_text("Begin Map\nEnd Map\n", encoding="utf-8")
            collapsed = ctrl._collapse_to_monolithic_commands(
                [
                    "MAP NEW",
                    'OBJ LOAD FILE=..\\Textures\\ShaneDay.utx PACKAGE=ShaneDay',
                    'BRUSH IMPORT FILE="ValleyMain.t3d"',
                    "BRUSH SUBTRACT",
                    'MAP IMPORT FILE="ValleyActors.t3d"',
                    "MAP REBUILD",
                    "PATHS BUILD",
                    "FLUSH",
                ],
                complete_marker,
            )
            joined = "\n".join(collapsed)
            self.assertIn('MAP IMPORT FILE="ValleyFortress_Complete.t3d"', joined)
            self.assertNotIn("BRUSH IMPORT", joined)

            log_gate = ctrl.validate_editor_log(["Warning: Can't find file '..\\Textures\\BadTex.utx'"])
            self.assertFalse(log_gate["ok"])
            self.assertTrue(log_gate["findings"]["missing_texture"])
            self.assertGreaterEqual(len(log_gate["suggestions"]), 1)

    def test_palette_reference_analyzer_uks_and_skill_genesis_three_worlds(self):
        import tempfile
        from ui.palette_ut99_goty import get_ut99_goty_palette
        from core.reference_analyzer import ReferenceAnalyzer
        from core.memory_engine import MemoryEngine
        from core.skill_genesis import SkillGenesis

        palette = get_ut99_goty_palette()
        top_cat = palette[0]
        self.assertEqual(top_cat["category"], "🌍 WORLD TEST IMAGE BUILDERS (3D PRINTER)")
        titles = [item["title"] for item in top_cat["items"]]
        self.assertIn("🏔️ The Valley (Valley Fortress)", titles)
        self.assertIn("🌕 Moonbase (Moonbase Crater)", titles)
        self.assertIn("🏜️ Desert (Desert Ruins)", titles)

        ra = ReferenceAnalyzer()
        docs_dir = Path(__file__).resolve().parent / "docs"
        ref_dir = docs_dir / "screengrabs" if (docs_dir / "screengrabs" / "Builderbutton_valley_01.jpg").exists() else docs_dir
        self.assertEqual(ra.build_scene_graph(ref_dir / "Builderbutton_valley_01.jpg")["schema"], "uah.valley_scene_graph.v1")
        self.assertEqual(ra.build_scene_graph(ref_dir / "Builderbutton_moonbase_01.jpg")["schema"], "uah.moonbase_scene_graph.v1")
        self.assertEqual(ra.build_scene_graph(ref_dir / "Builderbutton_desert_01.jpg")["schema"], "uah.desert_scene_graph.v1")

        with tempfile.TemporaryDirectory() as td:
            mem = MemoryEngine(db_path=str(Path(td) / "three_worlds.db"))
            for cid in (
                "uks:world:valley_fortress",
                "uks:world:moonbase_crater",
                "uks:world:desert_ruins",
                "uks:pipeline:3d_printer_monolithic_t3d",
            ):
                self.assertIsNotNone(mem.uks_get_concept(cid), f"Missing UKS node: {cid}")

            genesis = SkillGenesis(mem)
            skill_names = {s["skill_name"] for s in genesis.list_learned_skills()}
            for sname in (
                "valley_fortress_synthesis",
                "moonbase_crater_synthesis",
                "desert_ruins_synthesis",
                "unrealed_3d_printer_pipeline",
            ):
                self.assertIn(sname, skill_names)

    def test_five_skybox_showcase_environments_watertight_and_lighting(self):
        import re
        import tempfile
        from core.formula_engine import FormulaEngine
        from core.tools_schema import UNREALED_TOOLS
        from core.memory_engine import MemoryEngine
        from core.skill_genesis import SkillGenesis
        from ui.palette_ut99_goty import get_ut99_goty_palette

        envs = FormulaEngine.list_ut99_skybox_environments()
        self.assertEqual(len(envs), 5)
        expected_presets = ["day", "night", "space", "alien", "hellfire"]
        self.assertEqual([e["key"] for e in envs], expected_presets)

        palette = get_ut99_goty_palette()
        sky_cats = [c for c in palette if c["category"] == "🌌 SKYBOX ENVIRONMENT SHOWCASE GENERATOR (5 WORLDS)"]
        self.assertEqual(len(sky_cats), 1)
        self.assertEqual(len(sky_cats[0]["items"]), 5)

        tool_names = {t["function"]["name"] for t in UNREALED_TOOLS}
        self.assertIn("build_skybox_environment", tool_names)

        ambient_hues = set()
        key_light_hues = set()

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ctrl = self._make_controller(tmp)

            for preset in expected_presets:
                cmds = FormulaEngine.generate_ut99_skybox_environment(preset=preset, system_dir=tmp)
                self.assertGreater(len(cmds), 0)
                tag = preset.capitalize()
                complete_name = f"SkyboxShowcase_{tag}_Complete.t3d"
                complete_path = tmp / complete_name
                self.assertTrue(complete_path.exists(), f"Missing {complete_name}")
                resolved_complete = ctrl._resolve_monolithic_complete_t3d(cmds)
                self.assertEqual(resolved_complete, complete_path)
                collapsed = ctrl._collapse_to_monolithic_commands(cmds, complete_path)
                self.assertIn(f'MAP IMPORT FILE="{complete_name}"', "\n".join(collapsed))

                report = ctrl.validate_t3d_geometry_watertight(complete_path)
                self.assertTrue(report["ok"], f"{complete_name} failed validation: {report}")
                self.assertTrue(report["watertight"], f"{complete_name} not watertight: {report}")
                self.assertEqual(report["deprecated_textures"], [], f"{complete_name} deprecated textures: {report['deprecated_textures']}")

                t3d_text = complete_path.read_text(encoding="utf-8")
                for marker in (
                    f"SkyboxPlatform_{tag}",
                    "PlayerStart0",
                    "SkyZoneInfo0",
                    "PrimaryCelestialKeyLight",
                    "PlayerStartSkyGlow",
                    "HorizonBounce_N",
                ):
                    self.assertIn(marker, t3d_text, f"{complete_name} missing marker {marker}")

                amb_match = re.search(r"AmbientHue=(\d+)", t3d_text)
                self.assertIsNotNone(amb_match, f"{complete_name} missing AmbientHue")
                ambient_hues.add(int(amb_match.group(1)))

                key_block = t3d_text.split("Name=PrimaryCelestialKeyLight", 1)[1].split("End Actor", 1)[0]
                hue_match = re.search(r"LightHue=(\d+)", key_block)
                self.assertIsNotNone(hue_match, f"{complete_name} PrimaryCelestialKeyLight missing LightHue")
                key_light_hues.add(int(hue_match.group(1)))

            self.assertEqual(len(ambient_hues), 5, f"Expected 5 distinct AmbientHues, got {ambient_hues}")
            self.assertEqual(len(key_light_hues), 5, f"Expected 5 distinct key LightHues, got {key_light_hues}")

            mem = MemoryEngine(db_path=str(tmp / "skybox_mem.db"))
            self.assertIsNotNone(mem.uks_get_concept("uks:ued:skybox_environment_showcase"))
            genesis = SkillGenesis(mem)
            skill_names = {s["skill_name"] for s in genesis.list_learned_skills()}
            self.assertIn("ut99_skybox_showcase_generator", skill_names)

    def test_world_builders_unobstructed_player_starts(self):
        import math
        import re
        import tempfile
        from core.formula_engine import FormulaEngine

        def _parse_poly_planes(block: str, loc: tuple) -> list:
            lx, ly, lz = loc
            planes = []
            for pblock in block.split("Begin Polygon")[1:]:
                om = re.search(r"Origin\s+([+-]?\d+\.\d+),([+-]?\d+\.\d+),([+-]?\d+\.\d+)", pblock)
                nm = re.search(r"Normal\s+([+-]?\d+\.\d+),([+-]?\d+\.\d+),([+-]?\d+\.\d+)", pblock)
                if om and nm:
                    ox, oy, oz = float(om.group(1)) + lx, float(om.group(2)) + ly, float(om.group(3)) + lz
                    nx, ny, nz = float(nm.group(1)), float(nm.group(2)), float(nm.group(3))
                    planes.append(((ox, oy, oz), (nx, ny, nz)))
            return planes

        def _point_in_planes(pt: tuple, planes: list) -> bool:
            px, py, pz = pt
            for (ox, oy, oz), (nx, ny, nz) in planes:
                if (px - ox) * nx + (py - oy) * ny + (pz - oz) * nz > -0.5:
                    return False
            return True

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            FormulaEngine.generate_ut99_verdant_mountain_valley(system_dir=tmp)
            FormulaEngine.generate_ut99_desert_canyon_ruins(system_dir=tmp)
            FormulaEngine.generate_ut99_orbital_asteroid_outpost(system_dir=tmp)

            for fname, expected_min_ps in (
                ("ValleyFortress_Complete.t3d", 8),
                ("DesertRuins_Complete.t3d", 6),
                ("MoonbaseCrater_Complete.t3d", 6),
            ):
                txt = (tmp / fname).read_text(encoding="utf-8")
                brushes = []
                pstarts = []
                pawns = []
                for b in txt.split("Begin Actor ")[1:]:
                    hdr = b.splitlines()[0]
                    cls_m = re.search(r"Class=([^\s]+)", hdr)
                    name_m = re.search(r"Name=([^\s]+)", hdr)
                    if not cls_m or not name_m:
                        continue
                    cls, name = cls_m.group(1), name_m.group(1)
                    loc_m = re.search(r"Location=\(X=([^,]+),Y=([^,]+),Z=([^)]+)\)", b)
                    loc = (float(loc_m.group(1)), float(loc_m.group(2)), float(loc_m.group(3))) if loc_m else (0.0, 0.0, 0.0)
                    if cls == "Brush":
                        csg_m = re.search(r"CsgOper=([^\s]+)", b)
                        csg = csg_m.group(1) if csg_m else ""
                        if "Polygon" in b and csg in ("CSG_Add", "CSG_Subtract"):
                            verts = [
                                (float(m.group(1)) + loc[0], float(m.group(2)) + loc[1], float(m.group(3)) + loc[2])
                                for m in re.finditer(r"Vertex\s+([+-]?\d+\.\d+),([+-]?\d+\.\d+),([+-]?\d+\.\d+)", b)
                            ]
                            bbox = (
                                min(v[0] for v in verts), max(v[0] for v in verts),
                                min(v[1] for v in verts), max(v[1] for v in verts),
                                min(v[2] for v in verts), max(v[2] for v in verts),
                            ) if verts else None
                            brushes.append((name, csg, bbox, _parse_poly_planes(b, loc)))
                    elif cls == "Engine.PlayerStart":
                        pstarts.append((name, loc))
                    elif cls.startswith("UnrealShare.") or cls.startswith("UnrealI."):
                        if any(k in cls for k in ("Brute", "Nali", "Skaarj", "Statue", "Rock", "Boulder", "Barrel", "Chest")):
                            pawns.append((name, cls, loc))

                self.assertGreaterEqual(len(pstarts), expected_min_ps, f"{fname} missing PlayerStarts")
                for ps_name, (px, py, pz) in pstarts:
                    sample_pts = [
                        (px, py, pz),
                        (px + 40.0, py, pz), (px - 40.0, py, pz),
                        (px, py + 40.0, pz), (px, py - 40.0, pz),
                        (px, py, pz - 39.0), (px, py, pz + 39.0),
                        (px + 40.0, py, pz - 39.0), (px - 40.0, py, pz - 39.0),
                    ]
                    for pt in sample_pts:
                        is_solid = True
                        for bname, csg, bbox, planes in brushes:
                            if bbox:
                                minx, maxx, miny, maxy, minz, maxz = bbox
                                if not (minx <= pt[0] <= maxx and miny <= pt[1] <= maxy and minz <= pt[2] <= maxz):
                                    continue
                            # Arch cutouts have concave faces, check bbox if solid arch else convex planes
                            if "Arch" in bname:
                                inside = True
                            else:
                                inside = _point_in_planes(pt, planes)
                            if inside:
                                is_solid = (csg == "CSG_Add")
                        self.assertFalse(
                            is_solid,
                            f"{fname} {ps_name} at {(px, py, pz)} sample {pt} encroaches solid CSG volume",
                        )

                    for aname, acls, (ax, ay, az) in pawns:
                        dist_xy = math.hypot(ax - px, ay - py)
                        if abs(az - pz) < 80.0:
                            self.assertGreaterEqual(
                                dist_xy,
                                80.0,
                                f"{fname} {ps_name} {(px, py, pz)} too close to {aname} ({acls}) at {(ax, ay, az)}",
                            )


if __name__ == "__main__":
    unittest.main(verbosity=2)


