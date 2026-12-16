"""
End-to-End Test Suite for Fidelity Upgrades 1-3 & Cockpit UI/UX Organization.

Covers:
  - Upgrade 1: FormulaEngine v4 (UV scaling, world alignment, fractal heightfield terrain,
    stepped stairs, classical columns, diegetic corona lights, ZonePortals, WaterZones,
    Movers, AmbientSounds) & upgraded Valley / Desert / Moonbase worlds
  - Upgrade 2: Pure-Python UT99 binary `_d.3d` / `_a.3d` + `.uc` Vertex Mesh compiler &
    Sculta Hero Prop pipeline (5 recipes, Semi-Solid .t3d + binary .3d dual output)
  - Upgrade 3: VisualArtDirector multi-angle VLM critique & auto-apply loop +
    7-tool unrealed99-mcp integration & LLMEngine tool execution
  - UI/UX: StandaloneHarnessCockpit cleanup, 3-tab Studio Sidebar, Art Director & Sculta wiring
"""

import math
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from core.art_director import VisualArtDirector
from core.config_manager import ConfigManager
from core.engine_controller import EngineController
from core.formula_engine import FormulaEngine, _generate_brush_actor_t3d, _generate_monolithic_t3d_map
from core.llm_engine import LLMEngine
from core.runtime_qa import ValleyBlockoutGate
from core.sculta_sidecar import (
    SCULTA_HERO_PROP_RECIPES,
    ScultaSidecar,
    generate_procedural_hero_obj,
)
from core.t3d_inspector import LayerALevelCritic, T3DSceneGraph
from core.terrain_and_architecture import (
    fbm_height_2d,
    generate_ambient_sound_actor,
    generate_classical_column_brushes,
    generate_diegetic_light_fixture,
    generate_heightfield_terrain_brushes,
    generate_mover_assembly,
    generate_stepped_stairs_brushes,
    generate_volumetric_godray_sheet,
    generate_water_zone_assembly,
    generate_zone_portal_sheet,
)
from core.ut99_mesh_compiler import compile_obj_to_ut99_vertex_mesh, inspect_ut99_vertex_mesh
from server.mcp_unrealed import TOOL_DEFS, UnrealEdMCPServer


class TestUpgrade1TerrainAndArchitecture(unittest.TestCase):
    def test_uv_scaling_and_world_alignment(self):
        brush = _generate_brush_actor_t3d(
            "ScaledCliff",
            (256.0, -512.0, 64.0),
            (512.0, 256.0, 128.0),
            csg_oper="CSG_Add",
            shape="BeveledBox",
            uv_scale_u=2.0,
            uv_scale_v=4.0,
            world_align=True,
        )
        m_origin = re.search(r"Origin\s+([+-]\d+\.\d+),([+-]\d+\.\d+),([+-]\d+\.\d+)", brush)
        self.assertIsNotNone(m_origin)
        orig = tuple(float(m_origin.group(i)) for i in (1, 2, 3))

        m_norm = re.search(r"Normal\s+([+-]\d+\.\d+),([+-]\d+\.\d+),([+-]\d+\.\d+)", brush)
        self.assertIsNotNone(m_norm)
        norm = tuple(float(m_norm.group(i)) for i in (1, 2, 3))
        n_mag = math.sqrt(sum(c * c for c in norm))
        self.assertAlmostEqual(n_mag, 1.0, places=4)

        m_v0 = re.search(r"Vertex\s+([+-]\d+\.\d+),([+-]\d+\.\d+),([+-]\d+\.\d+)", brush)
        self.assertIsNotNone(m_v0)
        v0 = tuple(float(m_v0.group(i)) for i in (1, 2, 3))
        plane_err = abs(sum((orig[i] - v0[i]) * norm[i] for i in range(3)))
        self.assertLess(plane_err, 1e-3)

        m_u = re.search(r"TextureU\s+([+-]\d+\.\d+),([+-]\d+\.\d+),([+-]\d+\.\d+)", brush)
        m_v = re.search(r"TextureV\s+([+-]\d+\.\d+),([+-]\d+\.\d+),([+-]\d+\.\d+)", brush)
        self.assertIsNotNone(m_u)
        self.assertIsNotNone(m_v)
        tex_u = tuple(float(m_u.group(i)) for i in (1, 2, 3))
        tex_v = tuple(float(m_v.group(i)) for i in (1, 2, 3))
        world_origin = (-256.0, 512.0, -64.0)
        self.assertLess(abs(sum((orig[i] - world_origin[i]) * tex_u[i] for i in range(3))), 1e-3)
        self.assertLess(abs(sum((orig[i] - world_origin[i]) * tex_v[i] for i in range(3))), 1e-3)

        u_mag = math.sqrt(sum(c * c for c in tex_u))
        v_mag = math.sqrt(sum(c * c for c in tex_v))
        self.assertAlmostEqual(u_mag, 0.5, places=3)
        self.assertAlmostEqual(v_mag, 0.25, places=3)

    def test_heightfield_terrain_and_architectural_kit_watertight(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ctrl = EngineController()

            terrain = generate_heightfield_terrain_brushes(
                "Ridge",
                x_min=-512.0, x_max=512.0, y_min=-512.0, y_max=512.0,
                cols=3, rows=3, base_z=-128.0,
                height_fn=lambda x, y: -128.0 + 96.0 + 64.0 * fbm_height_2d(x, y, seed=99),
                top_tex="GenEarth.Ground.grasrok2",
                side_tex="GenEarth.Rock.Rockfac1",
                exclusion_rects=[(-128.0, -128.0, 128.0, 128.0)],
            )
            self.assertGreater(len(terrain), 4)
            # Exclusion center (-128..128) must not have brush centers inside it
            for blk in terrain:
                loc_m = re.search(r"Location=\(X=([^,]+),Y=([^,]+),", blk)
                self.assertIsNotNone(loc_m)
                cx, cy = float(loc_m.group(1)), float(loc_m.group(2))
                self.assertFalse(-100.0 <= cx <= 100.0 and -100.0 <= cy <= 100.0)

            stairs = generate_stepped_stairs_brushes(
                "GrandStair", (0.0, 384.0, 0.0), (256.0, 128.0, 128.0),
                direction="E", step_count=6, stringer_tex="NaliCast.Trim.METWALL",
            )
            self.assertEqual(len(stairs), 8)  # 6 steps + 2 stringers

            cols = generate_classical_column_brushes("Col0", (-320.0, -320.0, 0.0), 256.0, 24.0, "Egypt.Hiero1", "Egypt.GypTrim1")
            self.assertEqual(len(cols), 3)

            sconce_b, sconce_a = generate_diegetic_light_fixture("Torch0", (-300.0, 0.0, 96.0))
            self.assertIn("bCorona=True", sconce_a[0])

            portal = generate_zone_portal_sheet("GatePortal", (256.0, 0.0, 128.0), (4.0, 256.0, 256.0), axis="X")
            self.assertIn("PolyFlags=67108873", portal)

            wz_b, wz_a = generate_water_zone_assembly("LakeWater", (0.0, -384.0, -64.0), (256.0, 256.0, 4.0))
            self.assertIn("PolyFlags=67108876", wz_b[0])
            self.assertIn("Engine.WaterZone", wz_a[0])

            mv_b, mv_a = generate_mover_assembly("KeepLift", (384.0, 0.0, 16.0), (128.0, 128.0, 32.0), key_offset=(0.0, 0.0, 256.0))
            self.assertIn("Class=Engine.Mover", mv_b[0])
            self.assertIn("KeyPos(1)=(X=0.000000,Y=0.000000,Z=256.000000)", mv_b[0])
            self.assertTrue(any("Engine.LiftCenter" in a for a in mv_a))

            shaft = generate_volumetric_godray_sheet("SunShaft", (0.0, 0.0, 128.0))
            amb = generate_ambient_sound_actor("AmbWind", (0.0, 0.0, 128.0))
            self.assertIn("Engine.AmbientSound", amb)

            t3d_text = _generate_monolithic_t3d_map(
                {"Title": '"KitTest"'},
                [*terrain, *stairs, *cols, *sconce_b, portal, *wz_b, *mv_b, shaft],
                [*sconce_a, *wz_a, *mv_a, amb],
            )
            kit_path = tmp / "KitTest_Complete.t3d"
            kit_path.write_text(t3d_text, encoding="utf-8")
            wt = ctrl.validate_t3d_geometry_watertight(kit_path)
            self.assertTrue(wt["ok"], f"Kit T3D failed watertight validation: {wt}")
            self.assertLessEqual(wt["max_vertices_seen"], 12)

    def test_three_premium_worlds_v4_upgrades(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ctrl = EngineController()
            FormulaEngine.generate_ut99_valley_fortress(system_dir=tmp)
            FormulaEngine.generate_ut99_desert_ruins(system_dir=tmp)
            FormulaEngine.generate_ut99_moonbase_crater(system_dir=tmp)

            for fname, expected_markers, max_verts in (
                (
                    "ValleyFortress_Complete.t3d",
                    ("ValleyWestFoothills_", "KeepStairwellNSteps_Step0", "GatehouseColN_Shaft", "bCorona=True", "CastleGateZonePortal", "RiverWater_Zone", "KeepTowerLift", "AmbientRiver0", "FortressSentinelStatue"),
                    12,
                ),
                (
                    "DesertRuins_Complete.t3d",
                    ("DesertSandDunes_", "TempleSteppedStairEast_Step0", "TempleColumnN_Shaft", "bCorona=True", "TempleSanctumZonePortal", "OasisSpringWater_Zone", "TempleTerraceLift", "AmbientOasisWater0", "DesertHeroObelisk", "DesertSanctumUrn"),
                    12,
                ),
                (
                    "MoonbaseCrater_Complete.t3d",
                    ("LunarRegolithSW_", "CatwalkAccessStairs_Step0", "AirlockPylonW_Shaft", "bCorona=True", "HubAirlockZonePortal", "SouthAirlockDoor", "PadCargoLift", "AmbientHubReactor0", "MoonbaseRadarArray", "AirlockControlConsole"),
                    16,
                ),
            ):
                p = tmp / fname
                wt = ctrl.validate_t3d_geometry_watertight(p)
                self.assertTrue(wt["ok"], f"{fname} watertight failed: {wt}")
                self.assertLessEqual(wt["max_vertices_seen"], max_verts)

                text = p.read_text(encoding="utf-8")
                for marker in expected_markers:
                    self.assertIn(marker, text, f"{fname} missing v4 feature '{marker}'")

                graph = T3DSceneGraph.from_file(p)
                lint = LayerALevelCritic.lint(graph)
                self.assertEqual(lint["error_count"], 0, f"{fname} had Layer A errors: {lint['issues']}")
                self.assertEqual(lint["issue_count"], 0, f"{fname} had Layer A warnings: {lint['issues']}")

            gate = ValleyBlockoutGate.verify(tmp / "ValleyFortress_Complete.t3d", ctrl)
            self.assertTrue(gate["ok"], f"ValleyBlockoutGate failed: {gate}")


class TestUpgrade2VertexMeshAndSculta(unittest.TestCase):
    def test_ut99_vertex_mesh_binary_compiler(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            obj_p = generate_procedural_hero_obj("fortress_statue", tmp / "Sentinel.obj")
            res = compile_obj_to_ut99_vertex_mesh(
                obj_path=obj_p,
                output_dir=tmp / "PkgOut",
                mesh_name="FortressSentinel",
                package_name="UahProps",
                texture_ref="NaliCast.Wall.CasWAL",
                target_height_uu=112.0,
            )
            self.assertTrue(res["ok"], f"Vertex mesh compile failed: {res}")
            self.assertEqual(res["data_bytes"], 48 + 16 * res["num_polys"])
            self.assertEqual(res["anim_bytes"], 4 + 4 * res["num_verts"])

            check = inspect_ut99_vertex_mesh(Path(res["data_path"]), Path(res["anim_path"]))
            self.assertTrue(check["ok"])
            self.assertIsNotNone(check["unpacked_bbox"])
            uc_text = Path(res["uc_path"]).read_text(encoding="utf-8")
            self.assertIn("#exec MESH IMPORT MESH=FortressSentinel", uc_text)
            self.assertIn("#exec MESHMAP SETTEXTURE", uc_text)

    def test_sculta_hero_prop_recipes_and_dual_export(self):
        det = ScultaSidecar.detect()
        self.assertIn("npx_fallback_ready", det)
        self.assertIn("external-subprocess-only", det["license_boundary"])

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # Even when offline / no sculta binary installed, procedural fallback succeeds for all 5 recipes
            with mock.patch("core.sculta_sidecar.shutil.which", return_value=None):
                for recipe_key in SCULTA_HERO_PROP_RECIPES:
                    res = ScultaSidecar.synthesize_prop(
                        output_dir=tmp / recipe_key,
                        name=recipe_key,
                        recipe=recipe_key,
                        fallback_to_procedural=True,
                        compile_vertex_mesh=True,
                    )
                    self.assertTrue(res["ok"], f"Recipe {recipe_key} failed: {res}")
                    self.assertEqual(res["source_mode"], "procedural_mit")
                    self.assertTrue(res["t3d_conversion"]["ok"])
                    self.assertTrue(res["vertex_mesh"]["ok"])
                    t3d_txt = Path(res["t3d_conversion"]["t3d_path"]).read_text(encoding="utf-8")
                    self.assertIn("PolyFlags=32", t3d_txt)


class TestUpgrade3ArtDirectorAndMCP(unittest.TestCase):
    def test_art_direction_loop_multi_pass_improves_dark_scene(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cmds = FormulaEngine.generate_ut99_skybox_environment(preset="night", system_dir=tmp)
            t3d_p = tmp / "SkyboxShowcase_Night_Complete.t3d"
            self.assertTrue(t3d_p.exists())

            def _mock_capture(shot, pass_idx):
                if pass_idx == 1:
                    # Very dark pass 1 to trigger boost_fill_lighting
                    return Image.new("RGB", (128, 128), (6, 6, 10))
                # Pass 2 bright sunlit sky gradient upper + balanced textured lower
                img = Image.new("RGB", (128, 128), (70, 95, 130))
                for y in range(64):
                    for x in range(128):
                        img.putpixel((x, y), (min(255, 60 + y), min(255, 95 + y), min(255, 140 + y)))
                for y in range(64, 128):
                    for x in range(128):
                        img.putpixel((x, y), (190 if (x // 8 + y // 8) % 2 == 0 else 45, 160, 120))
                return img

            rep = VisualArtDirector.run_art_direction_loop(
                t3d_path=t3d_p,
                max_passes=2,
                auto_apply=True,
                output_dir=tmp / "ad_shots",
                capture_fn=_mock_capture,
            )
            self.assertEqual(rep["schema"], "uah.art_direction_report.v1")
            self.assertEqual(rep["passes_run"], 2)
            self.assertGreater(rep["final_score"], rep["initial_score"])
            self.assertTrue(rep["ok"], f"Pass 2 should be clean: {rep}")
            self.assertIn("ArtDirFillBounce0", t3d_p.read_text(encoding="utf-8"))

            wt = EngineController().validate_t3d_geometry_watertight(t3d_p)
            self.assertTrue(wt["ok"])

    def test_art_direction_headless_offline_and_mcp_llm(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            FormulaEngine.generate_ut99_skybox_environment(preset="day", system_dir=tmp)
            t3d_p = tmp / "SkyboxShowcase_Day_Complete.t3d"

            rep = VisualArtDirector.run_art_direction_loop(
                t3d_path=t3d_p,
                max_passes=1,
                auto_apply=False,
                output_dir=tmp / "offline_ad",
            )
            self.assertEqual(rep["schema"], "uah.art_direction_report.v1")
            self.assertEqual(rep["passes_run"], 1)
            self.assertEqual(len(rep["saved_screenshots"]), 4)

            # Verify MCP keeps exact 7-tool footprint and handles prop_recipe + art_direct
            self.assertEqual(len(TOOL_DEFS), 7)
            srv = UnrealEdMCPServer(roots=[tmp], read_only=False)
            resp_build = srv.handle_jsonrpc({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "ue_build",
                    "arguments": {"prop_recipe": "desert_obelisk", "dry_run": True},
                },
            })
            self.assertFalse(resp_build["result"].get("isError", False))

            resp_cap = srv.handle_jsonrpc({
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "ue_capture",
                    "arguments": {"t3d_path": str(t3d_p), "art_direct": True, "max_passes": 1},
                },
            })
            self.assertFalse(resp_cap["result"].get("isError", False))

            ctrl_iso = EngineController(ConfigManager())
            ctrl_iso.system_dir = tmp
            llm = LLMEngine(ctrl_iso.config_mgr, ctrl_iso)
            llm_prop = llm.execute_tool("synthesize_sculta_hero_prop", {"recipe": "moonbase_radar"})
            self.assertTrue(llm_prop["ok"])


class TestCockpitUiOrganization(unittest.TestCase):
    def test_cockpit_contract_and_clean_compile(self):
        import py_compile
        cockpit_path = _REPO_ROOT / "ui" / "tk_harness_cockpit.py"
        py_compile.compile(str(cockpit_path), doraise=True)

        from ui.tk_harness_cockpit import StandaloneHarnessCockpit
        for attr in (
            "_configure_styles",
            "_build_primary_action_rail",
            "_build_palette_ui",
            "_build_qa_props_tab",
            "_on_quick_art_direct",
            "_on_synthesize_sculta_prop",
            "_clear_chat",
        ):
            self.assertTrue(hasattr(StandaloneHarnessCockpit, attr), f"Missing cockpit method: {attr}")

        # Verify live Tkinter widget construction when GUI display is available
        import tkinter as tk
        try:
            with mock.patch("ui.tk_harness_cockpit.StandaloneHarnessCockpit._start_status_poll_thread"), \
                 mock.patch("ui.tk_harness_cockpit.StandaloneHarnessCockpit._start_update_check_thread"):
                app = StandaloneHarnessCockpit()
                try:
                    self.assertEqual(set(app.world_build_buttons.keys()), {"valley", "moonbase", "desert"})
                    self.assertEqual(set(app.skybox_build_buttons.keys()), {"day", "night", "space", "alien", "hellfire"})
                    self.assertEqual(len(app.studio_notebook.tabs()), 3)
                    self.assertEqual(len(app.palette_notebook.tabs()), 3)
                finally:
                    app.destroy()
        except tk.TclError:
            pass


if __name__ == "__main__":
    unittest.main(verbosity=2)
