# Unreal Agent Harness (UAH) — Official Engineering & Product Roadmap (2026 – 2027)

**Author & Lead Architect:** Kirk LaSalle & Antigravity AI Engineering  
**Version:** v3.4.0  
**Status:** Active & Executing  
**Official Repository:** [https://github.com/kirklasalle/unrealagentharness](https://github.com/kirklasalle/unrealagentharness)  
**Target Runtimes:** Unreal 1 (1998 Namesake / UE1), UT99 GOTY (UE1 / 469e), ChaosUT, Tactical Ops, Infiltration, Monster Hunt, Jailbreak, UT2003 (UE2), UT2004 (UE2.5), Unreal Engine 5.x  

---

## 🧭 Executive Vision & Mission

The **Unreal Agent Harness** is dedicated to pioneering **autonomous, multi-generational level architecture and game engine intelligence**. By uniting 28 years of Unreal Engine procedural geometry, Win32 direct-injection automation, AI bot navigation physics, and frontier multi-modal reasoning models (Google Gemini 2.5, Anthropic Claude 3.7, OpenAI GPT-4o, and local air-gapped runtimes), UAH transforms human concept prompts into fully lit, textured, and playable 3D tournament levels in seconds.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        2026 - 2027 ROADMAP TRAJECTORY OVERVIEW                         │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Q3 2026 (v2.14 - v3.1)  │ Multi-Engine Architecture, Mind-to-World & Web Suite (DONE)  │
│ Q4 2026 (v3.2 - v3.4)   │ MCP Server, 3D-Printer T3D Pipeline, Swarm, CI & Hardening   │
│ Q1 2027 (v3.5 - v3.7)   │ Live UnrealEd + Botmatch Runtime Sign-Off & Dynamic Swarms   │
│ Q2 2027 (v3.8 - v3.9)   │ Expanded Bot QA Simulation & Regression Benchmarks (DONE/v3.4)│
│ Q3-Q4 2027 (v4.0)       │ Cross-Engine Universal Level Transpiler (Shipped Core v3.4)  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📅 Phased Milestone Matrix

### 🚀 Phase 1: Engine Hardening, Logging & Full Multi-Engine Palettes (*Completed*)

*Status: 🟢 Complete & Verified (v2.12.0 – v2.14.0)*

- [x] **Universal Multi-Engine Support**: Full profile switching and live Win32 targeting across `ut99_goty`, `ut99_chaosut`, `ut99_tacticalops`, `ut2003`, `ut2004`, and `ue5`.
- [x] **Centralized TRACE Logging & Diagnostics**: Custom `TRACE` level (5), rotating loggers (`logs/agent_harness.log`), and global crash reporting (`logs/agent_harness_crash.log`).
- [x] **Exhaustive Quick Architect Palettes**:
  - UT99 Base Palette (Deathmatch, CTF, Domination arenas).
  - Universal Mod Palette (*ChaosUT*, *Tactical Ops*, *Infiltration*, *Monster Hunt*, *Jailbreak*).
  - UT2004 Exhaustive Palette (Onslaught Canyon Torlan, Arctic Glacial, Asteroid Mining, Volcanic Foundry, Egyptian Temple, 8+ heavy vehicles, Skaarj Invasion spawner).
- [x] **Comprehensive Software Application & Critical Audit**: Full audit documentation (`docs/07_COMPREHENSIVE_SOFTWARE_APPLICATION_AUDIT.md`), certified 96.25/100 health score, and model benchmark matrix.
- [x] **Master Tutorial Knowledgebase (U1 to U5)**: 10,000+ word deep architectural guide covering CSG math, T3D poly grammar, HSV lighting science, and bot ReachSpecs.

### 🏛️ Phase 1.5: Mind-to-World Synthesizer, Wizard Builder & Public Web Suite (*Completed*)

*Status: 🟢 Complete & Verified (v2.15.0 – v3.1.0)*

- [x] **Ultra Geometry Detail Engine (75% Engine Limit Architecture)**:
  - Pushes procedural architecture to 75% of UnrealEd editor limits without causing BSP node overflows or compilation degradation.
  - Parametric PolyList primitives: `BeveledBox`, `Arch`, `Buttress`, `TrimStrip`/`Molding`, `HexColumn`.
  - Semi-solid CSG decoration (`Flags=32` / `PF_Semisolid`) for fluted columns, crown cornices, and baseboards with 0 BSP cuts.
- [x] **SOTA Mind-to-World Synthesizer & Dual-Mode Architect Wizard**:
  - Clean Slate standalone world generation and in-situ non-destructive map injections.
  - Generates full single-player campaigns, verdant valleys, desert canyons, and asteroid outposts.
- [x] **Unreal Academy & Illusion Tricks Compendium**:
  - 30+ classic optical illusions, 1:16 scale skyboxes, WarpZone infinite corridors, and map deconstructions.
- [x] **World-Class Public Web Suite (`public_html/`)**:
  - 7 standalone pages with dynamic 5-era Unreal Theme Switcher (Liandri Gold, Na Pali Sanctuary, UE5 Nanite, 1998 Retro, Skaarj Orbital), 60fps vector canvas, and live CSG room builder.
- [x] **Agentic Sacred Covenant Integration**:
  - Full codification of Kirk LaSalle's 10 Laws of AI Supremacy into core governance and documentation.

---

### 👁️ Phase 2: Multi-Modal Vision & Real-Time Viewport Spatial Perception (Q4 2026)

*Status: 🟡 In Progress / Scheduled (v3.2.0 – v3.4.0)*

**Approved:** [`docs/PROPOSAL_Valley_Fortress_Vision_UI_Reliability_Elevation.md`](docs/PROPOSAL_Valley_Fortress_Vision_UI_Reliability_Elevation.md) — implementation authorized by Kirk LaSalle on 2026-08-30.

- [x] **Reference-to-World foundation:** Separate red operator annotations from source pixels, extract clean edges, classify macro landmarks, and produce a reviewable normalized scene graph before geometry synthesis.
- [x] **Valley Fortress blockout gate:** Automated macro-span, east/west balance, skybox, watertightness, and PlayerStart gate (`ValleyBlockoutGate.verify` in `core/runtime_qa.py`).
- [x] **Runtime playability gate:** Watertight geometry, PlayerStart capsule fit, support surfaces, pickup embedding, log warning gates, and game-boot log certification (`RuntimeQACertifier.certify_map_package`).
- [x] **Skybox acceptance test:** Verify `SkyZoneInfo`, isolated subtractive sky chamber, visible `FakeBackdrop` surfaces, clean sky textures, and skybox screenshot (`SkyboxAcceptanceGate.verify`).
- [x] **Chat artifact foundation:** Add document/image/viewport attachments with size bounds, hashing, local staging, and removable per-turn state.
- [x] **Provider/model restoration foundation:** Restore profile resolution and preserve the visible provider/model/base URL/key configuration tab.
- [x] **Fast engine inventory foundation:** Add quick configured/common-path inventory and per-profile verification while retaining deep scan.
- [x] **Cockpit UX elevation foundation:** Add the primary authoring rail above the Quick Architect Palette while preserving utility controls and advanced features.
- [x] **Short- and long-term graph memory foundation:** Persist artifacts and reference scene-graph relationships in SQLite.
- [x] **Provider capability negotiation foundation:** Add declared vision/tool badges, background endpoint test action, and analysis/execution role controls.
- [x] **Reference-driven macro compiler foundation:** Consume normalized reviewed landmarks to generate deterministic macro coordinates and a separate standard-detail blockout tool.
- [x] **Runtime QA foundation:** Add deterministic map-save gating, actor-manifest checks, editor-log warning gates, and portable build manifests.
- [x] **Observable build orchestration:** Report world, geometry, actor, and compile stages and stop on first command failure.
- [x] **Full runtime QA harness:** Add engine collision-fit queries, map identity confirmation, post-build screenshot analysis, and successful game boot confirmation (`core/runtime_qa.py`, `EngineController.certify_map_build`).
- [ ] **Engine-integrated runtime certification:** Run live `UnrealEd.exe` + `UnrealTournament.exe` interactive sign-off against the new Phase 2.5 QA harness.
- [x] **Viewport visual smoke gate foundation:** Detect empty captures and the known opaque/red upper-surface failure pattern.
- [x] **Measured edge profile foundation:** Persist normalized per-column edge density alongside the scene graph.
- [x] **Artifact multimodal adapters:** Pass bounded document/image parts to providers that explicitly support them.

- [x] **High-Fidelity 4K Viewport Inspection**:
  - Win32 DPI-aware screen capture (`SetProcessDpiAwareness`) + child-HWND `PrintWindow` capture.
  - Multi-viewport capture (Top XY, Front XZ, Side YZ + 3D perspective) and zero-GPU 4-view T3D software rendering.
- [x] **Automated Visual BSP Hole & HOM Glitch Detector (`VisionInspector.analyze_lighting_and_hom`):**
  - Deterministic pixel/border tearing and missing-texture magenta HOM inspection alongside `verify_skybox_screenshot`.
- [x] **Lighting & Shadow Contrast Analyzer (`VisionInspector.analyze_lighting_and_hom`):**
  - Evaluates p10/p90 luminance, contrast ratio, dark-void ratio, and overexposure grades (`optimal`, `too_dark`, `overexposed`, `low_contrast`).

---

### 🔌 Phase 2.5: `unrealed99-mcp`, Layer A Verification & Multi-Engine Drivers (Phases A–D)

*Status: 🟢 Implemented & Verified (`docs/MCP_UNREALED99_GUIDE.md`)*

- [x] **Phase A — Dedicated `unrealed99-mcp` Server (`server/mcp_unrealed.py`, `server/api_server.py`):** 7 fused tools (`ue_status`, `ue_inspect`, `ue_build`, `ue_exec`, `ue_tx`, `ue_capture`, `ue_playtest`), zero-token resources/prompts, `--root` symlink sandbox, `--read-only` mode, destructive-command guard, JSONL audit journal, and Streamable HTTP `POST /mcp` mount.
- [x] **Phase B — Live Scene Graph, Layer A Critic & Zero-GPU Preview (`core/t3d_inspector.py`, `core/t3d_renderer.py`):** `MAP EXPORT` scene-graph parser, delta-first observer, UT99 `17x39` capsule-fit/floor-grounding/skybox/path-gap checks, 1-line spatial `assertions`, relational placement helpers (`place_on_floor`, `align_to_wall`, `connect_portal`), 4-view software PNG renderer, transaction/checkpoint rollback (`tx_checkpoint`, `tx_rollback`), log-sentinel sync, Win32 `PrintWindow` capture, and camera auto-framing.
- [x] **Phase C — Pluggable Drivers & Sculta Sidecar (`core/drivers/`, `core/sculta_sidecar.py`):** `BaseEngineDriver` hierarchy (`UE1Win32Driver`, `UE2Win32Driver`, `UE5MCPDriver` for UE 5.8/5.9 HTTP MCP & 5.4–5.7 Remote Control), MIT-safe external `ScultaSidecar` subprocess bridge, and `.obj` -> `PolyFlags=32` Semi-Solid UT99 `.t3d` converter.
- [x] **Phase D — Native OldUnreal 469e In-Process Bridge (`core/drivers/ue1_native_bridge.py`, `native/ue1_469e_bridge/`):** Loopback `127.0.0.1` JSON-RPC 2.0 C++ DLL scaffold (`UahEditorBridge.dll`) with bearer-token handshake, synchronous `GEditor->Exec`, `ULevel` collision queries, `UahAuditCommandlet.uc`, and `UCCCommandletRunner`.

---

### 🐝 Phase 3: Swarm Architecture & Multi-Agent Collaborative Design (Q1 2027)

*Status: 🟢 Implemented & Verified (`core/swarm_orchestrator.py`, `docs/PHASES_3_5_SWARM_CI_TRANSPILER_GUIDE.md`)*

- [x] **Specialized Deterministic Swarm Roles over `.nexus` AMTP v3.0** *(current implementation executes deterministic 4-stage blackboard synthesis; dynamic LLM-driven sub-agent negotiation is Planned / R&D)*:
  - 🏗️ **Master Architect Agent** (`MasterArchitectAgent`): Designs hub/wing topology, relational portals, semi-solid columns, and skybox chambers.
  - 🎨 **Aesthetic & Lighting Agent** (`AestheticLightingAgent`): Solves HSV values (`LightHue`, `LightSaturation`, `LightBrightness`) and verified texture themes.
  - 🧭 **Navigation & Balance Agent** (`NavigationBalanceAgent`): Places floor-cleared `PlayerStart`s, `<= 512 UU` `PathNode` lattices, and pickups.
  - 👾 **Encounter & Objective Agent** (`EncounterObjectiveAgent`): Places DM powerups, CTF `FlagBase`s, RPG `TranslatorEvent`/NPCs, or ONS `PowerCore`s.
- [x] **Real-Time Swarm Micro-Broadcasts**:
  - Chirpy telemetry milestones & AMTP v3.0 inter-agent handoffs via `NexusBridge.broadcast_swarm_milestone` and `send_swarm_handoff`.

---

### 🧪 Phase 4: Headless CI/CD Level Synthesis & Automated Bot QA Testing (Q2 2027)

*Status: 🟢 Implemented & Verified (`tools/uah_build.py`, `core/bot_qa_simulator.py`)*

- [x] **Headless Map Compiler & Validator Pipeline**:
  - CLI tool (`uah-build.bat` / `python -m tools.uah_build`) supporting `--preset`, `--swarm`, `--render-preview`, `--certify`, `--transpile-to`, and `--ucc-make`.
- [x] **Automated 16-Bot Simulation & Heatmap Logging**:
  - `BotSimulationQA` headless `UCC.exe server` launcher, log analyzer (death heatmap bins, pickup frequencies, navigation bottlenecks, `navigability_score`), and top-down PNG heatmap renderer.

---

### 🌐 Phase 5: Cross-Engine Universal Level Transpiler (Q3-Q4 2027)

*Status: 🟢 Implemented & Verified (`core/level_transpiler.py`)*

- [x] **Bidirectional Map Transpilation**:
  - `UniversalLevelTranspiler` via `uah.level_ir.v1`: `UE1 <-> UE2.5`, `UE1/UE2.5 -> UE5` (cm `.obj` meshes, `ue5_scene.json`, Lumen RGB lights, `import_to_ue5.py`), and `UE5 -> UE1` (grid-snapped watertight subtractive CSG `.t3d` validated by Layer A).
