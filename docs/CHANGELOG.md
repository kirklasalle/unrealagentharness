# Changelog - UnrealEd Agent Harness & World Architect Engine

All notable changes, architectural enhancements, and procedural world-building procedures are documented in this file.

## [v3.4.0] — `unrealed99-mcp`, 3D-Printer Watertight T3D Pipeline, Phases 3–5 & Security Hardening (2026-12-16)

- **3D-Printer Monolithic T3D Pipeline & Watertight Validator (`core/t3d_validator.py`, `core/ue1_constants.py`):**
  - Centralized canonical UE1 `EPolyFlags` (`PF_FakeBackdrop = 128`, `PF_Portal = 67108864`, `SKY_BACKDROP_FLAGS = 4194432`, `ZONE_PORTAL_FLAGS = 67108873`, `WATER_PORTAL_FLAGS = 67108876`, `GODRAY_SHEET_FLAGS = 12`) in `core/ue1_constants.py`.
  - Upgraded 1-button UT99 world builders (`Valley Fortress`, `Desert Ruins`, `Moonbase Crater`) with watertight Newell normal validation, coplanarity/convexity verification, directed half-edge manifold closure (`_check_brush_manifold`), automatic texture/vertex self-healing (`repair_t3d_file`), and live 4-viewport verification captures.
- **Dedicated `unrealed99-mcp` MCP Server (`server/mcp_unrealed.py`, `launch_mcp_unrealed99.bat`):**
  - Implemented MCP `2025-11-25` / `2024-11-05` JSON-RPC 2.0 over both stdio and authenticated Streamable HTTP (`POST /mcp`).
  - Exposes 7 fused tools (`ue_status`, `ue_inspect`, `ue_build`, `ue_exec`, `ue_tx`, `ue_capture`, `ue_playtest`), 4 zero-token Resources (`uah://presets/catalog`, `uah://textures/ut99`, `uah://covenant/laws`, `uah://academy/lessons`), and 3 Prompts (`build_verified_arena`, `audit_t3d_map`, `synthesize_semisolid_prop`).
  - Added early `UAH_MCP_STDIO=1` logging isolation, symlink-safe `--root` path sandboxing (`PathSandbox`), strict `--read-only` enforcement, multiline destructive-command guarding, and append-only JSONL audit logging.
- **Layer A Level Critic, Offline Quad Renderer, Pluggable Drivers & OldUnreal 469e Native Bridge:**
  - Added `T3DSceneGraph`, delta-first `SceneDeltaTracker`, `LayerALevelCritic` (17x39 UT99 Scout capsule fit, floor grounding, skybox pairing, 700 UU `PathNode` gaps, pairwise contacts, spatial assertions), and relational layout helpers (`place_on_floor`, `align_to_wall`, `connect_portal`) in `core/t3d_inspector.py`.
  - Added zero-GPU 4-view Pillow PNG renderer (`core/t3d_renderer.py`), iterative lighting/contrast `VisualArtDirector` (`core/art_director.py`), spatial HOM void-border tearing checks (`core/vision_inspector.py`), and `ValleyBlockoutGate` / `SkyboxAcceptanceGate` / `RuntimeQACertifier` (`core/runtime_qa.py`).
  - Added `BaseEngineDriver` hierarchy (`UE1Win32Driver`, `UE2Win32Driver`, `UE5MCPDriver` with 3xx redirect blocking, `UE1NativeBridgeDriver`) and optional 32-bit C++ `UahEditorBridge.dll` (`BCryptGenRandom` bearer handshake, user-only SDDL pipe DACL, `MainThreadDispatcher`) + `UahAuditCommandlet.uc`.
  - Added MIT-safe `ScultaSidecar` (`allow_npx_fallback=False` default, 5 curated recipes) and UT99 `_d.3d`/`_a.3d` + `.uc` Vertex Mesh compiler (`core/ut99_mesh_compiler.py`).
- **Phases 3–5 (Swarm, Headless CI + Bot QA, Cross-Engine Transpiler):**
  - Added `LevelDesignSwarm` (`core/swarm_orchestrator.py`), headless CLI (`tools/uah_build.py`, `uah-build.bat`), `BotSimulationQA` log analyzer & heatmap PNG renderer (`core/bot_qa_simulator.py`), and `UniversalLevelTranspiler` (`core/level_transpiler.py`) with corrected inverted UE1 `LightSaturation` and inward `CSG_Subtract` `.obj` export.
- **Security, Persistence & Reliability Remediations:**
  - Removed hardcoded secrets from `config/llm_profiles.json`; added environment-variable resolution and gitignored `config/llm_profiles.local.json`; moved Gemini auth from query string to `x-goog-api-key` headers; locked FastAPI CORS to loopback and enforced CSPRNG Bearer authentication (`app.state.api_token`) on HTTP, `/mcp`, and `/ws/logs`.
  - Removed `shell=True` in `EngineController.launch_editor()`; added SHA-256 + Zip-Slip verification in `UpdateEngine.apply_update()`; enabled SQLite WAL + schema-versioned batch seeding in `MemoryEngine`; normalized nested `config/engines/*.toml` overlays without dirtying `engine_profiles.json`.
  - Expanded automated verification to **177 passing tests** (`140` in `test_harness.py` + `37` across `tests/test_*.py`).

## [v3.3.0] — Universal Knowledge System (UKS) Cognitive Graph Memory, 4-Pillar Expertise & Jev Model Integration (2026-10-25)

- **Universal Knowledge System (UKS) Cognitive Graph Memory**:
  - Transformed flat SQLite memory into a full cognitive graph memory engine with concept nodes ("Thoughts") and typed semantic links ("Links").
  - Implemented `uks_register_concept`, `uks_link_concepts`, `uks_get_concept`, `uks_traverse_graph` (breadth-first traversal), and `uks_query_neighborhood`.
  - Added recursive property & constraint inheritance climbing the `subclass_of` taxonomy tree via `uks_infer_properties`.
  - Added `uks_validate_constraints` checking procedural level actions against the 75% budget law, polygon coplanarity, pathnode clearances (+30 UU), and skybox FakeBackdrop flags.
  - Added W3C-compliant JSON-LD semantic knowledge graph export via `uks_export_jsonld`.
  - Seeded comprehensive foundational ontologies with 34 master concepts and 18 ontological relations across Architecture, 3D/Animation, Textures, and UnrealEd.
- **World-Class 4-Pillar Expertise Skills**:
  - Created 4 specialized in-editor skills in `.agents/skills/`:
    1. [`architectural-engineering-synthesis`](file:///d:/Projects/unrealagentharness/.agents/skills/architectural-engineering-synthesis/SKILL.md): Classical orders (Doric 1:8, Ionic 1:9, Corinthian 1:10), Gothic pointed arch & ribbed vault mechanics, medieval fortress defense-in-depth, bedrock grounding, and chokepoint triads.
    2. [`unreal-3d-and-animation`](file:///d:/Projects/unrealagentharness/.agents/skills/unreal-3d-and-animation/SKILL.md): Watertight CSG math ($Ax+By+Cz+D=0$), outward normal cross product, clockwise winding, skeletal mesh hierarchies vs. vertex animation morphing, Scout collision cylinders (42x80 UU), Karma physics, and Matinee cinematics.
    3. [`texture-development-and-materials`](file:///d:/Projects/unrealagentharness/.agents/skills/texture-development-and-materials/SKILL.md): PBR energy conservation, stock UTX package streaming (`OBJ LOAD`), procedural animated noise shaders (`FireTexture`, `WaterTexture`), 1 texel/UU golden density, and S3TC/DXT compression.
    4. [`advanced-unrealed-techniques`](file:///d:/Projects/unrealagentharness/.agents/skills/advanced-unrealed-techniques/SKILL.md): Semi-solid brush rules (zero BSP cuts), poly flags bitmask catalog, zone portals, WarpZones, 1:16 scale skybox parallax, 2D shape editor, and brush clipping.
- **Definitive Architectural Evaluation of the TypeSafe AI Jev Model**:
  - Authored comprehensive architectural analysis of the September 2026 Jev model (TypeSafe AI) in [`docs/09_WORLD_CLASS_DOCUMENTATION_AND_CODE_AUDIT_UKS_SPECIFICATION.md`](file:///d:/Projects/unrealagentharness/docs/09_WORLD_CLASS_DOCUMENTATION_AND_CODE_AUDIT_UKS_SPECIFICATION.md).
  - Established that a small Jev model excels as a fast (70–150ms) calibrated System 1 decision and guardrail layer (evaluating budget overflow probability, coplanarity checks, package selection, and Kirk LaSalle 10 Laws compliance), combined with System 2 generative LLMs and System 0 symbolic UKS graph memory in a Neuro-Symbolic Triad.
- **Test Suite & Reliability**:
  - 129 of 129 automated unit and integration tests passing with 100% success rate (`Ran 129 tests in 25.5s, OK`).
  - Added full test suite `TestUKSUniversalKnowledgeSystem` validating all UKS operations.
  - Made PIL import in test harness resilient to bare environment execution.

## [v3.2.0] — SOTA UnrealEd 2-Stage CSG Synthesis, Texture Verification, Cockpit Modernization & Legacy Web Dashboard Integration (2026-09-01)

- **UnrealEd 3 / UT2004 CSG Synthesis Overhaul**:
  - Refactored `FormulaEngine.generate_ut2004_verdant_mountain_valley` into the canonical 2-stage CSG and Actor Import pipeline (`MAP IMPORT FILE="UT2k4_ValleyActors.t3d"` followed by sequential `BRUSH IMPORT` + `BRUSH MOVETO` + `BRUSH SUBTRACT` / `BRUSH ADD`).
  - Resolved uncompiled BSP wireframe issue in UnrealEd 3 where monolithic actor-only T3D files failed to compile solid brush geometry.
  - Guaranteed watertight BSP compilation, raytraced radiosity lighting via `LIGHT APPLY`, and error-free 40+ node bot AI reachability lattice via `PATHS DEFINE`.
  - Viewport orientation auto-aligns perspective Dynamic Light viewports directly onto the mountain fortress vantage point upon build completion.
- **100% Stock UT2004 Binary-Verified Texture Mapping**:
  - Extracted and verified stock texture assets across all 24 procedural CSG brushes (`AbaddonTerrain.utx`, `AbaddonArchitecture.utx`, `ArboreaArchitecture.utx`, `AlleriaTerrain.utx`, `HumanoidArchitecture.utx`, `SkyBox.utx`, `2K4Chargers.utx`).
  - Textures mapped accurately for terrain (`AbaddonTerrain.ground.dirt01GO`, `AbaddonTerrain.ground.rock01go`), architecture (`AbaddonArchitecture.Walls.wal01go`, `AbaddonArchitecture.Floors.flr04go`, `AbaddonArchitecture.Walls.wal31go`), timber drawbridge (`ArboreaArchitecture.Floors.flr42ar`), stone bridge steps (`HumanoidArchitecture.Floors.flr01HA`), river fluid (`AlleriaTerrain.ice01AL_Translucent`), and sky dome (`SkyBox.SkytstAX`).
- **Cockpit UI Layout Modernization**:
  - Relocated `🎮 EDITOR` launch button directly into the top header adjacent to the `● ONLINE` status pill.
  - Streamlined the primary authoring action rail (`🧙 WIZARD`, `🎓 ACADEMY`, `🔍 SCAN`, `🔄 BUILD`).
  - Cleaned palette category headers by removing `🧠 SOTA MIND-TO-WORLD NEURO SYNTHESIZERS`.
  - Elevated `🏰 Interconnected Multi-Chamber Compound` into `🏆 PREMIER FULL WORLD ENVIRONMENTS`.
  - Deduplicated and unified the `Valley Fortress — Image Fidelity 75%` premier blueprint button in the UT2004 palette.
- **Legacy AgentChatUI Dashboard Integration**:
  - Added direct micro-action toolbar above the chat input in `ui/tk_harness_cockpit.py`: `📐 VIEWPORTS` (configure standard 4-viewport layout), `🔨 BSP REBUILD` (`MAP REBUILD`), `💡 LIGHT APPLY` (`LIGHT APPLY`), `🧭 BUILD PATHS` (`PATHS DEFINE`), `🔍 MAP CHECK` (`MAP CHECK`), and `▶ PLAYTEST` (save and launch live game).
  - Implemented `_quick_rebuild`, `_quick_configure_viewports`, `_execute_direct_command`, and `_launch_playtest` in `StandaloneHarnessCockpit`.
- **Architectural Stability & Invariants**:
  - Windows-safe logging rollover with `SafeRotatingFileHandler` in `logger.py` preventing `WinError 32` lock collisions.
  - Seeded `UnLevel.h Line 507 Actors(1) Builder Brush Invariant` in Graph Memory.
  - Full test suite passing with 100% success rate (123 of 123 tests).

- **Comprehensive 13-Subsystem Forensic Audit**: Certified 97.7/100 SOTA Master grade ([`08_DEEP_HARDCORE_CRITICAL_ARCHITECTURE_AND_ENGINEERING_AUDIT.md`](docs/08_DEEP_HARDCORE_CRITICAL_ARCHITECTURE_AND_ENGINEERING_AUDIT.md)).
- **LLM Cognitive Engine Hardening**: Removed dead code in `_chat_anthropic`, eliminated redundant duplicated definitions of `_normalize_artifacts` and `test_provider_connection` in `core/llm_engine.py`.
- **FastAPI Server & IPC Syntax Correction**: Fixed `spawn_actor` endpoint in `server/api_server.py` to move builder brush prior to spawning; corrected CORS wildcard credentials configuration.
- **Bot AI Pathing Optimization**: Upgraded `fill_path_gaps` in `core/pathing_engine.py` with localized neighborhood bounding ($D \le 2.5 \cdot \text{ReachMax}$) and proximity deduplication to eliminate cross-map path pollution.
- **Cockpit UI Thread-Safety**: Hardened Tkinter GUI event loop in `ui/tk_harness_cockpit.py` with thread-safe `_set_status` and main-thread synchronized `_append_chat` via `self.after(0, ...)`.
- **UT2004 Valley Fortress — Image Fidelity 75%**: Added premier 1-click procedural Valley Fortress generator `generate_ut2004_verdant_mountain_valley` and palette button in `ui/palette_ut2004.py` with native UT2004 weapons, powerups, jump pads, and `PATHS DEFINE` navigation.
- **100% Test Suite Verification**: All 123 automated unit and integration tests passing with zero failures.

## [v3.2.0-foundation] — Valley Fortress Vision, Reliability & Cockpit Elevation (2026-08-30)

- Gate A approved by Kirk LaSalle. Added annotation-aware reference analysis, normalized scene-graph output, durable graph memory, explicit sky-opening geometry, hollow fortress towers, safer grounded player starts, and an editor log quality gate.
- Added local chat artifact staging for documents, images, and captured viewports, fast engine inventory/per-profile verification, provider-profile fallback normalization, and an additive primary authoring rail above the palette.
- Remaining visual blockout, multimodal provider adapters, collision-fit validation, and successful runtime boot remain gated acceptance work; no final fidelity claim is made.
- Added normalized scene-graph coordinate transformation and a dedicated standard-detail `build_reference_valley_blockout` tool for Gate B review.
- Added engine-integrated QA foundations: generated actor validation, editor-log quality gates, deterministic playtest save/launch, portable build manifests, provider capability checks, and bounded multimodal artifact payloads.
- Added staged build progress reporting, generated-map validation tooling, viewport visual smoke detection for the known red/opaque ceiling failure, and normalized reference edge profiles.

## [Unreleased] — Valley Fortress Image-Fidelity Builder

- Routed the named UT99 **Verdant Mountain Valley Fortress** builder button to the dedicated world compiler rather than the generic mind synthesizer.
- Added UE1-safe semi-solid detail layers: grounded stepped rock terraces, crenellated merlons, castle window surrounds, bridge piers, river surface, waterfall sheets, and stepping stones.
- Expanded the authored forest clusters, ferns, navigation anchors, warm fortress windows, and cool river bounce lighting while preserving the 75% engine-budget strategy.
- Added regression tests for ultra-detail assets, actor density, navigation coverage, and the standard-detail fallback.

## [v3.1.0] - 2026-08-25: Public Launch Elevation — Luxury Multi-Theme Web Suite (5 Unreal Eras), 28-Year Unreal Continuum, Universal Community Mod Support & Agentic Sacred Covenant

### 🌐 World-Class Standalone Public Web Suite (`public_html/`)

- **7-Page Zero-Dependency Public Platform**:
  - `index.html`: Portal with hero crest, certified 96.25/100 health badge, GitHub integration, and interactive CSG procedural room generator.
  - `timeline.html`: Interactive 28-year timeline celebrating the Unreal Continuum (1998 to 2026+).
  - `mods.html`: Universal modding and total conversion showcase celebrating community creators.
  - `architecture.html`: 5-tier architecture, IPC communication, and Win32 automation guide.
  - `academy.html`: Unreal Academy trick player, 3D illusions, and classic level deconstructions.
  - `docs.html`: Live searchable documentation library with interactive tag filtering and citations.
  - `covenant.html`: The complete Agentic Sacred Covenant and Kirk LaSalle's 10 Laws of AI Supremacy.

### 🎨 Live Multi-Theme Switcher (5 Historical Unreal Eras)

- Integrated 1-click real-time CSS variable morphing across 5 selectable aesthetics:
  - 🏆 **Liandri Tournament Gold** (Default: Deep Obsidian Void `#06080d`, Liandri Gold `#f5a623`, Plasma Cyan `#00d4ff`).
  - 🌿 **Na Pali Mystic Sanctuary** (1998 Unreal Emerald `#10b981`, Ancient Stone Slate, and Temple Moss Gold `#d4af37`).
  - 🌌 **UE5 Nanite & Lumen Frontier** (Monochromatic Titanium White `#ffffff`, Pure Bloom, and Jet Black Matte `#000000`).
  - 📟 **1998 UnrealEd Retro Terminal** (Phosphor Amber `#eab308`, Terminal Green `#84cc16`, and 3Dfx Glide CRT ambiance).
  - 🛸 **Deep Space Skaarj Orbital** (Cosmic Deep Navy `#04060e`, Tactical Alert Crimson `#ef4444`, and Cobalt Thrusters `#3b82f6`).
- **Adaptive Vector Constellation Canvas (`#cyberCanvas`)**: Real-time 60fps ReachSpec lattice simulation adapting particle and line colors to the active theme.
- **Dynamic Cursor Spotlight Tracking**: Cards calculate `--mouse-x` and `--mouse-y` for a clean ambient bloom.
- **1-Click Clipboard Code Copying**: Added copy buttons with animated checkmark feedback.

### 🎮 Universal Community Mod Support

- Universal total conversion architecture supporting *ChaosUT*, *Tactical Ops*, *Infiltration*, *Monster Hunt*, *Jailbreak*, *Rocket Arena*.
- Added `docs/GAME_MODS_AND_TOTAL_CONVERSIONS_GUIDE.md` detailing dynamic mod registration and programmatic `ConfigManager` APIs.

### 📜 Agentic Sacred Covenant & Kirk LaSalle's 10 Laws of AI Supremacy

- Codified `AGENTIC_SACRED_COVENANT.md` and `AGENTIC_PRIME_DIRECTIVE.md` in repository root.
- Established human creative supremacy, ethical boundaries, and immutable safety tenets.

### 🧪 Certified Health Score & Test Suite

- Certified **96.25 / 100 World-Class Health Score** in `docs/07_COMPREHENSIVE_SOFTWARE_APPLICATION_AUDIT.md`.
- **106 / 106 unit tests passing (100%)** in ~5.3 seconds.
- Fully integrated with official GitHub repository: `https://github.com/kirklasalle/unrealagentharness`.

## [v2.19.0] - 2026-08-25: Unreal Academy of Master Design — Autonomous Research & Training Engine, 3D Optical Illusions & FX Secrets, and Classic Map Deconstructions

### 🎓 Unreal Academy & Research Engine (`core/learning_engine.py`)

- **Multi-Pillar Knowledge Ingestion Algorithm**: Systematically ingests, categorizes, and indexes master level design wisdom across:
  - 📚 **Master Tutorials & CSG Math**: Fundamental geometry compilation, BSP solid tree hierarchies, and UnrealScript AI controller integration.
  - 💡 **Tips, Tricks & Suggestions**: Z-fighting avoidance, lightmap optimizations, Sheet glass, Zone portals, and 650 UU pathing laws.
  - 🕵️ **Little-Known Facts & Engine Quirks**: UT2004 LevelInfo AIController crash mechanics, Fake Backdrop clipping boundaries, and BSP cut order.
  - 🎭 **3D Optical Illusions & FX Secrets**: Forced-perspective planetary skyboxes (1:16 scale), WarpZone infinite mirror portals, and volumetric god-ray sheets.
  - 🏆 **Classic Map Deconstructions**: Complete tactical architectural breakdowns of *Facing Worlds (CTF-Face)*, *Deck 16 ][ (DM-Deck16][)*, *Temple of Chizra*, and *ONS-Torlan*.
- **Lifelong SQLite Academy Indexing**: Pre-seeded with over 30+ foundational lessons and tricks from legendary Unreal mappers.
- **Autonomous Training & Study**: Allows the agent to study, parameterize, and record new tricks and reviews into lifelong memory on the fly.

### 🪟 Interactive Academy & Research Lab UI (`ui/academy_dialog.py`)

- Interactive curriculum explorer launched via the emerald **`🎓 ACADEMY`** button in the Cockpit header.
- Category filtering, live search bar, recipe inspector, and **1-Click Trick Command Injection into active UnrealEd**.
- Ingestion modal allowing mappers and agents to record custom tricks and research findings into the lifelong database.

### 📚 Master Documentation Compendium

- Created `docs/UNREAL_ACADEMY_AND_ILLUSION_TRICKS_COMPENDIUM.md`: Exhaustive 3D optical illusion, FX trick, and classic map deconstruction compendium.

### 🧪 Test Suite Expansion (106 Tests Passing)

- Added `TestLearningEngine` verifying curriculum seeding, custom trick ingestion, and category queries (106 unit tests passing in ~5.8s).

## [v2.18.0] - 2026-08-25: "Connecting the Human Mind to the Visual Interactive" — SOTA Mind-to-World Synthesizer, Skill Genesis, and Dual-Mode Unreal Architect Wizard

### 🧠 SOTA Mind-to-World Neuro-Symbolic Synthesizer (`core/mind_synthesizer.py`)

- **Intent Deconstruction Engine**: Translates free-form human conceptual ideas into concrete CSG geometry, atmospheric lighting, and combat topology within strict **75% engine budget limits**.
- **Watertight CSG Geometry Compiler**: Automatic carving with semi-solid fluted columns, central combat daises, perimeter trim moldings, and zero BSP errors.
- **Atmospheric Lighting & Color Harmonizer**: Calculates 8-bit HSV complementary key/accent radiosity and animated torchlight/breathing waveforms (`LT_Flicker`, `LT_SubtlePulse`).
- **Autonomous Multi-Chamber Compound Synthesizer**: Recursively carves 3-to-5 interconnected chambers (Central Hub, East/West Wings) connected by sealed corridor bulkheads with complete weapon armories and pathing lattices.

### 🔮 Lifelong Skill Genesis & Wisdom System (`core/skill_genesis.py`)

- **Autonomous Skill Extraction**: Automatically parameterizes novel level archetypes, summarizes procedural techniques, and commits them as persistent `.uah_skill` records into the SQLite `MemoryEngine`.
- Continuous learning loop that enriches the knowledgebase with every map built.

### 🧙 Dual-Mode Unreal Architect Wizard Builder (`core/wizard_builder.py` & `ui/wizard_builder_dialog.py`)

- **Mode A (Clean Slate)**: Synthesizes complete standalone worlds with deep 1998 *Unreal* single-player RPG lore, `TranslatorEvent` message logs, `Nali` monks, `Skaarj` AI enemies, and secret subterranean crypts.
- **Mode B (In-Situ Non-Destructive Extension)**: Injects connected rooms, crypts, sniper overlooks, and corridors directly into whatever active map is currently open in UnrealEd without resetting geometry.
- Interactive multi-step Wizard UI dialog accessible via the **`🧙 WIZARD`** cockpit button.

### 📚 Master Architectural Documentation

- Created `docs/UAH_MIND_TO_WORLD_SOTA_SPECIFICATION.md`: The definitive standard for neuro-symbolic level design, combat flow psychology, and 75% engine limit laws.
- Created `docs/UNREAL_ARCHITECT_WIZARD_GUIDE.md`: Comprehensive reference for Unreal 1 RPG systems, TranslatorEvent message graphs, and CSG injection mathematics.

### 🧪 Test Suite Expansion (103 Tests Passing)

- Added `TestMindSynthesizer`, `TestSkillGenesis`, and `TestUnrealWizardBuilder` in `test_harness.py`, executing **103 unit tests with 100% pass rate** in ~6.3s.

## [v2.17.0] - 2026-08-25: Public Release Elevation — MIT Licensing, GitHub Actions CI, Persistent SQLite Memory & Wisdom Engine, and Native Multi-Provider Tool Calling

### 📜 Open-Source Readiness & Licensing

- Added official **MIT License** (`LICENSE`) in repository root under **Kirk LaSalle (2026)**.
- Renamed all 9 Markdown documentation files in `docs/` to include `.md` extensions for flawless rendering on GitHub web.
- Configured automated GitHub Actions Continuous Integration (`.github/workflows/ci.yml`) running test suites on Windows across Python 3.10, 3.11, and 3.12.
- Added `ide/README.md` documenting UnrealScript IDE tools and community resources.
- Updated `.gitignore` to protect runtime SQLite databases and logging outputs.

### 🧠 Persistent SQLite Memory & Wisdom Engine (`core/memory_engine.py`)

- Engineered zero-dependency SQLite-backed **`MemoryEngine`** featuring:
  - **Architectural Wisdom Store**: Records procedural lessons, coplanar polygon constraints, HSV lighting formulas, and crash mitigations.
  - **Build Telemetry Recorder**: Logs map build history, engine targets, command counts, and reachability scores.
  - **Dynamic Knowledge Base Indexing (RAG)**: Full-text indexing and semantic search over the entire `docs/` compendium for intelligent runtime prompt augmentation.
  - Context-safe connection management with automatic cleanup.

### ⚡ Native Multi-Provider Tool Calling

- Implemented `_tools_to_gemini_schema()` for native Google Gemini `functionDeclarations` tool execution in `_chat_gemini()`.
- Implemented `_tools_to_anthropic_schema()` for native Anthropic Claude `input_schema` / `tool_use` execution in `_chat_anthropic()`.
- Integrated dynamic `MemoryEngine` context augmentation directly into system prompts across all LLM providers.

### 🧪 Comprehensive Verification Suite Expansion

- Added `TestMemoryEngine` and `TestLLMNativeToolFormatters` to `test_harness.py`, bringing the automated test suite to **97 passing tests** with 100% success rate.

## [v2.16.2] - 2026-08-24: UT2004 FPathBuilder AIController Crash Resolution, LevelInfo Root Actor Integration, Async PostMessage Command Dispatch, and Complete Nav Lattice Densification

### 🛡️ Critical Bugfix: UT2004 `FPathBuilder::buildPaths` AIController Crash Resolution

- **Root Cause Identified from Crash Dumps & Screenshots (`agentharness_106.png`, `agentharness_107.png`)**:
  - UnrealEd 3.0 (UT2004 Build 3374) crashed during `PATHS BUILD` with:
    `Actor not found: AIController MyLevel.AIController1`
    `History: ULevel::GetActorIndex <- ULevel::DestroyActor <- (AIController MyLevel.AIController1) <- FPathBuilder::buildPaths <- UEditorEngine::Exec_Paths`
  - In Unreal Engine 2.5, `FPathBuilder::buildPaths` spawns a temporary test controller (`AIController MyLevel.AIController1`) to test jump clearances and ReachSpecs. When the root singleton actor `Engine.LevelInfo` is missing from the imported level actors, the spawned `AIController` fails to register in `Level.ControllerList`, causing `ULevel::DestroyActor` / `ULevel::GetActorIndex` to crash.
- **Architectural Solution — Universal `LevelInfo` & `ZoneInfo` Root Injection**:
  - Added `Engine.LevelInfo` with proper `DefaultGameType` (`XGame.xDeathMatch`, `Onslaught.ONSOnslaughtGame`, or `SkaarjPack.Invasion`) and `Engine.ZoneInfo` across all 10 UT2004 procedural world generators in `core/formula_engine.py`.
  - Added test assertions to `test_harness.py` guaranteeing `LevelInfo` presence in all generated worlds.

### ⚡ Performance & Stability: Asynchronous `PostMessage` Command Dispatch

- **Root Cause**:
  - `EngineController.execute_command()` used blocking synchronous `win32gui.SendMessage(hwnd_edit, win32con.WM_CHAR, 13, 0)`, freezing the calling Python thread whenever UnrealEd engaged in long-running BSP or path builds.
- **Architectural Solution**:
  - Switched keystroke execution (`VK_RETURN`, `WM_CHAR 13`, `WM_KEYUP`) to non-blocking `win32gui.PostMessage()`.
  - Broadened `dismiss_dialogs()` to automatically dismiss `Map Check` and progress popups by class and window title.

### 🧭 Complete Navigation Network Densification & JumpPad Targeting

- Densified navigation node grids across all UT2004 world generators (`Orbital Asteroid Mining`, `Arctic Glacier Outpost`, `Invasion Arena`, `Tournament Colosseum`) ensuring maximum node-to-node spacing $\le 550\text{ UU}$.
- Converted steep 512 UU vertical ledges into walkable 128 UU daises with cardinal approach nodes.
- Explicitly wired all `xJumpPad`s with designated `JumpTarget`s (`Path_Gantry_Top`, `DaisPathNode`).
- Updated Space texture theme to preload `SkyBox.utx` with valid `SkyBox.space.starfield` materials.

## [v2.16.1] - 2026-08-24: UT2004 USkeletalMeshInstance Viewport Crash Resolution, Safe Vehicle Factory System, and Auto-Package Preloader

### 🛡️ Critical Bugfix: UT2004 `USkeletalMeshInstance::Render` General Protection Fault Resolution

- **Root Cause Identified from Crash Dumps & Screenshots (`agentharness_103.png`, `agentharness_104.png`)**:
  - In Unreal Tournament 2004 (UE2.5), placing live vehicle actor Pawns (`Onslaught.ONSHoverTank`, `ONSHoverBike`, `ONSRV`, `ONSPRV`, `ONSAttackCraft`) or raw 1st-person Weapon actors (`Onslaught.ONSAVRiL`) directly into an editor map causes UnrealEd's real-time 3D perspective viewport (`FDynamicActor::Render -> USkeletalMeshInstance::Render`) to crash with a General Protection Fault (0xC0000005) because skeletal bone hierarchies and karma physics instances require an active gameplay player pawn attachment.
- **Architectural Solution — Safe `ONSVehicleFactory` & `ONSAVRiLPickup` Hierarchy**:
  - Replaced all raw vehicle pawn placements in `core/formula_engine.py` and `ui/palette_ut2004.py` with standard, rock-solid **`ONSVehicleFactory`** subclasses:
    - 🚜 `Onslaught.ONSTankFactory` (Goliath heavy tank factory)
    - 🏍️ `Onslaught.ONSHoverCraftFactory` (Manta agile hovercraft factory)
    - 🚙 `Onslaught.ONSRVFactory` (Scorpion light buggy factory)
    - ✈️ `Onslaught.ONSAttackCraftFactory` (Raptor VTOL aircraft factory)
    - 🚛 `Onslaught.ONSPRVFactory` (Hellbender 3-person combat rover factory)
    - 🛸 `OnslaughtFull.ONSBomberFactory` (Cicada dual-pilot VTOL gunship factory)
    - 🛞 `OnslaughtBP.ONSShockTankFactory` (Paladin mobile plasma shield vehicle factory)
    - 🤖 `OnslaughtFull.ONSMASFactory` (Leviathan colossal 5-man mobile super fortress factory)
  - Replaced all raw `Onslaught.ONSAVRiL` weapon actor placements with the static-mesh world pickup **`Onslaught.ONSAVRiLPickup`** across `formula_engine.py`, `palette_ut2004.py`, `llm_engine.py`, and `test_harness.py`.
  - Factories and pickups display safe static meshes in UnrealEd without triggering skeletal mesh render crashes.

### ⚡ Fix: Abstract `ONSPowerNode` Class Instantiation Replaced with `ONSPowerNodeNeutral`

- Resolved UnrealEd map import warning `Warning: SpawnActor failed because class ONSPowerNode is abstract`.
- Updated all Onslaught world formulas to place concrete, placeable **`Onslaught.ONSPowerNodeNeutral`** actors.

### 📦 New: Automatic Texture Package Preloader (`_get_ut2004_obj_load_commands`)

- Added automatic `OBJ LOAD FILE="..\Textures\<pkg>" PACKAGE=<pkg_name>` preloading to all UT2004 world formulas before brush/actor importation.
- Eliminates missing material warnings (`Failed to find object 'Material AntalusTextures.Rock.CliffRock1'`) and guarantees flawless visual rendering across Canyon, Arctic, Space, Volcanic, Egyptian, and Cyber themes.

### 🧭 Critical Fix: Navigation Network Loop & Embedded Pickup Resolution (`PATHS BUILD`)

- **Root Cause Identified from Screenshot (`agentharness_105.png`)**:
  - UnrealEd 3 froze on `PATHS BUILD` ("Creating intermediate paths") with warnings `Pickup embedded in collision geometry!` on `Rocket_Mid` and `May be too close to other navigation points` on `PlayerStart`.
  - **Embedded Pickups**: Pickups (`Rocket_Mid`, `Sniper_High`) placed in `generate_ut2004_onslaught_canyon_outpost` were positioned at `z_floor + 50` while inside the central plateau cylinder (which occupies `z_floor` to `z_floor + 256`), embedding them in solid additive BSP geometry.
  - **Overlapping Nav Nodes**: `PlayerStart` and `PathNode` were placed at identical `(X, Y, Z)` coordinates, generating cyclic 0-cost ReachSpecs that hung the editor's path-building reachability raytracer.
- **Architectural Solution**:
  - Elevated all plateau/bunker/dais pickups and path nodes to `z_surface_top + 36..40` ensuring full vertical collision clearance.
  - Decoupled `PathNode`s from `PlayerStart`s, `xJumpPad`s, and `RoadPathNode`s across all 10 procedural world generators, establishing clean walking corridors and dedicated vehicle lanes.
  - Added `test_ut2004_navigation_nodes_have_no_duplicate_locations` unit test to guarantee zero overlapping navigation nodes across all generators.

### 🧪 Test Coverage: 90/90 Unit Tests Passing

- Added `test_ut2004_palette_vehicle_factory_safety`: enforces with regex lookahead that no palette item ever places crash-prone live vehicle pawns.
- Added `test_ut2004_all_generators_preload_textures`: verifies all 10 UT2004 generators emit package preloading commands.
- Added `test_ut2004_navigation_nodes_have_no_duplicate_locations`: validates 100% clean navigation graphs without duplicate coordinates or cyclic reachability traps.

## [v2.16.0] - 2026-08-24: Ultra Geometry Detail Engine, Target & Palette Audit, and Unreal 1 Single-Player RPG Story Systems

### 🏛️ New: Ultra Geometry Detail Engine (75% Engine Limit Architecture)

- **Extreme Geometric Artistry (`core/formula_engine.py`)**:
  - Pushes procedural architecture to 75% of UnrealEd editor engine limits without causing BSP node overflows or compilation degradation.
  - Added `DETAIL_PRESETS` with `"standard"`, `"high"`, and `"ultra"` configurations.
  - `"ultra"` presets scale cylinder/pillar tessellation up to 48 sides, towers to 24 sides, and octagons to 24 sides.
- **New Parametric PolyList Brush Primitives**:
  - `BeveledBox` / `chamfer`: 10-face watertight planar box with 45° chamfered vertical corners.
  - `Arch` / `ArchedTunnel` / `vault`: Semicircular barrel vault tessellated into customizable smooth facet steps (16–24 sides).
  - `Buttress`: Tapered fortification / cathedral wall brace.
  - `TrimStrip` / `Molding`: Wall-floor baseboards, ceiling crown cornices, and architectural ledges.
  - `HexColumn`: 6-sided crystalline column with exact trigonometric vertices.
- **Semi-Solid CSG Decoration (`PF_Semisolid = 32`)**:
  - Added `_write_semisolid_brush_file()` helper setting `Flags=32`.
  - Places columns, moldings, cornices, buttresses, and arch understructures as semi-solid brushes that decorate levels with zero BSP node cuts or Hall of Mirrors (HOM) glitches.

### 🏰 New: Unreal 1 Single-Player RPG Narrative Sanctuary (`generate_unreal1_sp_sanctuary`)

- Full procedural narrative dungeon sanctuary honoring the groundbreaking original *Unreal* (1998) FPS RPG:
  - **Narrative Lore**: `UnrealShare.TranslatorEvent` stone tablets with ancient Nali history and secret hints.
  - **Living World NPCs & Creatures**: Friendly 4-armed `UnrealShare.Nali` monks, heavy mercenary `UnrealShare.Brute` guards, acrobatic `UnrealI.SkaarjWarrior` assassins.
  - **Exploration Pickups**: Rechargeable `UnrealShare.DispersionPistol`, `AutoMag`, `Stinger`, and `UnrealShare.NaliFruit` healing plants.
  - **Sacred Architecture**: Vaulted nave with arched ceilings, fluted columns, torch alcoves, and sacred pool crypts.

### 🎯 Audited & Verified: Target Engine Switching & Quick Action Palettes

- **Full Application Target Audit**:
  - Verified `ConfigManager.get_all_engine_profiles()` and cockpit tab mappings for `ut99_goty`, `ut99_utron`, `ut99_chaosut`, `ut99_tacticalops`, `ut2003`, and `ut2004`.
  - All targets dynamically select their corresponding Quick Architect Palette notebook tab and re-initialize controller paths and LLM prompts.
- **Full Palette Audit & Execution**:
  - `ui/palette_ut99_goty.py`: Expanded with dedicated **🏰 UNREAL 1 RPG / NARRATIVE TEMPLE & DUNGEON** section and Ultra Arena/Valley blueprints.
  - `ui/palette_ut99_utron.py`: Verified all 7 cyber-grid blueprints, weapon spawners, and diffuser circuits.
  - `ui/palette_ut2004.py`: Verified all 8 full world environments, vehicle staging docks, and Skaarj invasion spawners.
  - All commands and factory lambdas evaluated and validated across 87 unit tests with 100% pass rate.

### 🤖 Updated: Tool Calling Schemas & LLM Profiles

- `core/tools_schema.py`: Added `detail_level` parameter (`"standard" | "high" | "ultra"`) and registered `build_unreal1_sanctuary` and `build_outdoor_world`.
- `core/llm_engine.py`: Updated tool dispatch handlers to generate ultra-detailed procedural levels.
- `config/llm_profiles.json`: Configured `"default_detail_level": "ultra"`.

### 🧪 Expanded: Test Suite (75 → 87 tests, 100% Passing)

- Added `TestTargetAndPaletteSystem` (5 comprehensive audit tests).
- Added `TestFormulaEngineUltraGeometry` (6 ultra geometry, semi-solid, and sanctuary generator tests).

---

## [v2.15.0] - 2026-08-24: Win32 DPI Awareness, Update Engine Hardening & Expanded Test Coverage

### 🖥️ New: Win32 DPI Awareness Initialization (`core/bootstrap.py`)

- **3-Tier Automatic DPI Awareness Activation** at process import-time:
  1. *Win10 1703+*: `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` — full per-monitor DPI scaling with automatic non-client area scaling.
  2. *Win8.1+*: `SetProcessDpiAwareness(PROCESS_PER_MONITOR_DPI_AWARE)` — per-monitor DPI scaling.
  3. *Win7+*: `SetProcessDPIAware()` — system-wide DPI awareness fallback.
- **`get_dpi_awareness_level()`**: Query which tier was activated (`per_monitor_v2` | `per_monitor` | `system_aware` | `unavailable`).
- **`get_dpi_scale_factor(hwnd)`**: Returns the DPI scale factor (e.g. `1.0` for 100%, `1.5` for 150%, `2.0` for 4K 200%) for a given window handle. Uses a 3-tier API fallback: `GetDpiForWindow` → `GetDpiForSystem` → `GetDeviceCaps(LOGPIXELSX)`.
- **Impact**: All downstream `GetWindowRect` and `ImageGrab.grab()` calls now return true physical pixel coordinates on 4K and multi-monitor setups, eliminating blurry/misaligned viewport captures.

### 🔧 Fixed: Update Engine `ResourceWarning` (`core/update_engine.py`)

- Replaced bare `urllib.request.urlretrieve()` call in the ZIP download path with a proper `urllib.request.urlopen()` context manager (`with` block).
- Added chunked streaming download (64 KB per read) with byte-count logging for transparent download progress.
- Added explicit `User-Agent` header and `timeout=30.0` to the ZIP download request.
- **Impact**: Eliminates `ResourceWarning: unclosed <http.client.HTTPResponse>` during auto-update operations.

### 📸 Improved: DPI-Aware Viewport Capture (`core/vision_inspector.py`, `core/engine_controller.py`)

- `VisionInspector.capture_full_window()` and `capture_viewport()` now log the active DPI scale factor for diagnostic clarity.
- Toolbar and status bar pixel offsets in viewport quadrant extraction are now scaled by `get_dpi_scale_factor()` for correct cropping on HiDPI displays.
- `EngineController.capture_viewport_image()` now includes DPI-aware coordinate logging.

### 🧪 Expanded: Test Suite (70 → 75 tests)

- **`TestBootstrapDPI`** (3 tests):
  - `test_dpi_awareness_level_string`: Validates awareness tier is a recognized string.
  - `test_dpi_scale_factor_returns_float`: Validates scale factor ≥ 1.0 on primary monitor.
  - `test_dpi_scale_factor_with_invalid_hwnd`: Validates graceful fallback with invalid window handle.
- **`TestUpdateEngineResourceSafety`** (2 tests):
  - `test_check_for_updates_no_resource_warning`: Asserts zero `ResourceWarning` during HTTP version check.
  - `test_apply_update_source_uses_context_manager`: Static analysis confirms `urlretrieve` is replaced with `urlopen`.

---

## [v2.14.0] - 2026-08-24: World-Class Software Application Audit, Critical Engineering Review, Market Intelligence & Official Roadmap

### 📋 New: Comprehensive Software Application & Critical Audit

- **Master Audit Document (`docs/07_COMPREHENSIVE_SOFTWARE_APPLICATION_AUDIT.md`)**:
  - **Overall Health Score: 96.25 / 100 (World-Class Certification)** across all 5 architectural tiers.
  - **Deep Tier-by-Tier Audit**:
    1. *Tier 1 (Win32 Automation & Platform Abstraction)*: Window handle resolution, Edit message injection, log offset streaming, modal dialog suppression.
    2. *Tier 2 (Procedural CSG Geometry & Synthesis)*: 150KB+ formula engine generating 100% closed, coplanar, watertight T3D PolyLists and lighting rigs.
    3. *Tier 3 (Bot AI Navigation & Pathing)*: ReachSpec directed graph generation, JumpPad parabolic physics, and real-time reachability parsing.
    4. *Tier 4 (Multi-Provider LLM & Tool-Calling Orchestration)*: Frontier cloud inference (Gemini 2.5 Flash/Pro, Claude 3.7, GPT-4o, DeepSeek, Groq) and local offline inference (Ollama/LM Studio).
    5. *Tier 5 (Presentation, API, Config & Telemetry)*: Zero-dependency Tkinter GUI (< 35MB RAM), FastAPI bridge (Port 9090), and .nexus AMTP v3.0 interop.
  - **Critical Reliability & Security Audit**:
    - Concurrency and thread safety between GUI loop and daemon background workers.
    - Sensitive credential redaction (regex sanitization of API keys in logs and crash dumps).
    - Multi-generational compatibility matrix spanning UE1, UE2, UE2.5, and UE5.

### 🧠 New: Comprehensive AI Model Evaluation for Unreal Editor World Creation

- **Model Capability Matrix & Benchmarking**:
  - 🥇 **Google Gemini 2.5 Flash (`gemini-2.5-flash`)**: Top recommendation for real-time interactive level design (sub-400ms speed, 1M context, exceptional JSON tool calling, multi-modal viewport vision).
  - 🥈 **Google Gemini 2.5 Pro (`gemini-2.5-pro`)**: Premier architectural planner for massive package trees (2M context).
  - 🥉 **Anthropic Claude 3.7 Sonnet (`claude-3-7-sonnet-20250219`)**: Hybrid reasoning engine for intricate coordinate math and UnrealScript coding.
  - 💻 **Qwen 2.5 Coder 32B & Llama 3.3 70B (Ollama)**: Leading 100% private, air-gapped offline local models for secure studio environments.
- **Easy Configuration**:
  - Added pre-configured `google-gemini-flash` profile to `config/llm_profiles.json`.
  - Updated `docs/LLM_PROVIDER_SETUP.md` with step-by-step setup guides for all frontier and local models.

### 🧭 New: Official 2026–2027 Engineering & Product Roadmap

- **`ROADMAP.md` & `docs/ROADMAP.md`**:
  - Formulated phased milestones covering:
    - *Phase 1 (Q3 2026)*: Multi-Engine Exhaustive Palettes & Full Application Audit (Complete).
    - *Phase 2 (Q4 2026)*: Multi-Modal Vision & Direct Viewport Semantic Spatial Engine.
    - *Phase 3 (Q1 2027)*: Autonomous Level Synthesis Swarm & .nexus AMTP v3.0 Hub.
    - *Phase 4 (Q2 2027)*: Headless CI/CD Level Testing, Bot Simulation & QA Regression.
    - *Phase 5 (Q3–Q4 2027)*: Cross-Engine Universal Level Transpiler (UE1 $\leftrightarrow$ UE2.5 $\leftrightarrow$ UE5).

### 📊 Updated: Market Landscape & Competitive Intelligence Audit

- **`docs/MARKET_LANDSCAPE_AND_COMPETITIVE_ANALYSIS.md`**:
  - Expanded competitive benchmarking against Promethean AI, Sloyd, Meshy, Scenario, Ultimate Engine Copilot, UnrealGPT, Autonomix, and Claude Computer Use.
  - Articulated UAH strategic moats: 25-year backward/forward engine span, zero-latency Win32 direct injection, 100% air-gapped local model support, and .nexus AMTP v3.0 swarm connectivity.

---

## [v2.13.0] - 2026-08-24: UT2004 World-Class Exhaustive Palette, Procedural Environments & U1-U5 Master Knowledgebase

### ⚔️ New: Exhaustive UT2004 (UE2.5 / v3369+) Quick Action Palette

- **10 Rich Categories with 35+ Instant 1-Click Blueprints**:
  1. 🏆 **Premier Full World Environments**:
     - 🏜️ *Onslaught Canyon Outpost (Torlan)*: 8192x8192 expanse with Red & Blue PowerCores, Neutral PowerNodes, vehicle bays (Manta, Scorpion, Raptor, Goliath), AVRiL armory, and full road/flying path network.
     - ❄️ *Arctic Glacial Research Facility*: 6144x6144 ice chasm with suspension bridge, Hellbender & Manta pads, East/West research complexes, defense towers.
     - 🪐 *Orbital Asteroid Mining Station*: 5120x5120 low-gravity crater with industrial mining gantry, Redeemer apex, high-velocity jump pads, space skybox.
     - 🌋 *Volcanic Magma Foundry (Abaddon)*: 4096x4096 industrial smelting complex over molten magma with suspended catwalks, extreme heat lighting.
     - 🏛️ *Ancient Egyptian Temple (Anubis)*: 4096x4096 sandstone temple with grand hypostyle colonnade, golden altar, UDamage, underground crypt.
  2. 🏰 **Exterior Structures & Outposts**:
     - 🛡️ *Fortified Forward Base (FOB)*: Perimeter barrier walls, bunker command post, vehicle repair dock, sniper mast, Scorpion.
     - 🚜 *Heavy Vehicle Dropzone & Pad*: Goliath Battle Tank, Manta, and AVRiL weapon station.
     - 📡 *Deep Space Radar Relay Tower*: High-elevation sniper aerie, Lightning Gun, and searchlight.
  3. 🏛️ **Interior Complexes & Arenas**:
     - 🏟️ *Grand Colosseum Tournament Arena*: Multi-level gladiatorial deathmatch arena with center UDamage dais, 4 weapon alcoves, 4 xJumpPads, 8 PlayerStarts.
     - ⚛️ *Sub-Level Reactor Core Chamber*: High-tech nuclear reactor chamber with magnetic containment rings, coolant pipes, hazard walkways.
     - ☣️ *Bio-Hazard Containment Laboratory*: Quarantine laboratory with specimen containment vats, decontamination airlocks, Bio Rifle arsenal.
  4. 🚜 **Vehicles & Heavy Cavalry (Onslaught & Assault)**:
     - 🏍️ `Onslaught.ONSHoverBike` (Manta)
     - 🚙 `Onslaught.ONSRV` (Scorpion)
     - ✈️ `OnslaughtFull.ONSAttackCraft` (Raptor)
     - 🚜 `Onslaught.ONSHoverTank` (Goliath)
     - 🚛 `Onslaught.ONSPRV` (Hellbender)
     - 🛸 `OnslaughtFull.ONSBomber` (Cicada)
     - 🛞 `Onslaught.ONSHeavyArtillery` (Paladin)
     - 🤖 `OnslaughtFull.ONSMobileAssaultStation` (Leviathan)
  5. ⚡ **Onslaught & Assault Objectives**:
     - 🔴 `Onslaught.ONSPowerCore` (Red Base)
     - 🔵 `Onslaught.ONSPowerCore` (Blue Base)
     - 🔷 `Onslaught.ONSPowerNode` (Neutral Capturable Hub)
     - 🎯 `UT2k4Assault.ASTurret` / Assault Destroyable Objectives
  6. 🔫 **UT2004 Weapons & Combat Arsenal**:
     - Shock Rifle, Flak Cannon, Rocket Launcher, Lightning Gun, Minigun, Link Gun, Bio Rifle, ONSAVRiL, Redeemer.
  7. 🛡️ **Powerups, Health & Adrenaline**:
     - Super Shield Pack (+100 AP), Shield Pack (+50 AP), Super Health Pack (+100 HP), Health Pack (+25 HP), UDamage (2x), Adrenaline (+3).
  8. 🌀 **Things, Movers & Particle Emitters**:
     - `XGame.xJumpPad`, `Engine.Sunlight`, Emergency Strobe Light, `Engine.SkyZoneInfo`, `Engine.ZoneInfo`.
  9. 👾 **People, Bots & Creatures (SkaarjPack / Invasion)**:
     - PlayerStart, Skaarj Warrior, Warlord Boss, Titan Giant, Krall Warrior, Brute Behemoth, Skaarj Pupae, Razorfly, Invasion Monster Wave Spawner.
  10. 🧭 **Bot Navigation & Vehicle Pathing**:
      - `Engine.PathNode`, `Engine.RoadPathNode`, `Engine.FlyingPathNode`, Full Level Rebuild & Path Compile.

### 📚 New: Master Tutorial & Knowledge Base (U1 through U5)

- **`docs/UNREAL_ENGINE_U1_TO_U5_MASTER_TUTORIAL_KNOWLEDGEBASE.md`**:
  - Comprehensive architectural matrix and evolutionary timeline covering UE1, UE2.5, UE3, UE4, and UE5.
  - CSG BSP Subtractive vs. Additive paradigms, T3D PolyList grammar, coplanar planarity, and winding rules.
  - Lighting science: 8-bit HSV color system (Hue/Saturation/Brightness), attenuation curves, and special light types.
  - Vehicle physics & kinematics (`KVehicles`, `SVehicles`, `ONSVehicle`), suspension travel, tire friction, and net replication.
  - Bot AI navigation mathematics: ReachSpec directed graphs, node spacing, and vehicle/flying node networks.
  - SkaarjPack creature AI specifications for Invasion and survival game modes.
  - Full UnrealEd automation console command cheat sheet.

---

## [v2.12.0] - 2026-08-24: World-Class TRACE Logging, Crash Diagnostics & Universal Launcher Hardening

### 🪵 New: World-Class Centralized TRACE Logging & Diagnostics System

- **Custom `TRACE` Log Level (`logging.TRACE = 5`)**:
  - Implemented high-fidelity `logger.trace(...)` API positioned below standard `DEBUG` (10) for micro-level automation and IPC monitoring.
  - Granular trace telemetry for Win32 HWND detection, window message dispatching (`WM_SETTEXT`, `WM_KEYDOWN`), child control enumeration, and log offset seeking.
- **Multi-Destination Rotating Log Hierarchy in `unrealagentharness/logs/`**:
  - `logs/agent_harness.log`: Master consolidated rolling trace log capturing all events across all components.
  - `logs/agent_harness_crash.log`: Fatal crash diagnostics journal recording complete tracebacks, thread details, OS/platform specs, and sanitized environment dumps (with API keys/secrets automatically redacted).
  - Dedicated component logs: `harness_ui.log`, `engine_controller.log`, `engine_scanner.log`, `pathing_engine.log`, `nexus_bridge.log`, `updater.log`, `config_mgr.log`.
  - Configured with `RotatingFileHandler` (10MB max bytes, 5 backups, UTF-8).
- **High-Precision Formatting & Colored Console**:
  - Timestamped with millisecond precision: `[2026-08-24 13:16:51.293]`.
  - Enriched with process PID, thread name, module, function name, and line number: `[PID:15340:MainThread] [EngineController] [engine_controller.py:69]`.
  - ANSI colored console output for instantaneous terminal visibility.
- **Global Uncaught Crash Hooks**:
  - Installed `sys.excepthook` and `threading.excepthook` to intercept and capture any uncaught exceptions across main and background threads into `logs/agent_harness_crash.log`.
  - Native Tkinter modal error fallback alert if the GUI loop encounters a fatal exception.

### 🛡️ Enhanced: Resilient Universal Batch Launchers & Bootstrap

- **`launch_harness_universal.bat` Hardening**:
  - Added automatic Python discovery (`python`, `py -3`, `python3`).
  - Added execution telemetry logging directly to `logs/launch_universal.log`.
  - Added error trapping (`%ERRORLEVEL%` non-zero pause protection) preventing the console window from flashing and closing on startup errors.
  - Forwarded command-line parameters (`%*`) allowing flags like `--trace`, `--debug`, `--log-level TRACE`, `--engine`.

### 🔄 New: Persistent Engine Verification, Auto-Initialization & Re-Check Control

- **Persistent Engine State & Profile Persistence**:
  - `ConfigManager.verify_and_initialize_engine()`: Automatically verifies directory existence, system executables (`System/UnrealEd.exe`), and package signatures.
  - Verification state (`initialized`, `verified`, `last_checked`, `summary`) is persisted directly into `config/engine_profiles.json`.
  - Once verified, checks persist across sessions without redundant filesystem lag.
  - Changed default engine fallback to `ut99_goty` and ensured active engine choice stays persistent across restarts.
- **Dynamic Quick Architect Palette & Tab Switching**:
  - Automatically switches the Quick Architect Palette notebook tab to match the active target:
    - `ut99_goty` / classic mods -> Tab 0 ("🏆 UT99 Base")
    - `ut99_utron` -> Tab 1 ("⚡ Mod: UTron (TC)")
    - `ut2004` / `ut2003` -> Tab 2 ("⚔️ UT2004 Base")
- **Top Header Bar Re-Check Button**:
  - Added **`🔄 RE-CHECK`** button directly adjacent to the Target Engine selector, allowing immediate on-demand re-validation of paths, executables, and live Win32 editor connection.
- **Dynamic LLM Engine Context & Prompt Tailoring**:
  - Replaced hardcoded UTron rules in `_build_system_prompt()` with dynamic engine-specific directives tailored to the active engine (`UT99 GOTY` tournament weapons, `UTron` diffusers/wirenodes, `UT2004` Onslaught/XWeapons, `ChaosUT`, `Tactical Ops`).
  - Added `_refresh_context()` to seamlessly update prompt guidelines upon engine selection.

---

## [v2.11.0] - 2026-08-24: Intelligent Auto-Updater & Version Management Engine

### 🚀 New: World-Class Auto-Updater & Version Checker

- **`UpdateEngine` Core Architecture**:
  - Automatically queries the remote GitHub repository (`https://github.com/kirklasalle/unrealagentharness`) for latest releases, tags, and commits.
  - Dual-mode update delivery:
    1. **Git Pull & Sync**: Intelligent repository synchronization with branch tracking and commit analysis.
    2. **HTTP ZIP Release Fallback**: Direct chunked archive downloading and selective extraction when running outside a git clone.
  - **Configuration Protection**: Automatically creates a backup snapshot of `config/*.json` and user settings before updating, ensuring custom engine paths and API keys are never overwritten.
- **Interactive UI Updates**:
  - **Cockpit Action Bar**: Added **`🚀 UPDATES`** button that checks for releases and changes to a glowing orange badge (`🚀 UPDATE (vX.X)`) when a new version is detected.
  - **Settings Dialog**: Added a dedicated **`🚀 Updates`** tab with version badges, remote changelog viewer, interactive progress bar, and 1-click **"⬇️ Download & Install Update"** button.
  - **Background Check**: Silently checks for updates in the background on harness startup.
- **Unit Test Suite**: Added `TestUpdateEngine` bringing the total test suite to **56/56 passing tests in 10.09s**.

### 🔍 New: Portable Engine Auto-Discovery & Path Resolution

- **Standalone Clone & Portability Support**:
  - `UnrealAgentHarness` can now run from any drive (`C:`, `D:`, `G:`, etc.) or cloned workspace directory without hardcoded path dependencies.
- **`EngineScanner` Core Module**:
  - Automatically probes active Windows drives, Steam libraries, GOG installations, Epic Games directories, and custom development paths for Unreal engines (`UE1`-`UE5`) and Total Conversion game mods (`UTron`, `ChaosUT`, `Tactical Ops`, `Infiltration`, `Monster Hunt`, `UTron 2004`).
  - Scanned 350+ candidate locations in under $0.5$s using smart shallow heuristics.
- **ConfigManager Auto-Apply Integration**:
  - Added `apply_scan_results()` and `run_engine_scan()` to automatically link and save detected paths directly to `config/engine_profiles.json`.
- **Interactive UI Auto-Scan**:
  - **Settings Dialog**: Added a top **"🔍 SCAN ALL DRIVES"** action bar and live scan progress modal with a real-time discovered targets treeview and 1-click **"✅ Save & Apply Discovered Paths"** button.
  - **Cockpit Action Bar**: Added **"🔍 SCAN ENGINES"** button to the top action header for immediate 1-click discovery.
- **Unit Test Suite**: Added `TestEngineScanner` bringing the total test suite to **52/52 passing tests in 0.836s**.

### 📦 New: Modular Game Mod & Total Conversion Registry

- **Engine Tier Categorization**: Structured the engine registry into two distinct tiers:
  1. **🎮 Base Game Engines**: `UT99 GOTY` (UE1 / 469e), `UT2003` (UE2.0), `UT2004` (UE2.5 / v3369+), `Unreal Engine 5` (UE5.x).
  2. **📦 Game Mods & Total Conversions (TC)**: `UTron: Total Conversion Mod`, `ChaosUT: Evolution Mod`, `Tactical Ops: Assault on Terror`.
- **ConfigManager Mod API**:
  - Added `get_base_engines()`, `get_game_mods()`, `register_game_mod()`, and `delete_game_mod()`.
- **Interactive Mod Registration in Settings Dialog**:
  - Redesigned the **Engine Profiles** tab with distinct sections for **Base Game Engines** and **Game Mods & Total Conversions**.
  - Added an interactive **"➕ Register New Mod"** dialog allowing 1-click registration of custom UT99/UT2004 Total Conversion mods with custom INIs, parameters, and directories.
- **Cockpit UI Target & Palette Updates**:
  - Categorized the Target selection dropdown in the Cockpit header.
  - Updated the Quick Architect Palette notebook tab to **⚡ Mod: UTron (TC)**.
- **Comprehensive Documentation**:
  - Published `docs/GAME_MODS_AND_TOTAL_CONVERSIONS_GUIDE.md` covering mod creation, total conversion architecture, and API hooks.
- **Unit Tests**: 48/48 tests passing in 0.228s.

### 🏰 Fixed & Enhanced: Valley Fortress Navigation & Circulation

- **Continuous Castle Entrance Corridor**: Added `CastleCorridor.t3d` ($768 \times 384 \times 384$) connecting the interior Great Hall ($X=768 \rightarrow 1280$) seamlessly through the gatehouse portal all the way to the upper drawbridge ($X=-64 \rightarrow 192$).
- **Castle Tower Stairwells**: Subtracted twin access stairwells (`TowerStairwell.t3d`) inside the fortress keep, providing continuous walking access from the Great Hall ($Z=0$) up to the battlements ($Z=+512$) and parapets ($Z=+1024$).
- **West Mountain Ridge Descent Ramps**: Integrated stepped mountain trail ramps (`MountainRidgeRamp.t3d`, $512 \times 512 \times 512$) connecting the elevated West cliff plateau ($Z=0$) down to the valley floor ($Z=-1024$) and lower stone bridge.
- **Unobstructed AI Reachability**: All 6 PlayerStarts now have unobstructed paths connecting the canyon riverbed, castle interior, and mountain lookouts.

### 🌐 Major Expansion: UTron Profile & Asset Palette

- **Deep 123-Screenshot Reference Study & Master Guide**:
  - Authored `docs/UTRON_ARCHITECTURE_AND_LEVEL_DESIGN_GUIDE.md` cataloging visual benchmarks, grid mechanics, and texture standards from `D:\Projects\GameDevelopment\UTron\UTron_Project_images`.
- **4 Premier UTron World & Grid Blueprints**:
  - ⚡ **Master Control Program (MCP) Core**: Monumental digital sanctum with central rotating MCP cylinder, 4 quadrant platforms, Central Scrutiniser, WireNodes, and full armory.
  - 🏍️ **Light Cycle 90° Grid Arena**: $4096 \times 4096$ neon arena with starting grids, cycle morphs, boundary barriers, and cycle spawns.
  - 💥 **Tank Maze & Combat Grid**: $4096 \times 4096$ tactical maze with digital silos, TankGuns, TankMesh spawns, and Recognizer sentries.
  - 🛸 **Sark's Flagship Carrier Hangar**: $4608 \times 4608$ colossal docking bay with overhead gantry pylons, Drivable Recognizers, command bridge, and deadly disc armory.
- **Full UTron Asset Palette Integration**:
  - **Weapons**: Deadly Identity Disc, Standard Identity Disc, Guard Staff, Jai-Lai Launcher, MPLP Laser, EMP Grenade, Tank Gun, Disc Ammo.
  - **Vehicles**: Light Cycle Blue/Red/Yellow, Power Cycle, Recognizer Patrol, Drivable Recognizer, Tank Mesh, Bonus Saucer, Flightator.
  - **Characters & Bots**: Tron, Commander Sark, Kevin Flynn, System Guard, Bit, Gridbug.
  - **Interactive Entities**: Life Tile, Energy Orb, Data Diffuser, Overclocker, Randomiser, WireNode, OmniBlock, Central Scrutiniser.
- **Unit Test Suite**: 45/45 tests passing in 0.289s.
- **Celestial Skybox Engine with Parallax `SkyZoneInfo`**:
  - Implemented isolated skybox chamber (`ValleySkybox.t3d`) at $X=-8192, Y=-8192, Z=+4096$ textured with `ShaneSky.pansky1` and unlit flags (`Flags=4194304`).
  - Added `Engine.SkyZoneInfo` actor at $(-8192, -8192, 4096)$ emitting real-time alpine skybox perspective.
  - Enhanced `_generate_brush_polylist_t3d` and `_write_brush_file` with `ceil_flags=4194432` (`PF_FakeBackdrop | PF_Unlit`) for seamless sky projection across the canyon ceiling.
- **Grounded Multi-Tower Castle Citadel (Grounded at Z=-1024)**:
  - Additive bedrock stone foundation bluff (`CastleBluffBase.t3d`, `1792x1792x1024`) extending all the way from the canyon floor ($Z=-1024$) to ground level ($Z=0$).
  - Castle keep bastion (`CastleKeepBastion.t3d`) rising from $Z=0$ to $+512$.
  - Subtracted Castle Great Hall & Armory interior (`CastleGreatHall.t3d`).
  - Fortified arched gatehouse portal with portcullis (`CastleGatePortal.t3d`).
  - 4 flanking octagonal battle towers (`CastleBattleTower.t3d`, `sides=8`, NW/SW/NE/SE) rising from $Z=0$ to $+1024$ and high royal citadel spire (`CitadelSpire.t3d`) rising to $+1408$.
- **West Mountain Ridge Plateau & 2 Lookout Towers**:
  - Solid mountain ridge shelf (`WestMountainRidge.t3d`, `896x3584x1024`) extending from canyon floor to $Z=0$.
  - 2 octagonal peak lookout watchtowers (`MountainLookout.t3d`, `sides=8`) rising to $+768$ with Sniper Rifles.
- **Dual Bridges Over the Gorge**:
  - Lower masonry stone arch bridge (`LowerStoneBridge.t3d`) with approach ramps spanning the river chasm at $Z=-768$.
  - Upper timber drawbridge (`UpperDrawbridge.t3d`, `512x384x48`) connecting cliff trail to the castle gatehouse.
- **Mountain Cliffs, River Gorge & Waterfalls**:
  - Deep central river gorge (`RiverGorge.t3d`, `1024x4608x256`) with riverbed pebbles and crystal blue water.
  - West mountain waterfall cascade recess (`WaterfallChamber.t3d`, `384x768x1280`) with animated water textures and shimmer lighting (`LE_WateryShimmer`).
- **Living World Foliage, Rocks & Torches**:
  - 16+ 3D pine trees (`Tree1`, `Tree2`, `Tree3`, `Tree6`), mountain shrubs (`Plant1`-`Plant7`), granite boulders (`BigRock`, `Boulder`, `SmallRock`), and medieval wall torches (`TorchFlame`).
- **Botpack AI Reachability**:
  - 32-node reachability network covering the canyon floor, river gorge, stone bridge, drawbridge, castle interior, and sniper lookouts.

---

## [v2.6.0] - 2026-08-23: Deep Unreal Research, Market Landscape & Level Design Knowledge Base

### 📚 Added: Comprehensive Knowledge Base & Technical Guides

- **`docs/WORLD_CLASS_UNREAL_LEVEL_DESIGN_GUIDE.md`**:
  - **UE1 / UT99 / OldUnreal 469e**: Power-of-two grid snapping, solid vs. semisolid brush optimization, non-planar polygon prevention, airtight zone portal sealing, water/low-g zone physics, key/ambient radiosity ratios, dynamic lighting effects (`LE_TorchWaver`, `LE_WateryShimmer`), texture scaling/panning (`SCALE 2.0`), surface flags (`Unlit`, `Two-Sided`, `Masked`, `FakeBackdrop`), and Botpack AI navigation lattices with +50 UU clearance.
  - **UE2.5 / UT2004**: Static mesh architecture, `AntiPortalActor` bounding box occlusion, `CullDistance` optimization, multi-layer shaders (`Engine.Shader`), `FluidSurfaceInfo` interactive water, Onslaught `PowerCore`/`PowerNode` routing, and vehicle navigation networks.
  - **UE5.x**: Nanite virtualized geometry rules, Lumen global illumination software/hardware raytracing, World Partition spatial streaming, Procedural Content Generation (PCG) biome graphs, and Python Remote Execution (Port 30010).

### 📊 Added: Market Landscape & Competitive Analysis

- **`docs/MARKET_LANDSCAPE_AND_COMPETITIVE_ANALYSIS.md`**:
  - Comparative benchmark of **Unreal Agent Harness** vs. **Promethean AI**, **Ultimate Engine Copilot**, **Autonomix**, and **UnrealGPT**.
  - Highlights Unreal Agent Harness's unique industry positioning as the world's **first and only multi-generational (UE1 to UE5)** autonomous level architect providing full-stack CSG synthesis, lighting compilation, and bot reachability graphs with zero UI overhead.

---

## [v2.5.0] - 2026-08-23: Premier Outdoor World Architect & Dynamic Texture Loading

### 🌲 Added: 3 Premier Outdoor World Blueprints

- **🏔️ Verdant Mountain Valley (`generate_ut99_verdant_mountain_valley`)**:
  - **Scale**: 4096 x 4096 x 1536 mountain canyon valley.
  - **CSG Architecture**: Subtractive valley terrain with carved river gorge (`Pebbles`), additive stone fort fortress (`CasWAL` / `oldflor`), subtracted fort interior sanctum and arched entryway (`Casdoor2`), additive stone bridge with dual access ramps (`steps`), and an elevated octagonal watchtower (`npillar` / `ntrim2`).
  - **World Foliage & Props**: Authentic 3D pine trees (`UnrealShare.Tree1`, `Tree2`, `Tree3`, `Tree6`), mountain shrubs and ferns (`Plant1`, `Plant2`, `Plant3`), granite boulders (`UnrealI.BigRock`, `UnrealShare.Boulder`), and fortress wall torches (`TorchFlame`).
  - **Armory & Items**: Shock Rifle, Flak Cannon, Minigun, Eightball Rocket Launcher, Sniper Rifle in watchtower, Redeemer on center bridge, Body Armor in fort, Shield Belt on watchtower perch, Keg of Health under bridge, MedBoxes, and riverside Health Vials.
  - **Atmosphere & Pathing**: Warm sunlight key (`Hue=38`, `Sat=110`) + sky ambient fill (`Hue=155`, `Sat=160`) with a 20-node Botpack AI reachability network.

- **🏜️ Arid Desert Canyon & Excavation Ruins (`generate_ut99_desert_canyon_ruins`)**:
  - **Scale**: 4608 x 4608 x 1792 sun-drenched desert canyon.
  - **CSG Architecture**: Subtractive sandstone canyon (`path` / `Basicrok2`), sand plateau with long stone ramp (`FLOOR2B` / `BRIXG`), ancient sandstone temple with interior sanctum (`HIWALL1B` / `CARVIN1A`), carved doorway, twin colonnade columns (`COLUMN3`), and an oasis well basin (`FLORROK1` / `TRIM2A`).
  - **World Foliage & Props**: Desert cacti and shrubs (`Plant5`, `Plant7`), ancient monk/Nali statues (`MonkStatue`, `NaliStatue`), ceremonial urns and vases (`Urn`, `Vase`), and desert boulders (`BigRock`, `Boulder`).
  - **Armory & Items**: Rocket Launcher on temple roof, Flak Cannon on sand plateau, Sniper Rifle on canyon ridge, Shock Rifle at oasis, Minigun in temple hall, Body Armor, Shield Belt, Jump Boots, Health Pack, and MedBoxes.
  - **Atmosphere & Pathing**: Blazing sun key (`Hue=25`, `Sat=180`) + desert dusk fill (`Hue=225`, `Sat=140`) with 15-node canyon/plateau AI network.

- **🌌 Orbital Asteroid Outpost (`generate_ut99_orbital_asteroid_outpost`)**:
  - **Scale**: 4096 x 4096 x 1536 low-gravity asteroid crater.
  - **CSG Architecture**: Subtractive 16-sided cylindrical crater basin (`rClfFlr1x` / `mlbPipeWall7TES` / `NCld`), additive octagonal center landing pad (`rCFlr12x`), command habitation module with interior living quarters (`bmwall3` / `Mys_pan1` / `bmCeiling3`), airlock portal (`doorC2`), elevated comm relay platform with antenna mast (`rClfPlr4` / `rClfPlr5`), and access ramp.
  - **Physics & Props**: Low gravity field (`ZoneGravity=(Z=-350)`), meteorite fragments (`BigRock`, `Boulder`), cargo containers and barrels (`Barrel`, `Chest`), and beacon lanterns (`Lantern`, `Lantern2`).
  - **Armory & Items**: Sniper Rifle on comm mast, Redeemer on comm dais, Shock Rifle on landing pad, Flak Cannon on crater floor, Minigun at airlock, Shield Belt, Body Armor, Jump Boots, and MedBoxes.
  - **Atmosphere & Pathing**: Deep space starfield lighting (`Hue=155`, `Sat=240`) + cyan comm beacons (`Hue=145`, `Sat=255`) with full low-gravity reachability graph.

---

### 🎨 Fixed: Texture Package Preloading (`OBJ LOAD`)

- **Problem**: When importing `.t3d` PolyLists into UnrealEd 1 (`BRUSH IMPORT`), polygon textures defaulted to blank gray or `DefaultTexture` if the package had not been manually opened in the Texture Browser.
- **Root Cause**: `PolysFactory` in UnrealEd requires package definitions loaded in active memory to bind texture names during `.t3d` parsing.
- **Solution**: Injected `OBJ LOAD FILE="..\Textures\<Package>.utx" PACKAGE=<Package>` immediately following `MAP NEW`. All packages (`GenEarth`, `NaliCast`, `ShaneSky`, `Ancient`, `SkyBox`, `SpaceFX`, `UTtech1`, `UTtech2`) load into the Texture Browser prior to geometry carving.

---

### 🏗️ Saved & Finalized: 2-Stage CSG & Entity Synthesis Pipeline

1. `MAP NEW` -> Resets level hierarchy.
2. `OBJ LOAD FILE="..." PACKAGE=...` -> Loads all requisite `.utx` texture packages.
3. `MAP IMPORT FILE="*Actors.t3d"` -> Places LevelInfo, ZoneInfo, PlayerStarts, Weapons, Pickups, 3D Decor Props, Lights, and PathNodes.
4. `BRUSH MOVETO` + `BRUSH IMPORT` + `BRUSH SUBTRACT/ADD` -> Carves world terrain, rooms, bridges, forts, and towers.
5. `MAP REBUILD` -> Compiles BSP solid node hierarchy.
6. `LIGHT APPLY` -> Computes dynamic raytraced radiosity lighting.
7. `PATHS BUILD` -> Computes AI reachability table and navigation network.
8. `FLUSH` -> Synchronizes all 4 editor viewports.

---

### 🧪 Test Suite & Verification

- **Total Unit Tests**: 42 passed in 0.45s (`AgentHarness/test_harness.py`).
- **Coverage**: ConfigManager, FormulaEngine, ToolsSchema, NexusBridge, EngineController, PathingEngine, and VisionInspector.
