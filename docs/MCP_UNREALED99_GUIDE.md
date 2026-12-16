# `unrealed99-mcp` & Phase A–D Architecture Guide (`v3.4.0`)

## Overview

`unrealed99-mcp` exposes Unreal Agent Harness (UAH) over the **Model Context Protocol (MCP `2025-11-25`)** for external AI coding agents (Antigravity IDE, Claude Desktop, Cursor, Windsurf, Codex) over both **stdio** (`python -m server.mcp_unrealed`) and **Streamable HTTP** (`POST /mcp` on `server/api_server.py`).

## Phase Summary

- **Phase A (`server/mcp_unrealed.py`, `server/api_server.py`, `config/mcp/`):**
  - 7 fused MCP tools (`ue_status`, `ue_inspect`, `ue_build`, `ue_exec`, `ue_tx`, `ue_capture`, `ue_playtest`) + zero-token MCP Resources (`uah://...`) and Prompts.
  - Early `UAH_MCP_STDIO=1` logging isolation for clean JSON-RPC stdio streams, strict argument/type validation before tool execution, `--root` symlink-safe path confinement, strict `--read-only` enforcement across `ue_status`/`ue_build`/`ue_capture`, multiline destructive-command gating (`MAP NEW`, `ACTOR DELETE`, `OBJ GARBAGE`), append-only JSONL audit logging (`--log`), and CSPRNG Bearer-authenticated Streamable HTTP `POST /mcp`.
- **Phase B (`core/t3d_inspector.py`, `core/t3d_renderer.py`, `core/runtime_qa.py`, `core/engine_controller.py`, `core/vision_inspector.py`, `core/logger.py`, `ui/tk_harness_cockpit.py`):**
  - Live `MAP EXPORT` scene-graph parsing (`T3DSceneGraph`), delta-first diffing (`SceneDeltaTracker`), Layer A deterministic level critic (`LayerALevelCritic` with UT99 `17x39` capsule fit, floor grounding, embedded pickups, skybox pairing, 700 UU `PathNode` gaps, pairwise contact graph, and 1-line spatial `assertions`), plus relational layout helpers (`place_on_floor`, `align_to_wall`, `connect_portal`).
  - Zero-GPU 4-view (`quad`) and single-view (`top|front|side|iso`) Pillow software preview renderer (`render_t3d_preview`).
  - Full runtime QA certification (`RuntimeQACertifier`, `EngineController.certify_map_build`), child-HWND `PrintWindow` capture, visual HOM/lighting contrast & skybox verification (`analyze_lighting_and_hom`, `verify_skybox_screenshot`), camera auto-framing (`frame_target_commands`), transaction/checkpoint rollback, and Cockpit QA/TX buttons + internal `LLMEngine` tool wiring.
- **Phase C (`core/drivers/`, `core/sculta_sidecar.py`):**
  - Pluggable `BaseEngineDriver` hierarchy (`UE1Win32Driver`, `UE2Win32Driver`, `UE5MCPDriver`, `UE1NativeBridgeDriver`) selected via `DriverRegistry`.
  - Real `UE5MCPDriver` supporting Epic's native UE 5.8/5.9 HTTP MCP (`ToolsetRegistry`), UE 5.4–5.7 Remote Control API (`Port 30010`), and `HighResShot` PNG readback.
  - MIT-safe external `ScultaSidecar` invoking `sculta` only as a separate subprocess with `allow_npx_fallback=False` by default and pinned `sculta-3d@0.3.2` fallback when explicitly enabled (preserving UAH's MIT license vs. Sculta's GPL-3.0-or-later) + pure-Python `obj_to_ut99_semisolid_t3d()` converting `.obj` meshes into watertight `PolyFlags=32` Semi-Solid UT99 `.t3d` brushes.
- **Phase D (`core/drivers/ue1_native_bridge.py`, `native/ue1_469e_bridge/`):**
  - OldUnreal 469e 32-bit C++ DLL (`UahEditorBridge.dll` with `MainThreadDispatcher` prompt-pump promises, minimal `DllMain`, `UahBridge_Init`/`Shutdown`/`AttachWindowPump`, `BCryptGenRandom` bearer handshake, user-only SDDL pipe DACLs, `SinglePointCheck`, `SingleLineCheck`, `query_actors`) + `UahAuditCommandlet.uc` over `127.0.0.1` (`_uah_native_bridge.json`), with automatic fallback to `UE1Win32Driver`.

## Quick Launch (Stdio)

```cmd
launch_mcp_unrealed99.bat
```

Or directly:

```powershell
.\.venv\Scripts\python.exe -m server.mcp_unrealed --root d:\Projects\GameDevelopment\unrealagentharness --root G:\UnrealTournament --log logs\mcp_unrealed_audit.jsonl
```
