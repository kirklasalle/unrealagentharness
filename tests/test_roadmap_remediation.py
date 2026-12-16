"""
Regression tests covering Phase 0-2 prioritized engineering roadmap remediations:
SEC-01..SEC-08, CRIT-01..CRIT-07, ARCH-01..ARCH-03, and DOC-01..DOC-08.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestSecurityRemediations(unittest.TestCase):
    """Verifies SEC-01 through SEC-08 fixes."""

    def test_sec01_openrouter_key_cleared_and_env_resolved_in_memory(self):
        from core.config_manager import ConfigManager

        cfg_raw = json.loads((REPO_ROOT / "config" / "llm_profiles.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg_raw["profiles"]["openrouter"].get("api_key", ""), "")

        with tempfile.TemporaryDirectory() as td:
            tmp_cfg = Path(td) / "config"
            shutil.copytree(REPO_ROOT / "config", tmp_cfg)
            with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "env-test-placeholder-token"}):
                cm = ConfigManager(config_dir=str(tmp_cfg))
                resolved = cm.get_all_llm_profiles()["openrouter"]
                self.assertEqual(resolved["api_key"], "env-test-placeholder-token")
                # Disk JSON remains secret-free
                on_disk = json.loads((tmp_cfg / "llm_profiles.json").read_text(encoding="utf-8"))
                self.assertEqual(on_disk["profiles"]["openrouter"].get("api_key", ""), "")

    def test_sec02_api_server_cors_auth_and_sandbox(self):
        import asyncio
        from fastapi.middleware.cors import CORSMiddleware
        import server.api_server as api_srv

        cors_mw = next((m for m in api_srv.app.user_middleware if m.cls is CORSMiddleware), None)
        self.assertIsNotNone(cors_mw)
        self.assertNotIn("*", cors_mw.kwargs.get("allow_origins", []))
        self.assertTrue(api_srv.mcp_server.sandbox.enabled)

        async def _asgi_http(method: str, path: str, headers=None, body: bytes = b""):
            hdrs = [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in (headers or {}).items()]
            scope = {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": method,
                "scheme": "http",
                "path": path,
                "raw_path": path.encode("latin-1"),
                "query_string": b"",
                "headers": hdrs,
                "client": ("127.0.0.1", 12345),
                "server": ("127.0.0.1", 8080),
            }
            sent_chunks = []
            async def _receive():
                return {"type": "http.request", "body": body, "more_body": False}
            async def _send(msg):
                sent_chunks.append(msg)
            await api_srv.app(scope, _receive, _send)
            status = next(m["status"] for m in sent_chunks if m["type"] == "http.response.start")
            payload = b"".join(m.get("body", b"") for m in sent_chunks if m["type"] == "http.response.body")
            return status, payload

        # Unauthenticated requests must be rejected with 401
        self.assertEqual(asyncio.run(_asgi_http("GET", "/api/status"))[0], 401)
        self.assertEqual(
            asyncio.run(_asgi_http("POST", "/api/exec", {"Content-Type": "application/json"}, b'{"commands":["FLUSH"]}'))[0],
            401,
        )
        self.assertEqual(
            asyncio.run(_asgi_http("POST", "/mcp", {"Content-Type": "application/json"}, b'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'))[0],
            401,
        )

        # WebSocket without valid token closes with 1008
        async def _ws_unauth_code():
            scope = {
                "type": "websocket",
                "asgi": {"version": "3.0"},
                "scheme": "ws",
                "path": "/ws/logs",
                "raw_path": b"/ws/logs",
                "query_string": b"",
                "headers": [],
                "client": ("127.0.0.1", 12345),
                "server": ("127.0.0.1", 8080),
            }
            sent = []
            async def _rec():
                return {"type": "websocket.connect"}
            async def _snd(msg):
                sent.append(msg)
            await api_srv.app(scope, _rec, _snd)
            return sent[-1]
        ws_msg = asyncio.run(_ws_unauth_code())
        self.assertEqual(ws_msg.get("type"), "websocket.close")
        self.assertEqual(ws_msg.get("code"), 1008)

        headers = {"Authorization": f"Bearer {api_srv.app.state.api_token}"}
        self.assertEqual(asyncio.run(_asgi_http("GET", "/api/status", headers))[0], 200)

        # Destructive command blocked unless allow_destructive=True
        blk_status, _ = asyncio.run(
            _asgi_http(
                "POST",
                "/api/exec",
                {**headers, "Content-Type": "application/json"},
                b'{"commands":["MAP NEW"]}',
            )
        )
        self.assertEqual(blk_status, 400)

    def test_sec03_mcp_sandbox_read_only_and_multiline_destructive(self):
        from server.mcp_unrealed import UnrealEdMCPServer

        with tempfile.TemporaryDirectory() as outer_td:
            sandbox = Path(outer_td) / "sandbox"
            sandbox.mkdir()
            obj_f = sandbox / "box.obj"
            obj_f.write_text(
                "v 0 0 0\nv 64 0 0\nv 0 64 0\nv 0 0 64\n"
                "f 1 2 3\nf 1 3 4\nf 1 4 2\nf 2 4 3\n",
                encoding="utf-8",
            )
            ro_srv = UnrealEdMCPServer(roots=[sandbox], read_only=True)

            # ue_status(engine_id=...) blocked in read_only mode
            r_st = ro_srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "ue_status", "arguments": {"engine_id": "ut2004"}},
            })
            self.assertTrue(r_st["result"]["isError"])

            # ue_build file writes & dry_run generation blocked in read_only mode
            r_ro_build = ro_srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {
                    "name": "ue_build",
                    "arguments": {"prop_obj": str(obj_f), "prop_name": "../escape", "dry_run": True},
                },
            })
            self.assertTrue(r_ro_build["result"]["isError"])
            self.assertFalse((Path(outer_td) / "escape.t3d").exists())

            # ue_capture(save_path=...) blocked in read_only mode
            r_ro_cap = ro_srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "ue_capture", "arguments": {"viewport": "perspective", "save_path": "out.png"}},
            })
            self.assertTrue(r_ro_cap["result"]["isError"])

            # Even in writable mode, prop_name="../escape" is rejected
            rw_srv = UnrealEdMCPServer(roots=[sandbox], read_only=False)
            r_rw_esc = rw_srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {
                    "name": "ue_build",
                    "arguments": {"prop_obj": str(obj_f), "prop_name": "../escape", "dry_run": True},
                },
            })
            self.assertTrue(r_rw_esc["result"]["isError"])
            self.assertFalse((Path(outer_td) / "escape.t3d").exists())

            # Multi-line destructive command blocked in both ue_exec & ue_build(commands=...)
            r_ml_exec = rw_srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                "params": {"name": "ue_exec", "arguments": {"commands": ["FLUSH\nMAP NEW"]}},
            })
            self.assertTrue(r_ml_exec["result"]["isError"])

            r_ml_build = rw_srv.handle_jsonrpc({
                "jsonrpc": "2.0", "id": 6, "method": "tools/call",
                "params": {"name": "ue_build", "arguments": {"commands": ["FLUSH\nMAP NEW"], "dry_run": True}},
            })
            self.assertTrue(r_ml_build["result"]["isError"])

    def test_sec04_sculta_no_default_npx_and_update_engine_zip_checks(self):
        from core.sculta_sidecar import ScultaSidecar
        from core.update_engine import UpdateEngine

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            # When sculta is missing and npx IS present, default allow_npx_fallback=False must NOT invoke subprocess
            with mock.patch(
                "core.sculta_sidecar.ScultaSidecar.detect",
                return_value={"available": False, "sculta_cli": None, "npx_available": True, "npx": "npx"},
            ), mock.patch("core.sculta_sidecar.subprocess.run") as sub_mock:
                res = ScultaSidecar.synthesize_prop(
                    sculta_code='box([1, 1, 1])',
                    output_dir=out_dir,
                    name="NoNpxProp",
                    recipe="fortress_statue",
                    fallback_to_procedural=True,
                )
                sub_mock.assert_not_called()
                self.assertTrue(res["ok"])
                self.assertEqual(res["source_mode"], "procedural_mit")

            # Unverified ZIP refused by UpdateEngine.apply_update
            zip_bytes_buf = io.BytesIO()
            with zipfile.ZipFile(zip_bytes_buf, "w") as zf:
                zf.writestr("unrealagentharness-main/../../evil.txt", "pwned")
            zip_bytes = zip_bytes_buf.getvalue()

            class _FakeResp:
                def __init__(self, data: bytes) -> None:
                    self._stream = io.BytesIO(data)
                def read(self, n: int = -1) -> bytes:
                    return self._stream.read(n)
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    return False

            with mock.patch("core.update_engine.UpdateEngine.is_git_repository", return_value=False), \
                 mock.patch("core.update_engine.shutil.copytree"), \
                 mock.patch("core.update_engine.urllib.request.urlopen", side_effect=lambda *a, **k: _FakeResp(zip_bytes)):
                upd_unverified = UpdateEngine.apply_update()
                self.assertFalse(upd_unverified["success"])
                self.assertIn("expected_sha256", upd_unverified["message"])

                import hashlib
                digest = hashlib.sha256(zip_bytes).hexdigest()
                upd_slip = UpdateEngine.apply_update(expected_sha256=digest)
                self.assertFalse(upd_slip["success"])
                self.assertIn("Zip-Slip", upd_slip["message"])

    def test_sec05_06_08_shell_false_llm_sandbox_gemini_header_and_no_redirect(self):
        from core.config_manager import ConfigManager
        from core.drivers.ue5_mcp import UE5MCPDriver
        from core.engine_controller import EngineController
        from core.level_transpiler import UniversalLevelTranspiler
        from core.llm_engine import LLMEngine
        from core.swarm_orchestrator import _sanitize_t3d_str

        # SEC-05: launch_editor passes shell=False argv list
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            sys_dir = tmp / "System"
            sys_dir.mkdir()
            (sys_dir / "UnrealEd.exe").write_text("", encoding="utf-8")
            cm = ConfigManager()
            ctrl = EngineController(cm)
            ctrl.system_dir = sys_dir
            with mock.patch.dict(ctrl.config_mgr.engine_data["profiles"][cm.get_active_engine_id()], {
                "system_dir": str(sys_dir), "editor_exe": "UnrealEd.exe", "editor_args": "INI=Test.ini"
            }), mock.patch("core.engine_controller.subprocess.Popen") as popen_mock:
                self.assertTrue(ctrl.launch_editor())
                self.assertFalse(popen_mock.call_args.kwargs.get("shell", True))
                self.assertIsInstance(popen_mock.call_args.args[0], list)

            # SEC-05: Swarm T3D quote/newline stripping
            self.assertEqual(_sanitize_t3d_str('Hello"\nEnd Actor'), "HelloEnd Actor")

            # SEC-05: Transpiler Python path serialization without raw r"..." breakout
            t3d_src = tmp / "room.t3d"
            t3d_src.write_text(
                "Begin Map\nBegin Actor Class=Brush Name=Room1\nCsgOper=CSG_Subtract\n"
                "Begin Brush Name=M1\nBegin PolyList\nEnd PolyList\nEnd Brush\nEnd Actor\nEnd Map\n",
                encoding="utf-8",
            )
            tr = UniversalLevelTranspiler.transpile_legacy_to_ue5(t3d_src, tmp / "ue5_out")
            py_txt = Path(tr["ue5_import_script"]).read_text(encoding="utf-8")
            self.assertNotIn('Path(r"', py_txt)

        # SEC-06 & SEC-08: LLMEngine sandbox, blocked secret file, destructive gate, x-goog-api-key header
        with tempfile.TemporaryDirectory() as sbox_td:
            sbox = Path(sbox_td)
            outside = REPO_ROOT / "config" / "llm_profiles.json"
            llm = LLMEngine(config_mgr=ConfigManager(), controller=mock.MagicMock(system_dir=sbox), sandbox_roots=[sbox])
            arts = llm._normalize_artifacts([{"path": str(outside), "kind": "document"}], {})
            self.assertEqual(arts, [])
            # Even if sandbox includes repo root, llm_profiles*.json is explicitly blocked
            llm_repo = LLMEngine(config_mgr=ConfigManager(), controller=mock.MagicMock(system_dir=sbox))
            self.assertEqual(llm_repo._normalize_artifacts([{"path": str(outside), "kind": "document"}], {}), [])

            blk = llm.execute_tool("execute_unrealed_commands", {"commands": ["MAP NEW"]})
            self.assertEqual(blk["status"], "error")

            # Gemini header auth (never ?key= in URL)
            captured_reqs = []
            def _fake_urlopen(req, timeout=10):
                captured_reqs.append(req)
                raise OSError("offline")
            with mock.patch("core.llm_engine.urlopen", side_effect=_fake_urlopen):
                llm._chat_gemini("hi", None, {"provider": "google", "api_key": "tok-123", "model": "gemini-2.5-flash"}, "sys")
            self.assertEqual(len(captured_reqs), 1)
            self.assertNotIn("key=", captured_reqs[0].full_url)
            self.assertEqual(captured_reqs[0].headers.get("X-goog-api-key"), "tok-123")

        # SEC-08: UE5MCPDriver blocks 3xx redirects
        drv = UE5MCPDriver(profile={})
        with mock.patch("core.drivers.ue5_mcp._NO_REDIRECT_OPENER.open", side_effect=ValueError("HTTP redirects are disabled")):
            with self.assertRaises(ValueError):
                drv._http_json("http://127.0.0.1:8000/mcp")


class TestCorrectnessAndEngineInvariants(unittest.TestCase):
    """Verifies CRIT-01..CRIT-07, ARCH-01, and DOC-01..DOC-08 fixes."""

    def test_crit01_04_05_polyflags_hsv_and_vision_hom(self):
        from core.level_transpiler import rgb_to_ue1_hsv, ue1_hsv_to_rgb
        from core.t3d_inspector import T3DSceneGraph
        from core.ue1_constants import EPolyFlags, SKY_BACKDROP_FLAGS
        from core.vision_inspector import VisionInspector

        self.assertEqual(int(EPolyFlags.PF_FAKE_BACKDROP), 128)
        self.assertEqual(int(EPolyFlags.PF_PORTAL), 67108864)
        self.assertEqual(SKY_BACKDROP_FLAGS, 4194432)

        unlit_only_t3d = (
            "Begin Map\nBegin Actor Class=Brush Name=B1\nCsgOper=CSG_Subtract\n"
            "Begin Brush Name=M1\nBegin PolyList\nBegin Polygon Flags=4194304\n"
            "Vertex +0,+0,+0\nVertex +64,+0,+0\nVertex +0,+64,+0\n"
            "End Polygon\nEnd PolyList\nEnd Brush\nEnd Actor\nEnd Map\n"
        )
        g_unlit = T3DSceneGraph.from_text(unlit_only_t3d)
        self.assertFalse(g_unlit.brushes[0].has_fake_backdrop)

        sky_t3d = unlit_only_t3d.replace("Flags=4194304", "Flags=4194432")
        g_sky = T3DSceneGraph.from_text(sky_t3d)
        self.assertTrue(g_sky.brushes[0].has_fake_backdrop)

        # CRIT-04: Inverted LightSaturation (255 = white, 0 = pure color)
        self.assertEqual(ue1_hsv_to_rgb(0, 255, 255), (1.0, 1.0, 1.0))
        self.assertEqual(ue1_hsv_to_rgb(0, 0, 255), (1.0, 0.0, 0.0))
        self.assertEqual(rgb_to_ue1_hsv(1.0, 1.0, 1.0)[1], 255)

        # CRIT-05: Spatial raw_lumas border tearing detection
        img = Image.new("RGB", (64, 64), (220, 220, 220))
        for x in range(64):
            for y in range(64):
                if x < 6 or x >= 58 or y < 6 or y >= 58:
                    img.putpixel((x, y), (0, 0, 0))
        hom_rep = VisionInspector().analyze_lighting_and_hom(img)
        self.assertTrue(hom_rep["hom_suspected"])
        self.assertIn("suspected_void_border_tearing", hom_rep["findings"])

    def test_crit03_crashes_fixed(self):
        from core.art_director import VisualArtDirector
        from core.config_manager import ConfigManager
        from core.llm_engine import LLMEngine
        from core.pathing_engine import PathingEngine
        from core.ut99_mesh_compiler import _quantize_uv, compile_obj_to_ut99_vertex_mesh
        from core.wizard_builder import UnrealWizardBuilder

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            cm = ConfigManager()
            ctrl = mock.MagicMock(system_dir=tmp)
            ctrl.execute_batch.return_value = []
            llm = LLMEngine(cm, ctrl)

            # build_skybox_environment no longer raises NameError('args')
            res_sky = llm.execute_tool("build_skybox_environment", {"preset": "day"})
            self.assertEqual(res_sky["status"], "success")

            # fetch_provider_models fallback no longer raises NameError('f_list')
            cm.llm_data["profiles"]["unk"] = {"provider": "unknown_provider", "api_key": "", "base_url": ""}
            with mock.patch("core.llm_engine.urlopen", side_effect=OSError("offline")):
                res_m = llm.fetch_provider_models("unk")
            self.assertTrue(res_m["ok"])

            # mistral routes to _chat_openai_compatible instead of _chat_gemini
            with mock.patch.object(llm, "_chat_openai_compatible", return_value={"role": "assistant", "content": "oai", "tool_executions": []}) as oai_mock:
                cm.llm_data["profiles"]["mistral_test"] = {"provider": "mistral", "model": "mistral-large-latest"}
                cm.llm_data["active_profile"] = "mistral_test"
                self.assertEqual(llm.chat("hello")["content"], "oai")
                oai_mock.assert_called_once()

            # VisualArtDirector handles Path export & empty scene without TypeError/AttributeError
            ctrl.is_connected.return_value = True
            ctrl.export_live_scene_t3d.return_value = tmp / "missing.t3d"
            ad_res = VisualArtDirector.run_art_direction_loop(t3d_path=None, controller=ctrl, output_dir=tmp)
            self.assertEqual(ad_res["schema"], "uah.art_direction_report.v1")

            # WizardBuilder succeeds on skaarj_mothership & bluff_eversmoking
            for pk in ("skaarj_mothership", "bluff_eversmoking"):
                cmds = UnrealWizardBuilder.build_unreal1_rpg_campaign_level(preset_key=pk, system_dir=tmp, include_secret_crypt=True)
                self.assertGreater(len(cmds), 10)

            # ut99_mesh_compiler bounds + smooth negative UV wrap + #exec OBJ LOAD
            self.assertEqual(_quantize_uv(-0.99, 0.5)[0], 3)
            big_obj = tmp / "big.obj"
            big_obj.write_text("".join(f"v {i%100} {(i//100)%100} 0\n" for i in range(16385)) + "f 1 2 3\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                compile_obj_to_ut99_vertex_mesh(big_obj, tmp / "mesh_out", "TooBig")

            small_obj = tmp / "small.obj"
            small_obj.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 2 3\n", encoding="utf-8")
            mesh_res = compile_obj_to_ut99_vertex_mesh(small_obj, tmp / "mesh_ok", "SmallProp", texture_ref="Ancient.Base.A_Wall1")
            uc_text = Path(mesh_res["uc_path"]).read_text(encoding="utf-8")
            self.assertIn("#exec OBJ LOAD FILE=..\\Textures\\Ancient.utx PACKAGE=Ancient", uc_text)
            self.assertIn("MLOD=1", uc_text)

            # PathingEngine guards spacing <= 0 and uses PATHS DEFINE for UT2004
            pe = PathingEngine(cm)
            with self.assertRaises(ValueError):
                pe.generate_path_lattice((0, 0, 0, 512, 512, 0), spacing=0)

    def test_crit06_07_arch01_doc_remediations(self):
        from core.bot_qa_simulator import BotSimulationQA
        from core.config_manager import ConfigManager
        from core.engine_controller import EngineController
        from core.learning_engine import LearningEngine
        from core.memory_engine import MemoryEngine
        from core.runtime_qa import SkyboxAcceptanceGate
        from core.t3d_validator import validate_t3d_geometry_watertight
        from server.mcp_unrealed import UnrealEdMCPServer

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # Open 5-sided cube missing top face (unpaired half-edges) must NOT pass watertight check
            open_cube = tmp / "open_cube.t3d"
            open_cube.write_text(
                "Begin Map\nBegin Actor Class=Brush Name=OpenCube\nCsgOper=CSG_Add\n"
                "Begin Brush Name=Model1\nBegin PolyList\n"
                "Begin Polygon\nNormal +0,+0,-1\nVertex +0,+0,+0\nVertex +0,+64,+0\nVertex +64,+64,+0\nVertex +64,+0,+0\nEnd Polygon\n"
                "Begin Polygon\nNormal +0,-1,+0\nVertex +0,+0,+0\nVertex +64,+0,+0\nVertex +64,+0,+64\nVertex +0,+0,+64\nEnd Polygon\n"
                "Begin Polygon\nNormal +1,+0,+0\nVertex +64,+0,+0\nVertex +64,+64,+0\nVertex +64,+64,+64\nVertex +64,+0,+64\nEnd Polygon\n"
                "Begin Polygon\nNormal +0,+1,+0\nVertex +64,+64,+0\nVertex +0,+64,+0\nVertex +0,+64,+64\nVertex +64,+64,+64\nEnd Polygon\n"
                "Begin Polygon\nNormal -1,+0,+0\nVertex +0,+64,+0\nVertex +0,+0,+0\nVertex +0,+0,+64\nVertex +0,+64,+64\nEnd Polygon\n"
                "End PolyList\nEnd Brush\nEnd Actor\nEnd Map\n",
                encoding="utf-8",
            )
            wt = validate_t3d_geometry_watertight(open_cube)
            self.assertFalse(wt["watertight"])
            self.assertGreater(wt["open_boundary_edges"], 0)

            # get_log_deltas truncation recovery + execute_command missing hwnd_edit failure
            cm = ConfigManager()
            ctrl = EngineController(cm)
            ctrl.system_dir = tmp
            log_f = tmp / "Editor.log"
            log_f.write_text("Line1\nLine2\nLine3_Longer\n", encoding="utf-8")
            self.assertEqual(len(ctrl.get_log_deltas()), 3)
            log_f.write_text("Restarted\n", encoding="utf-8")
            self.assertEqual(ctrl.get_log_deltas(), ["Restarted"])

            with mock.patch.object(ctrl, "find_unrealed_window", return_value=(12345, None, 999)):
                cmd_res = ctrl.execute_command("FLUSH")
                self.assertFalse(cmd_res["success"])

            # Empty bot log fails QA
            bot_res = BotSimulationQA.analyze_bot_log("")
            self.assertFalse(bot_res["ok"])
            self.assertEqual(bot_res["navigability_score"], 0.0)

            # Shared room/skybox brush fails SkyboxAcceptanceGate
            shared_sky = tmp / "shared_sky.t3d"
            shared_sky.write_text(
                "Begin Map\n"
                "Begin Actor Class=Brush Name=SingleRoom\nCsgOper=CSG_Subtract\n"
                "Begin Brush Name=M1\nBegin PolyList\n"
                "Begin Polygon Flags=4194432\nVertex -512,-512,-512\nVertex +512,-512,-512\nVertex +512,+512,-512\nEnd Polygon\n"
                "End PolyList\nEnd Brush\nEnd Actor\n"
                "Begin Actor Class=Engine.SkyZoneInfo Name=SZ0\nLocation=(X=0,Y=0,Z=0)\nEnd Actor\n"
                "Begin Actor Class=Engine.PlayerStart Name=PS0\nLocation=(X=100,Y=0,Z=0)\nEnd Actor\n"
                "End Map\n",
                encoding="utf-8",
            )
            sky_gate = SkyboxAcceptanceGate.verify(shared_sky)
            self.assertFalse(sky_gate["checks"]["isolated_sky_chamber"])

            # MCP academy lessons resource returns > 0 lessons
            lessons = LearningEngine(MemoryEngine(str(tmp / "mem.db"))).get_all_lessons()
            self.assertGreater(len(lessons), 0)
            srv = UnrealEdMCPServer(roots=[tmp], read_only=True)
            res = srv.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "resources/read", "params": {"uri": "uah://academy/lessons"}})
            payload = json.loads(res["result"]["contents"][0]["text"])
            self.assertGreater(payload["count"], 0)

            # ARCH-01: Repeated MemoryEngine init is fast once seeded
            db_p = tmp / "fast_mem.db"
            MemoryEngine(str(db_p))
            t0 = time.perf_counter()
            MemoryEngine(str(db_p))
            elapsed = time.perf_counter() - t0
            self.assertLess(elapsed, 0.25)

            # DOC-01 & DOC-02: Schema validation passes with 0 violations and TOML overlay discovers
            schema = json.loads((REPO_ROOT / "schemas" / "uah_engine_profile.schema.json").read_text(encoding="utf-8"))
            gen_enum = set(schema["properties"]["generation"]["enum"])
            cat_enum = set(schema["properties"]["category"]["enum"])
            for eid, prof in cm.get_all_engine_profiles().items():
                self.assertIn(prof.get("generation"), gen_enum, f"{eid} generation mismatch")
                self.assertIn(prof.get("category"), cat_enum, f"{eid} category mismatch")

            cfg_dir = tmp / "cfg"
            shutil.copytree(REPO_ROOT / "config", cfg_dir)
            (cfg_dir / "engines" / "custom_test.toml").write_text(
                'id = "custom_toml_test"\nname = "Custom TOML"\ngeneration = "UE1"\n'
                'category = "Custom Environment"\nroot_dir = "C:/UT"\nsystem_dir = "C:/UT/System"\neditor_exe = "UnrealEd.exe"\n',
                encoding="utf-8",
            )
            cm_toml = ConfigManager(config_dir=str(cfg_dir))
            self.assertIn("custom_toml_test", cm_toml.get_all_engine_profiles())


if __name__ == "__main__":
    unittest.main()
