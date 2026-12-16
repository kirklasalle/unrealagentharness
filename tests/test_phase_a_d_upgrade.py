"""
Comprehensive verification suite for UAH Phases A–D:
  - Phase B: T3DSceneGraph, SceneDeltaTracker, LayerALevelCritic, assertions,
             relational layout helpers, zero-GPU T3D 4-view renderer,
             EngineController transactions/checkpoints/synced exec, VisionInspector framing
  - Phase C: DriverRegistry, UE5MCPDriver (live HTTP MCP + Remote Control mocks),
             obj_to_ut99_semisolid_t3d, ScultaSidecar detection & license isolation
  - Phase A: unrealed99-mcp live stdio JSON-RPC 2.0 subprocess + FastAPI /mcp HTTP endpoint,
             sandbox confinement, strict schema validation, destructive command guards, audit journal
  - Phase D: UE1NativeBridgeDriver live loopback TCP auth & RPC + fallback,
             UCCCommandletRunner, and native/ue1_469e_bridge C++/UC package integrity
"""

from __future__ import annotations

import base64
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import core.bootstrap
from core.config_manager import ConfigManager
from core.drivers import DriverRegistry, UE1NativeBridgeDriver, UE1Win32Driver, UE2Win32Driver, UE5MCPDriver, UCCCommandletRunner
from core.engine_controller import EngineController
from core.formula_engine import _generate_actor_t3d, _generate_brush_actor_t3d, _generate_monolithic_t3d_map
from core.sculta_sidecar import ScultaSidecar, obj_to_ut99_semisolid_t3d
from core.t3d_inspector import (
    LayerALevelCritic,
    SceneDeltaTracker,
    T3DSceneGraph,
    align_to_wall,
    connect_portal,
    place_on_floor,
)
from core.t3d_renderer import render_t3d_preview, render_t3d_to_file
from core.vision_inspector import VisionInspector


def _build_clean_room_t3d(include_skybox: bool = False) -> str:
    room = _generate_brush_actor_t3d(
        "RoomMain",
        (0.0, 0.0, 0.0),
        (1024.0, 1024.0, 512.0),
        csg_oper="CSG_Subtract",
        ceil_flags=4194432 if include_skybox else 0,
    )
    pillar = _generate_brush_actor_t3d(
        "CenterPillar",
        (256.0, 256.0, -128.0),
        (128.0, 128.0, 256.0),
        csg_oper="CSG_Add",
    )
    actors = [
        _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (-256.0, -256.0, -206.0)),
        _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (256.0, -256.0, -206.0)),
        _generate_actor_t3d("Engine.Light", "Light0", (0.0, 0.0, 128.0), {"LightBrightness": 200}),
        _generate_actor_t3d("Engine.PathNode", "PathNode0", (-256.0, 0.0, -206.0)),
        _generate_actor_t3d("Engine.PathNode", "PathNode1", (0.0, 0.0, -206.0)),
        _generate_actor_t3d("Botpack.ShockRifle", "ShockRifle0", (-256.0, 256.0, -216.0)),
    ]
    if include_skybox:
        actors.append(_generate_actor_t3d("Engine.SkyZoneInfo", "SkyZoneInfo0", (-4096.0, -4096.0, 1024.0)))
    return _generate_monolithic_t3d_map({"DefaultGameType": "Class'Botpack.DeathMatchPlus'"}, [room, pillar], actors)


class TestPhaseBInspectorAndRenderer(unittest.TestCase):
    def test_t3d_scene_graph_and_clean_lint(self):
        text = _build_clean_room_t3d(include_skybox=True)
        graph = T3DSceneGraph.from_text(text, source="clean_room.t3d")
        summary = graph.to_compact_summary()
        self.assertEqual(summary["brush_count"], 2)  # excludes CSG_Active Brush0
        self.assertEqual(summary["subtractive_count"], 1)
        self.assertEqual(summary["additive_count"], 1)
        self.assertTrue(summary["has_skyzone"])
        self.assertTrue(summary["has_fake_backdrop"])
        self.assertIsNotNone(summary["world_bbox"])

        lint = LayerALevelCritic.lint(graph, include_contacts=True)
        self.assertTrue(lint["ok"], f"Expected clean map lint to pass, got: {lint}")
        self.assertEqual(lint["issue_count"], 0)

        assertions = LayerALevelCritic.evaluate_assertions(
            graph,
            [
                "has_playerstart",
                "grounded(PlayerStart)",
                "capsule_fit(PlayerStart)",
                "has_skybox",
                "max_path_gap <= 700",
                "min_start_spacing >= 128",
                "no_deprecated_textures",
                "within_budget",
            ],
        )
        self.assertTrue(assertions["ok"], f"Assertions failed: {assertions}")

    def test_layer_a_detects_defects(self):
        # PlayerStart inside solid pillar, pickup embedded, too close starts, path gap > 700, missing skyzone, deprecated texture
        room = _generate_brush_actor_t3d(
            "RoomMain", (0.0, 0.0, 0.0), (2048.0, 2048.0, 512.0),
            csg_oper="CSG_Subtract", ceil_flags=4194432, floor_tex="ShaneSky.DaySky1",
        )
        solid = _generate_brush_actor_t3d("SolidBlock", (0.0, 0.0, -128.0), (256.0, 256.0, 256.0), csg_oper="CSG_Add")
        actors = [
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart0", (0.0, 0.0, -128.0)),  # inside SolidBlock
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart1", (40.0, 0.0, -128.0)),  # too close (< 128) & inside SolidBlock
            _generate_actor_t3d("Engine.PlayerStart", "PlayerStart2", (5000.0, 5000.0, 100.0)),  # outside world
            _generate_actor_t3d("Botpack.ShockRifle", "ShockRifle0", (0.0, 0.0, -128.0)),  # embedded in SolidBlock
            _generate_actor_t3d("Engine.PathNode", "PathNode0", (-800.0, 0.0, -206.0)),
            _generate_actor_t3d("Engine.PathNode", "PathNode1", (800.0, 0.0, -206.0)),  # 1600 UU gap (> 700)
        ]
        t3d = _generate_monolithic_t3d_map({}, [room, solid], actors)
        # Inject an unsanitized deprecated texture reference to verify Layer A catches it
        t3d = t3d.replace("Texture=UTtech1.Floor.rClfFlr2", "Texture=ShaneSky.DaySky1", 1)
        graph = T3DSceneGraph.from_text(t3d)
        lint = LayerALevelCritic.lint(graph, include_contacts=True)
        codes = {iss["code"] for iss in lint["issues"]}
        self.assertFalse(lint["ok"])
        self.assertIn("PLAYERSTART_IN_SOLID", codes)
        self.assertIn("PLAYERSTART_TOO_CLOSE", codes)
        self.assertIn("PLAYERSTART_OUTSIDE_WORLD", codes)
        self.assertIn("PICKUP_EMBEDDED", codes)
        self.assertIn("SKYBOX_INCOMPLETE", codes)
        self.assertIn("PATHNODE_GAP", codes)
        self.assertIn("DEPRECATED_TEXTURE", codes)
        self.assertTrue(any(c["relation"] == "INTERSECTING" for c in lint["contacts"]))

    def test_delta_tracker_and_relational_helpers(self):
        tracker = SceneDeltaTracker()
        g1 = T3DSceneGraph.from_text(_build_clean_room_t3d())
        obs1 = tracker.observe(g1)
        self.assertEqual(obs1["mode"], "full")

        # Add one actor for second observation
        t3d_2 = _build_clean_room_t3d().replace(
            "End Map",
            _generate_actor_t3d("Engine.Light", "LightExtra", (128.0, 128.0, 64.0)) + "\nEnd Map",
        )
        g2 = T3DSceneGraph.from_text(t3d_2)
        obs2 = tracker.observe(g2)
        self.assertEqual(obs2["mode"], "delta")
        self.assertEqual(obs2["added_actors"], ["LightExtra"])
        self.assertEqual(obs2["removed_actors"], [])

        room_a = (-512.0, -512.0, -256.0, 512.0, 512.0, 256.0)
        room_b = (768.0, -512.0, -256.0, 1792.0, 512.0, 256.0)
        self.assertEqual(place_on_floor(room_a), (0.0, 0.0, -206.0))
        self.assertEqual(align_to_wall(room_a, "north", (128.0, 64.0, 128.0)), (0.0, 480.0, -192.0))
        portal = connect_portal(room_a, "east", room_b, width=256.0, height=256.0, overlap=16.0)
        self.assertEqual(portal["axis"], "X")
        self.assertEqual(portal["location"], (640.0, 0.0, -128.0))
        self.assertEqual(portal["dimensions"], (288.0, 256.0, 256.0))

    def test_zero_gpu_t3d_renderer(self):
        graph = T3DSceneGraph.from_text(_build_clean_room_t3d(include_skybox=True))
        for view in ("quad", "top", "iso"):
            img = render_t3d_preview(graph, view=view, size=512)
            self.assertEqual(img.size, (512, 512))
        empty_img = render_t3d_preview(T3DSceneGraph.from_text(""), view="quad", size=320)
        self.assertEqual(empty_img.size, (320, 320))

        with tempfile.TemporaryDirectory() as tmp:
            t3d_p = Path(tmp) / "room.t3d"
            png_p = Path(tmp) / "room.png"
            t3d_p.write_text(_build_clean_room_t3d(), encoding="utf-8")
            res = render_t3d_to_file(t3d_p, png_p, view="quad", size=512)
            self.assertTrue(res["ok"])
            self.assertTrue(png_p.exists())
            self.assertGreater(png_p.stat().st_size, 1000)

    def test_controller_tx_checkpoints_and_vision_framing(self):
        with tempfile.TemporaryDirectory() as tmp:
            cm = ConfigManager()
            ctrl = EngineController(cm)
            t3d_p = Path(tmp) / "scene.t3d"
            t3d_p.write_text(_build_clean_room_t3d(), encoding="utf-8")

            with mock.patch.object(ctrl, "_checkpoint_dir", return_value=Path(tmp) / "ckpts"):
                Path(tmp, "ckpts").mkdir()
                ck = ctrl.tx_checkpoint(tag="unit_test", source_t3d=t3d_p)
                self.assertTrue(ck["success"])
                self.assertEqual(len(ctrl.list_checkpoints()), 1)
                rb = ctrl.tx_rollback(tag="unit_test")
                self.assertTrue(rb["success"])

            insp = ctrl.inspect_live_scene(t3d_path=t3d_p, lint=True, assertions=["has_playerstart"])
            self.assertTrue(insp["ok"])
            self.assertTrue(insp["lint"]["ok"])

            with mock.patch.object(ctrl, "execute_command", return_value={"success": True, "command": "MAP CHECK", "method": "mock"}):
                sync_res = ctrl.execute_command_synced("MAP CHECK", timeout_s=0.5, settle_s=0.05)
                self.assertTrue(sync_res["success"])
                self.assertTrue(sync_res["synced"])

            cmds = VisionInspector.frame_target_commands((-512.0, -512.0, -256.0, 512.0, 512.0, 256.0))
            self.assertEqual(len(cmds), 2)
            self.assertTrue(cmds[0].startswith("CAMERA MOVETO "))
            self.assertEqual(VisionInspector().find_viewport_child_hwnds(0), [])


class TestPhaseCDriversAndScultaSidecar(unittest.TestCase):
    def test_driver_registry_resolution(self):
        cm = ConfigManager()
        ctrl = EngineController(cm)
        self.assertIsInstance(DriverRegistry.create_driver(cm.get_all_engine_profiles()["ut99_goty"], ctrl), UE1Win32Driver)
        self.assertIsInstance(DriverRegistry.create_driver(cm.get_all_engine_profiles()["ut2004"], ctrl), UE2Win32Driver)
        self.assertIsInstance(DriverRegistry.create_driver(cm.get_all_engine_profiles()["ue5"], ctrl), UE5MCPDriver)

    def test_ue5_mcp_and_remote_control_loopback(self):
        calls = []

        class MockUE5Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_GET(self):
                if self.path == "/remote/info":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"HttpRoutes": ["/remote/object/call"]}).encode("utf-8"))
                    return
                self.send_response(404)
                self.end_headers()

            def do_PUT(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                calls.append(("PUT", self.path, body))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ReturnValue": True}).encode("utf-8"))

            def do_POST(self):
                if self.headers.get("Authorization") != "Bearer secret-ue5":
                    self.send_response(401)
                    self.end_headers()
                    return
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                calls.append(("POST", self.path, body))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"jsonrpc": "2.0", "id": body.get("id"), "result": {"ok": True}}).encode("utf-8"))

        srv = ThreadingHTTPServer(("127.0.0.1", 0), MockUE5Handler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            port = srv.server_address[1]
            # Mode 1: Native HTTP MCP
            drv_mcp = UE5MCPDriver(
                mcp_url=f"http://127.0.0.1:{port}/mcp",
                remote_control_url=f"http://127.0.0.1:{port}",
                bearer_token="secret-ue5",
            )
            self.assertEqual(drv_mcp.detect_mode(), "native_mcp")
            res = drv_mcp.build_modular_arena()
            self.assertTrue(res["success"])
            self.assertEqual(res["spawned"], 3)

            # Mode 2: Remote Control fallback (MCP fails auth -> probes /remote/info)
            drv_rc = UE5MCPDriver(
                mcp_url=f"http://127.0.0.1:{port}/mcp",
                remote_control_url=f"http://127.0.0.1:{port}",
                bearer_token="wrong-token",
            )
            self.assertEqual(drv_rc.detect_mode(), "remote_control")
            cmd_res = drv_rc.execute_command("stat fps")
            self.assertTrue(cmd_res["success"])
            self.assertEqual(cmd_res["mode"], "remote_control")
            self.assertTrue(any(c[0] == "PUT" and c[1] == "/remote/object/call" for c in calls))
        finally:
            srv.shutdown()
            srv.server_close()

    def test_obj_to_ut99_semisolid_t3d_and_sidecar_detect(self):
        # Unit cube Wavefront OBJ (1m x 1m x 1m)
        obj_text = "\n".join([
            "v -0.5 -0.5 -0.5",
            "v  0.5 -0.5 -0.5",
            "v  0.5  0.5 -0.5",
            "v -0.5  0.5 -0.5",
            "v -0.5 -0.5  0.5",
            "v  0.5 -0.5  0.5",
            "v  0.5  0.5  0.5",
            "v -0.5  0.5  0.5",
            "f 1 4 3 2",
            "f 5 6 7 8",
            "f 1 2 6 5",
            "f 2 3 7 6",
            "f 3 4 8 7",
            "f 4 1 5 8",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            obj_p = Path(tmp) / "cube.obj"
            t3d_p = Path(tmp) / "cube_prop.t3d"
            obj_p.write_text(obj_text, encoding="utf-8")

            conv = obj_to_ut99_semisolid_t3d(obj_p, t3d_p, brush_name="ScultaCube", scale_uu_per_meter=64.0)
            self.assertTrue(conv["ok"], f"Conversion failed validation: {conv}")
            self.assertTrue(conv["semisolid"])
            self.assertEqual(conv["poly_count"], 12)  # 6 quads -> 12 triangles
            self.assertTrue(conv["validation"]["watertight"])
            self.assertIn("PolyFlags=32", t3d_p.read_text(encoding="utf-8"))

        det = ScultaSidecar.detect()
        self.assertIn("license_boundary", det)
        with mock.patch("core.sculta_sidecar.shutil.which", return_value=None):
            res = ScultaSidecar.synthesize_prop("box(1,1,1)", Path(tempfile.gettempdir()), name="test")
            self.assertFalse(res["ok"])
            self.assertFalse(res["installed"])


class TestPhaseAMCPServer(unittest.TestCase):
    def test_stdio_jsonrpc_lifecycle_security_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            t3d_p = tmp_dir / "arena.t3d"
            t3d_p.write_text(_build_clean_room_t3d(include_skybox=True), encoding="utf-8")
            log_p = tmp_dir / "audit.jsonl"

            proc = subprocess.Popen(
                [
                    sys.executable, "-m", "server.mcp_unrealed",
                    "--root", str(tmp_dir),
                    "--log", str(log_p),
                ],
                cwd=str(REPO_ROOT),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                {"jsonrpc": "2.0", "id": 2, "method": "ping", "params": {}},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}},
                {"jsonrpc": "2.0", "id": 4, "method": "resources/list", "params": {}},
                {"jsonrpc": "2.0", "id": 5, "method": "prompts/list", "params": {}},
                {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "ue_inspect", "arguments": {"bogus": 1}}},
                {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "ue_inspect", "arguments": {"path": "../outside.t3d"}}},
                {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "ue_exec", "arguments": {"commands": ["MAP NEW"]}}},
                {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "ue_inspect", "arguments": {"path": "arena.t3d", "lint": True, "assertions": ["has_playerstart", "has_skybox"]}}},
                {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "ue_capture", "arguments": {"viewport": "offline_quad", "t3d_path": "arena.t3d"}}},
                {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "ue_build", "arguments": {"preset": "tournament_arena", "dry_run": True, "capture": True}}},
            ]
            stdout_data, stderr_data = proc.communicate("\n".join(json.dumps(r) for r in requests) + "\n", timeout=30)
            self.assertEqual(proc.returncode, 0, f"MCP exited with {proc.returncode}: {stderr_data}")

            lines = [ln for ln in stdout_data.splitlines() if ln.strip()]
            # Every stdout line MUST be valid JSON-RPC (no stray logger output on stdout!)
            parsed = [json.loads(ln) for ln in lines]
            by_id = {m["id"]: m for m in parsed}
            self.assertEqual(len(parsed), 11)  # 11 IDs + 1 notification (returns no line)
            self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "unrealed99-mcp")
            self.assertEqual(len(by_id[3]["result"]["tools"]), 7)
            self.assertGreaterEqual(len(by_id[4]["result"]["resources"]), 4)
            self.assertGreaterEqual(len(by_id[5]["result"]["prompts"]), 3)

            # Strict schema rejection, sandbox blocking, destructive guard
            self.assertTrue(by_id[6]["result"]["isError"])
            self.assertTrue(by_id[7]["result"]["isError"])
            self.assertIn("sandbox", by_id[7]["result"]["content"][0]["text"].lower())
            self.assertTrue(by_id[8]["result"]["isError"])
            self.assertIn("destructive", by_id[8]["result"]["content"][0]["text"].lower())

            # Inspect + offline capture + dry_run build
            self.assertFalse(by_id[9]["result"]["isError"])
            self.assertFalse(by_id[10]["result"]["isError"])
            self.assertEqual(by_id[10]["result"]["content"][1]["type"], "image")
            img_bytes = base64.b64decode(by_id[10]["result"]["content"][1]["data"])
            self.assertTrue(img_bytes.startswith(b"\x89PNG"))

            self.assertFalse(by_id[11]["result"]["isError"])
            self.assertTrue(log_p.exists())
            self.assertGreaterEqual(len(log_p.read_text(encoding="utf-8").splitlines()), 5)

    def test_fastapi_mcp_mount(self):
        import asyncio
        from fastapi import HTTPException
        from starlette.requests import Request
        from server.api_server import app, get_mcp_info, mcp_http_endpoint

        info = get_mcp_info()
        self.assertEqual(info["tool_count"], 7)
        self.assertEqual(info["server"]["name"], "unrealed99-mcp")

        body_bytes = json.dumps({"jsonrpc": "2.0", "id": 99, "method": "tools/list", "params": {}}).encode("utf-8")

        async def _receive():
            return {"type": "http.request", "body": body_bytes, "more_body": False}

        # Unauthenticated request MUST fail with 401
        unauth_req = Request(
            {"type": "http", "method": "POST", "path": "/mcp", "headers": [(b"content-type", b"application/json")]},
            _receive,
        )
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(mcp_http_endpoint(unauth_req))
        self.assertEqual(ctx.exception.status_code, 401)

        # Authenticated request with session Bearer token succeeds
        token = app.state.api_token.encode("utf-8")
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [
                (b"content-type", b"application/json"),
                (b"authorization", b"Bearer " + token),
            ],
        }
        req = Request(scope, _receive)
        rpc = asyncio.run(mcp_http_endpoint(req))
        self.assertEqual(rpc["id"], 99)
        self.assertEqual(len(rpc["result"]["tools"]), 7)


class TestPhaseDNativeBridgeAndFiles(unittest.TestCase):
    def test_native_bridge_tcp_auth_rpc_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            sys_dir = Path(tmp)
            token = "deadbeef" * 6
            server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server_sock.settimeout(0.2)
            server_sock.bind(("127.0.0.1", 0))
            server_sock.listen(8)
            port = server_sock.getsockname()[1]

            hs = {
                "host": "127.0.0.1",
                "port": port,
                "pid": os.getpid(),
                "token": token,
                "protocol": "uah-ue1-bridge/1.0",
            }
            (sys_dir / "_uah_native_bridge.json").write_text(json.dumps(hs), encoding="utf-8")

            stop_flag = threading.Event()

            def _serve():
                while not stop_flag.is_set():
                    try:
                        conn, _ = server_sock.accept()
                    except TimeoutError:
                        continue
                    except OSError:
                        break
                    with conn:
                        data = conn.recv(65536).decode("utf-8")
                        req = json.loads(data.splitlines()[0])
                        if req.get("token") != token:
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "error": {"code": -32001, "message": "Unauthorized"}}
                        elif req.get("method") == "ping":
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": {"ok": True}}
                        elif req.get("method") == "exec":
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": {"ok": True, "output": "Exec ok"}}
                        elif req.get("method") == "query_actors":
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": {"ok": True, "actors": [{"name": "PlayerStart0"}]}}
                        elif req.get("method") == "point_check":
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": {"ok": True, "clear": True}}
                        elif req.get("method") == "line_check":
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": {"ok": True, "clear": True}}
                        else:
                            resp = {"jsonrpc": "2.0", "id": req.get("id"), "error": {"code": -32601, "message": "Unknown"}}
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))

            t = threading.Thread(target=_serve, daemon=True)
            t.start()
            try:
                drv = UE1NativeBridgeDriver(system_dir=sys_dir)
                self.assertTrue(drv.ping())
                self.assertTrue(drv.execute_command("MAP CHECK")["success"])
                self.assertEqual(drv.query_actors()["actors"][0]["name"], "PlayerStart0")
                self.assertTrue(drv.point_check(0, 0, 0)["clear"])
                self.assertTrue(drv.line_check((0, 0, 0), (100, 0, 0))["clear"])

                # Bad token rejected
                (sys_dir / "_uah_native_bridge.json").write_text(json.dumps({**hs, "token": "bad"}), encoding="utf-8")
                self.assertFalse(drv.ping())
            finally:
                stop_flag.set()
                server_sock.close()
                t.join(timeout=2.0)

            # Fallback to UE1Win32Driver when native bridge missing
            (sys_dir / "_uah_native_bridge.json").unlink(missing_ok=True)
            fake_fallback = mock.MagicMock()
            fake_fallback.execute_command.return_value = {"success": True, "method": "win32_fallback"}
            drv_fb = UE1NativeBridgeDriver(system_dir=sys_dir, fallback_driver=fake_fallback)
            self.assertEqual(drv_fb.execute_command("FLUSH")["method"], "win32_fallback")

    def test_native_bridge_package_and_ucc_runner(self):
        native_dir = REPO_ROOT / "native" / "ue1_469e_bridge"
        expected = [
            native_dir / "README.md",
            native_dir / "CMakeLists.txt",
            native_dir / "build.ps1",
            native_dir / "src" / "UahBridgeProtocol.h",
            native_dir / "src" / "UahBridgeServer.cpp",
            native_dir / "src" / "UahEditorPlugin.cpp",
            native_dir / "uc" / "UahAuditCommandlet.uc",
        ]
        for p in expected:
            self.assertTrue(p.exists(), f"Missing Phase D file: {p}")

        ucc = UCCCommandletRunner(REPO_ROOT)
        self.assertFalse(ucc.is_available())
        res = ucc.run_audit("DM-Deck16][")
        self.assertFalse(res["ok"])

        proto_text = (native_dir / "src" / "UahBridgeProtocol.h").read_text(encoding="utf-8")
        plugin_text = (native_dir / "src" / "UahEditorPlugin.cpp").read_text(encoding="utf-8")
        self.assertIn("MainThreadDispatcher", proto_text)
        self.assertIn("ExtractJsonFloatArray", proto_text)
        self.assertIn("SingleLineCheck", plugin_text)
        self.assertIn("DllMain", plugin_text)
        self.assertIn("UahBridge_PumpMainThread", plugin_text)


class TestCompletionAdditions(unittest.TestCase):
    def test_vision_child_hwnd_resolution_and_hom_lighting_skybox(self):
        from PIL import Image, ImageDraw

        vi = VisionInspector()
        fake_children = [
            {"hwnd": 101, "title": "Top", "rect": [0, 80, 300, 380], "width": 300, "height": 300},
            {"hwnd": 102, "title": "Front", "rect": [300, 80, 600, 380], "width": 300, "height": 300},
            {"hwnd": 103, "title": "Side", "rect": [600, 80, 900, 380], "width": 300, "height": 300},
            {"hwnd": 104, "title": "Dynamic Light", "rect": [0, 380, 900, 800], "width": 900, "height": 420},
        ]
        direct_img = Image.new("RGB", (320, 240), (40, 120, 200))
        with mock.patch.object(vi, "find_viewport_child_hwnds", return_value=fake_children):
            with mock.patch.object(vi, "capture_window_printwindow", return_value=direct_img) as pw_mock:
                got = vi.capture_viewport(999, "perspective")
                self.assertIsNotNone(got)
                pw_mock.assert_called_once_with(104)

        # Good lit scene with skybox gradient
        good = Image.new("RGB", (128, 128), (35, 45, 65))
        draw = ImageDraw.Draw(good)
        for y in range(44):
            draw.line([(0, y), (127, y)], fill=(30 + y * 3, 70 + y * 2, 160 + y))
        draw.rectangle([20, 60, 108, 120], fill=(170, 150, 110))
        self.assertTrue(vi.analyze_lighting_and_hom(good)["ok"])
        self.assertTrue(vi.verify_skybox_screenshot(good)["ok"])

        # Magenta HOM / missing texture detection
        hom = Image.new("RGB", (128, 128), (240, 10, 240))
        hom_res = vi.analyze_lighting_and_hom(hom)
        self.assertFalse(hom_res["ok"])
        self.assertTrue(hom_res["hom_suspected"])

        # Solid black & solid red skybox failures
        black = Image.new("RGB", (128, 128), (2, 2, 2))
        self.assertFalse(vi.verify_skybox_screenshot(black)["ok"])
        red = Image.new("RGB", (128, 128), (220, 10, 10))
        self.assertFalse(vi.verify_skybox_screenshot(red)["ok"])

    def test_ue5_highresshot_readback(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            shot_dir = Path(tmp) / "Saved" / "Screenshots" / "WindowsEditor"
            shot_dir.mkdir(parents=True, exist_ok=True)
            drv = UE5MCPDriver(profile={"root_dir": tmp}, screenshots_dir=shot_dir)

            def _fake_exec(cmd: str):
                img = Image.new("RGB", (64, 64), (10, 200, 120))
                img.save(str(shot_dir / "HighresScreenshot00001.png"), format="PNG")
                return {"success": True, "command": cmd}

            with mock.patch.object(drv, "execute_command", side_effect=_fake_exec):
                data = drv.capture_viewport("640x480", timeout_s=1.0, poll_interval_s=0.02)
                self.assertIsNotNone(data)
                self.assertTrue(data.startswith(b"\x89PNG"))

    def test_runtime_qa_certifier_and_llm_tool_dispatch(self):
        from PIL import Image, ImageDraw
        from core.llm_engine import LLMEngine
        from core.runtime_qa import RuntimeQACertifier
        from core.tools_schema import UNREALED_TOOLS

        tool_names = {t["function"]["name"] for t in UNREALED_TOOLS}
        self.assertTrue({"inspect_t3d_scene", "manage_tx_checkpoint", "convert_obj_to_semisolid_brush"}.issubset(tool_names))

        good_log = "\n".join([
            "Log: LoadMap: DM-UAHTest?Name=Player?Class=Botpack.TMale2",
            "ScriptLog: Login: Player",
            "Log: Join succeeded: Player",
        ])
        self.assertTrue(RuntimeQACertifier.certify_game_log(good_log, expected_map="DM-UAHTest")["ok"])

        bad_log = "Log: LoadMap: DM-UAHTest\nCritical: Failed to spawn player actor\n"
        self.assertFalse(RuntimeQACertifier.certify_game_log(bad_log, expected_map="DM-UAHTest")["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            t3d_p = Path(tmp) / "cert.t3d"
            t3d_p.write_text(_build_clean_room_t3d(include_skybox=True), encoding="utf-8")
            shot_p = Path(tmp) / "shot.png"
            img = Image.new("RGB", (128, 128), (40, 50, 70))
            draw = ImageDraw.Draw(img)
            for y in range(44):
                draw.line([(0, y), (127, y)], fill=(40 + y * 3, 90 + y * 2, 180 + y))
            draw.rectangle([20, 60, 108, 118], fill=(175, 155, 115))
            img.save(str(shot_p), format="PNG")
            log_p = Path(tmp) / "UnrealTournament.log"
            log_p.write_text(good_log, encoding="utf-8")

            cm = ConfigManager()
            ctrl = EngineController(cm)
            cert = ctrl.certify_map_build(
                t3d_path=t3d_p,
                screenshot_path=shot_p,
                game_log_path=log_p,
                expected_map="DM-UAHTest",
                require_skybox=True,
            )
            self.assertTrue(cert["ok"], f"Certification failed: {cert}")

            llm = LLMEngine(cm, ctrl)
            insp = llm.execute_tool("inspect_t3d_scene", {"t3d_path": str(t3d_p), "lint": True})
            self.assertTrue(insp["ok"])
            tx_res = llm.execute_tool("manage_tx_checkpoint", {"action": "list"})
            self.assertTrue(tx_res["success"])


if __name__ == "__main__":
    unittest.main()
