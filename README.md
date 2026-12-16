# Unreal Agent Harness (UAH)
### Autonomous Level Designer, In-Editor Copilot, MCP Server & Multi-Engine Automation Suite (`v3.4.0`)

**Author & Lead Architect:** Kirk LaSalle  
**Release:** `v3.4.0` (Latest Verified Release)  
**Official Repository:** [https://github.com/kirklasalle/unrealagentharness](https://github.com/kirklasalle/unrealagentharness)  
**Category:** Autonomous Game Development, CSG Geometry Synthesis & Multi-Engine Level Design Suite  
**Tags / Topics:** `#unreal-engine` `#unreal-tournament` `#ut99` `#ut2004` `#ue5` `#unrealed` `#mcp` `#level-design` `#procedural-generation` `#autonomous-agents` `#ai-copilot` `#csg-geometry` `#bsp-compiler` `#botpack-ai` `#game-development` `#win32` `#multimodal-ai`

<p align="center">
  <img src="assets/uah_titlebar_crest.jpg" alt="Unreal Agent Harness Official Standard Crest & Titlebar" width="100%">
</p>

<p align="center">
  <a href="https://github.com/kirklasalle/unrealagentharness"><img src="https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github" alt="GitHub Repo"></a>
  <a href="https://github.com/kirklasalle/unrealagentharness/releases"><img src="https://img.shields.io/badge/Release-v3.4.0-brightgreen?style=for-the-badge" alt="Release v3.4.0"></a>
  <img src="https://img.shields.io/badge/Tests-177%2F177%20Passing-brightgreen?style=for-the-badge&logo=githubactions" alt="177/177 Tests Passing">
  <img src="https://img.shields.io/badge/MCP-2025--11--25-00bcd4?style=for-the-badge" alt="MCP 2025-11-25">
  <img src="https://img.shields.io/badge/Standard-UAH%20v1.0.0-gold?style=for-the-badge&logo=openaccess" alt="UAH Standard">
  <img src="https://img.shields.io/badge/Engines-UE1%20%7C%20UE2.0%20%7C%20UE2.5%20%7C%20UE5.x-blue?style=for-the-badge&logo=unrealengine" alt="Supported Engines">
  <img src="https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.14-green?style=for-the-badge&logo=python" alt="Python Support">
  <img src="https://img.shields.io/badge/License-MIT-lightgrey?style=for-the-badge" alt="MIT License">
</p>

<p align="center">
  <a href="https://github.com/topics/unreal-engine"><img src="https://img.shields.io/badge/topic-unreal--engine-f39c12?style=flat-square&logo=unrealengine&logoColor=white" alt="unreal-engine"></a>
  <a href="https://github.com/topics/unreal-tournament"><img src="https://img.shields.io/badge/topic-unreal--tournament-c0392b?style=flat-square" alt="unreal-tournament"></a>
  <a href="https://github.com/topics/autonomous-agents"><img src="https://img.shields.io/badge/topic-autonomous--agents-8e44ad?style=flat-square" alt="autonomous-agents"></a>
  <a href="https://github.com/topics/ai-copilot"><img src="https://img.shields.io/badge/topic-ai--copilot-2980b9?style=flat-square" alt="ai-copilot"></a>
  <a href="https://github.com/topics/knowledge-graph"><img src="https://img.shields.io/badge/topic-knowledge--graph-3498db?style=flat-square" alt="knowledge-graph"></a>
  <a href="https://github.com/topics/level-design"><img src="https://img.shields.io/badge/topic-level--design-27ae60?style=flat-square" alt="level-design"></a>
  <a href="https://github.com/topics/procedural-generation"><img src="https://img.shields.io/badge/topic-procedural--generation-16a085?style=flat-square" alt="procedural-generation"></a>
  <a href="https://github.com/topics/csg"><img src="https://img.shields.io/badge/topic-csg-d35400?style=flat-square" alt="csg"></a>
  <a href="https://github.com/topics/game-development"><img src="https://img.shields.io/badge/topic-game--development-2c3e50?style=flat-square" alt="game-development"></a>
</p>

---

## 📖 About Unreal Agent Harness (UAH)

<p align="center">
  <img src="assets/uah_seal_circular.jpg" alt="UAH Official Certified Standard Seal" width="220px">
</p>

The **Unreal Agent Harness (UAH)** (`v3.4.0`) is the reference implementation of the **[UAH Open Standard (v1.0.0)](docs/UAH_UNREAL_AGENTIC_HARNESS_STANDARD_SPECIFICATION.md)** — a portable, ultra-lightweight autonomous level architect, 3D-Printer CSG geometry compiler, MCP server (`unrealed99-mcp`), bot AI pathing system, multi-modal visual inspector, cross-engine transpiler, and headless CI/CD build harness spanning **Unreal Engine 1 (1998) through Unreal Engine 5.x**.

### 🎯 What UAH Solves
Classic and modern Unreal level creation requires strict mathematical order: Constructive Solid Geometry (CSG) subtraction before addition, integer-grid watertight polyhedra (`FPoly::MAX_VERTICES <= 16`), verified UTX texture streaming (`OBJ LOAD`), radiosity lighting, and grounded bot navigation graphs. At the same time, running heavy Electron/Chromium AI tools alongside UnrealEd starves editor viewports and Win32 message pumps.

UAH provides:
1. **⚡ Zero-Chromium Native Win32 / Tkinter Cockpit (< 35MB RAM):** Pure Python + Win32/Tkinter UI with thread-safe telemetry, docked palettes, authoring wizards, chat artifact staging, and instant editor controls.
2. **🏗️ 3D-Printer Monolithic T3D Pipeline & Watertight Validator (`core/t3d_validator.py`):** Validates every brush before `MAP IMPORT` using Newell face normals, convexity/coplanarity checks, directed half-edge manifold closure, canonical UE1 `EPolyFlags` ([`core/ue1_constants.py`](core/ue1_constants.py)), and automated self-healing repair (`repair_t3d_file()`).
3. **🔌 Dedicated `unrealed99-mcp` MCP Server (`MCP 2025-11-25`):** Exposes **7 fused MCP tools**, **4 Resources**, and **3 Prompts** over both stdio (`launch_mcp_unrealed99.bat`) and authenticated Streamable HTTP (`POST /mcp`), guarded by symlink-safe `--root` sandboxing, strict `--read-only`, destructive-command checks, and JSONL audit logging.
4. **👁️ Layer A Level Critic, Offline Quad Renderer & Visual Art Director:** Zero-GPU 4-view T3D software rendering (`core/t3d_renderer.py`), delta-first live `MAP EXPORT` scene-graph auditing (`core/t3d_inspector.py`), iterative lighting/contrast critique (`core/art_director.py`), HOM void-border tearing inspection (`core/vision_inspector.py`), and `SkyboxAcceptanceGate` / `ValleyBlockoutGate` / `RuntimeQACertifier` (`core/runtime_qa.py`).
5. **🐝 4-Agent Swarm, Headless CI CLI & Cross-Engine Transpiler (Phases 3–5):** Deterministic 4-agent level synthesis (`core/swarm_orchestrator.py`), headless CI/CD + 16-bot heatmap analytics (`tools/uah_build.py`, `uah-build.bat`, `core/bot_qa_simulator.py`), and bidirectional `UE1 <-> UE2.5 <-> UE5` level transpilation (`core/level_transpiler.py`).
6. **🎮 Pluggable Multi-Engine Drivers & Optional OldUnreal 469e Native Bridge:** Supports Win32 UI automation (`UE1Win32Driver`, `UE2Win32Driver`), native UE 5.4–5.9 HTTP MCP / Remote Control (`UE5MCPDriver`), optional 32-bit in-process C++ DLL bridge (`UahEditorBridge.dll`) + `UahAuditCommandlet.uc`, MIT-safe external Sculta prop synthesis (`ScultaSidecar`), and UT99 `_d.3d`/`_a.3d` Vertex Mesh compilation.
7. **🛡️ Governed & Security-Hardened Execution:** Guided by the **[Agentic Sacred Covenant & Kirk LaSalle's 10 Laws of AI Supremacy](AGENTIC_SACRED_COVENANT.md)**, CSPRNG Bearer authentication on HTTP/WebSocket APIs, environment-variable / gitignored secret loading, and `PathSandbox` confinement across agent tools.

Explore the full **[2026–2027 Engineering Roadmap](ROADMAP.md)**, **[Release Changelog](CHANGELOG.md)**, and standalone static portal in **[`public_html/`](public_html/index.html)**.

<p align="center">
  <img src="assets/architecture_matrix.jpg" alt="System Architecture & Multi-Engine Matrix" width="100%">
</p>

---

## 🏆 Live In-Editor Test Captures: 1-Button World Builders (UnrealEd 99 / OldUnreal 469e)

The three test captures below show live **1-button world builds** executed directly inside **UnrealEd 469e (UT99 GOTY)** using the Cockpit's `WORLD TEST IMAGE BUILDERS (3D PRINTER)` pipeline (`MAP REBUILD` + `LIGHT APPLY` + `PATHS BUILD` + standard 4-viewport quad layout).

### 1. 🏔️ Valley Fortress (`Builderbutton_valley_01` Workflow)
<p align="center">
  <img src="assets/unrealed99_valley_fortress_build.jpg" alt="UnrealEd 469e Live 1-Button Build — Valley Fortress" width="100%"><br>
  <sub>🖥️ <em>Live UnrealEd 469e 4-viewport capture: Valley Fortress — four-tower stone keep, torchlit arched river bridge, twin cliff watchtowers, water channel, alpine foliage, sunlit skybox, and full pathing lattice.</em></sub>
</p>

### 2. 🏜️ Desert Ruins (`Builderbutton_desert_01` Workflow)
<p align="center">
  <img src="assets/unrealed99_desert_ruins_build.jpg" alt="UnrealEd 469e Live 1-Button Build — Desert Ruins" width="100%"><br>
  <sub>🖥️ <em>Live UnrealEd 469e 4-viewport capture: Desert Ruins — sunlit sandstone canyon, colonnade sanctuary pavilions, stepped brickwork terraces, arched masonry gateway, oasis basin with well, and warm/cool bounce lighting.</em></sub>
</p>

### 3. 🌕 Moonbase Crater (`Builderbutton_moonbase_01` Workflow)
<p align="center">
  <img src="assets/unrealed99_moonbase_crater_build.jpg" alt="UnrealEd 469e Live 1-Button Build — Moonbase Crater" width="100%"><br>
  <sub>🖥️ <em>Live UnrealEd 469e 4-viewport capture: Moonbase Crater — central pressurized research dome and relay spire, volcanic crater perimeter peaks, landing pad, industrial lighting contrast, and deep-space nebula skybox.</em></sub>
</p>

### Additional In-Editor Arena & CTF Captures
<p align="center">
  <img src="assets/unrealed_temple_arena.png" alt="UnrealEd Live Dynamic Lighting and CSG Arena Synthesis" width="32%">
  <img src="assets/unrealed_ctf_red.png" alt="UnrealEd Live Symmetrical Red Base Synthesis" width="32%">
  <img src="assets/unrealed_ctf_blue.png" alt="UnrealEd Live Symmetrical Blue Base Synthesis" width="32%"><br>
  <sub>🖥️ <em>Live UnrealEd 469e Temple Arena and Symmetrical Red/Blue CTF Base synthesis captures.</em></sub>
</p>

---

## 🧰 Complete Feature & Function Reference

Every feature below is built into `v3.4.0` and accessible through the Win32 Cockpit UI, 1-Button Engine Palettes, CLI tools, REST/WebSocket API, and MCP server.

### 1. 🖥️ Win32 Cockpit UI (`ui/tk_harness_cockpit.py`) & Standalone Launchers
- **Zero-Overhead Native Launchers:**
  - `launch_harness_universal.bat` — Profile selector launcher across all engines and mods
  - `launch_harness_ut99_goty.bat` — Launches Cockpit pre-targeted to Unreal Tournament 99 GOTY / OldUnreal 469e
  - `launch_harness_ut99_utron.bat` — Launches Cockpit pre-targeted to the UTron Total Conversion
  - `launch_harness_ut2004.bat` — Launches Cockpit pre-targeted to Unreal Tournament 2004 (UE2.5)
  - `launch_mcp_unrealed99.bat` — Starts `unrealed99-mcp` stdio MCP server
  - `uah-build.bat` — Runs headless CLI builder & QA certifier (`tools/uah_build.py`)
- **Cockpit Top Header & Authoring Rail:**
  - Top bar: **`🎮 EDITOR`** (launch/focus active engine editor via `shell=False` argv process launch) + **`● ONLINE`** attachment status + engine switcher.
  - Authoring rail: **`🧙 WIZARD`** (Clean Slate & In-Situ level wizard dialog), **`🎓 ACADEMY`** (30+ lessons, illusions & research lab dialog), **`🔍 SCAN`** (engine path & INI verification), **`🔄 BUILD`** (orchestrated multi-stage rebuild).
  - Direct micro-action bar above chat input: **`📐 VIEWPORTS`** (auto-configure standard Top/Front/Side + 3D Dynamic Light layout), **`🔨 BSP REBUILD`**, **`💡 LIGHT APPLY`**, **`🧭 BUILD PATHS`**, **`🔍 MAP CHECK`**, **`▶ PLAYTEST`** (save/preflight & launch game), plus **QA Audit** & **TX Rollback** controls.
  - Multimodal chat composer with hashed/bounded file & screenshot attachments and UKS cognitive graph RAG memory.

### 2. 🎨 1-Button Engine Palettes (`ui/palette_*.py` & `core/formula_engine.py`)
Switch tabs or engines dynamically; UAH also loads optional declarative TOML overlays from [`config/engines/*.toml`](config/engines/README.md) without dirtying persisted profiles:

- **UT99 GOTY (`ui/palette_ut99_goty.py`):**
  - **World Test Image Builders (3D Printer):** `The Valley (Valley Fortress)`, `Moonbase (Moonbase Crater)`, `Desert (Desert Ruins)` — compiled via watertight monolithic `.t3d` synthesis, automatic repair, and 4-viewport auto-framing.
  - **Skybox Environment Showcase (5 Worlds):** Radiant Alpine Day, Midnight Crescent Moon & Stars, Deep Space Nebula & Orbiting Planet, Alien Bio-Nebula Horizon, Volcanic Hellfire Inferno (`PF_FakeBackdrop | PF_Unlit = 4194432`).
  - **UT99 Arena Blueprints:** Interconnected Multi-Chamber Compound, Classic Tournament Arena (Ultra), Dual-Base CTF Outposts (Red & Blue).
  - **Unreal 1 RPG / Narrative Temple & Dungeon:** Sacred Nali Sanctuary & Crypts, `TranslatorEvent` lore tablets, `Nali` monk, `Brute`, `SkaarjWarrior`, `DispersionPistol`, `NaliFruit`, flickering `TorchFlame`.
  - **Premier Outdoor Worlds, Tournament Weapons, Powerups & Navigation:** Shock Rifle, Flak Cannon, Eightball, Sniper Rifle, Minigun, Redeemer, Shield Belt, UDamage, Keg of Health, Body Armor, `PlayerStart` (+50 UU grounded), `PathNode`, `ZoneInfo`, `SkyZoneInfo`.
- **UT99 UTron Total Conversion (`ui/palette_ut99_utron.py`):**
  - **Cyber-Grid Blueprints:** Interconnected Multi-Chamber Compound, MCP Core, Light Cycle 90° Grid Arena, Discs of Tron (DOT) Arena, Tank Maze & Combat Grid, Sark's Flagship Carrier Hangar, Diffuser Light Bus (8-Node), Wirenode Spawner Circuit, **Robin's Living Grid (Conway Automata 8x8)**, **Deadly DiscArena: Living Grid Colosseum**, and **Digital City Hub & I/O Port Metropolis**.
  - **UTron Armory, Vehicles & Bots:** Deadly/Standard Identity Discs, Electric Guard Staff, Jai-Lai Launcher, MPLP, EMP Grenade, Heavy Cannon, Light Cycles (Blue/Red/Yellow/Heavy), Drivable Recognizer, Tank Mesh, Bonus Saucer, Flightator, Cycle Morph Transformer, Tron/Sark/Flynn/Guard/Bit/Grid Bug bots, and Life/Energy/Diffuser/Overclocker/OmniBlock/Scrutiniser nodes.
- **UT2004 / UE2.5 (`ui/palette_ut2004.py`):**
  - **Premier Environments:** Valley Fortress (Image Fidelity 75%, 2-stage CSG + Actor Import with binary-verified UT2004 `.utx` packages), Interconnected Multi-Chamber Compound, Onslaught Canyon Torlan, Arctic Glacial Research Facility, Orbital Asteroid Mining Station, Volcanic Magma Foundry, Ancient Egyptian Temple.
  - **Buildings, Onslaught Vehicles & Objectives:** Forward Base, Heavy Vehicle Dropzone, Radar Tower, Grand Colosseum, Reactor Core, Bio-Hazard Lab, all 8 ONS Vehicle Factories (Manta, Scorpion, Raptor, Goliath, Hellbender, Cicada, Paladin, Leviathan), PowerCores, Assault Objectives, UT2004 Arsenal (`ShockRifle`..`Redeemer`), Adrenaline/Shields, `RoadPathNode`/`FlyingPathNode`, and Invasion Wave Spawners.

<p align="center">
  <img src="assets/outdoor_worlds_showcase.jpg" alt="Outdoor World Environments Thematic Concept Art" width="100%"><br>
  <sub>🎨 <em>Thematic Architectural Concept Inspiration for Procedural Outdoor World Archetypes</em></sub>
</p>

### 3. 🔌 `unrealed99-mcp` Dedicated MCP Server (`server/mcp_unrealed.py` & `docs/MCP_UNREALED99_GUIDE.md`)
Implements **Model Context Protocol (`2025-11-25` / `2024-11-05`)** over **stdio** (`launch_mcp_unrealed99.bat`) and authenticated **Streamable HTTP** (`POST /mcp` via `server/api_server.py`) with strict argument schemas, symlink-resolving `--root` sandboxing, strict `--read-only` enforcement, multiline destructive-command guarding (`MAP NEW`, `ACTOR DELETE`, `OBJ GARBAGE`), 16 MiB frame bounds, and append-only JSONL audit logging (`--log`):

| Surface | Items | Purpose |
| :--- | :--- | :--- |
| **7 Fused Tools** | `ue_status`, `ue_inspect`, `ue_build`, `ue_exec`, `ue_tx`, `ue_capture`, `ue_playtest` | Inspect live `MAP EXPORT` or `.t3d` files, run presets/swarms/transpiles/props, run synced transactions, checkpoint/rollback, capture live or 4-view offline PNGs, run art direction, and certify playtests/heatmaps. |
| **4 Resources** | `uah://presets/catalog`, `uah://textures/ut99`, `uah://covenant/laws`, `uah://academy/lessons` | Zero-token read-only reference catalogs & UKS Academy lesson index. |
| **3 Prompts** | `build_verified_arena`, `audit_t3d_map`, `synthesize_semisolid_prop` | Pre-structured agent prompt templates enforcing verification contracts. |

### 4. 🔍 Geometry Validation, Layer A Critic, Offline Renderer & Art Director
- **3D-Printer Validator & Self-Repair ([`core/t3d_validator.py`](core/t3d_validator.py)):** Checks Begin/End block balance, `3 <= verts <= 16` (`FPoly::MAX_VERTICES`), collapsed edges, Newell unit normals, coplanarity (`<= 0.25 UU`), convexity, directed half-edge closed-shell manifold closure (`unpaired == 0`), and legacy UT99 texture aliases (`repair_t3d_file()`).
- **Scene Graph, Layer A Critic & Relational Placement ([`core/t3d_inspector.py`](core/t3d_inspector.py)):** Parses `.t3d` / live `MAP EXPORT` into `T3DSceneGraph`, computes compact deltas (`SceneDeltaTracker`), runs `LayerALevelCritic` (UT99 `17x39` Scout capsule fit, floor grounding, embedded pickup checks, `FakeBackdrop` skybox verification, `<= 700 UU` `PathNode` connectivity gaps, pairwise contact graph, and `assertions` contracts like `has_playerstart`, `grounded(PlayerStart)`, `capsule_fit(PlayerStart)`, `has_skybox`, `within_budget`), plus relational placement helpers (`place_on_floor`, `align_to_wall`, `connect_portal`).
- **Offline Quad-View PNG Renderer ([`core/t3d_renderer.py`](core/t3d_renderer.py)):** Renders Top / Front / Side / Isometric 4-panel PNG blueprints (`render_t3d_preview`) with zero GPU or running UnrealEd required.
- **Visual Art Director & Runtime QA ([`core/art_director.py`](core/art_director.py), [`core/vision_inspector.py`](core/vision_inspector.py), [`core/runtime_qa.py`](core/runtime_qa.py)):** Computes spatial void-border tearing (HOM), magenta missing-texture detection, luminance p10/p90 contrast critiques, iterative auto-applied HSV lighting passes, `ValleyBlockoutGate`, `SkyboxAcceptanceGate`, and `RuntimeQACertifier`.

### 5. 🔧 Multi-Engine Drivers, OldUnreal 469e Bridge, Sculta Props & Vertex Meshes
- **Pluggable Driver Registry (`core/drivers/`):** Automatically selects `UE1Win32Driver`, `UE2Win32Driver`, `UE5MCPDriver` (supporting UE 5.8/5.9 HTTP MCP, UE 5.4–5.7 Remote Control on port `30010`, `_NoRedirectHandler`, and `HighResShot` PNG readback), or `UE1NativeBridgeDriver`.
- **Optional OldUnreal 469e In-Process C++ Bridge ([`native/ue1_469e_bridge/`](native/ue1_469e_bridge/README.md)):** 32-bit `Win32` C++ DLL (`UahEditorBridge.dll`) with `BCryptGenRandom` bearer-token handshake (`_uah_native_bridge.json`), user-only SDDL DACL protection, synchronous `GEditor->Exec`, live `query_actors`, native `SinglePointCheck`/`SingleLineCheck`, and headless `UahAuditCommandlet.uc` + `UCCCommandletRunner`.
- **MIT-Safe Sculta Prop Sidecar & Vertex Mesh Compiler (`core/sculta_sidecar.py`, `core/ut99_mesh_compiler.py`):** Converts Sculta-Pipe scripts (5 built-in recipes: `fortress_statue`, `desert_obelisk`, `desert_urn`, `moonbase_radar`, `moonbase_console`, with explicit opt-in `allow_npx_fallback`) or Wavefront `.obj` files into watertight `PolyFlags=32` Semi-Solid `.t3d` brushes and compiles UT99 `_d.3d`/`_a.3d` + `.uc` Vertex Meshes (`MLOD=1`, bounds-checked at `16383` verts / `65535` polys, `#exec OBJ LOAD` texture directives).

### 6. 🐝 Phases 3–5: 4-Agent Swarm, Headless CI CLI, 16-Bot QA & Cross-Engine Transpiler
- **Multi-Agent Swarm Orchestrator (`core/swarm_orchestrator.py`):** Coordinates `MasterArchitectAgent`, `AestheticLightingAgent`, `NavigationBalanceAgent`, and `EncounterObjectiveAgent` over a shared blackboard (`SwarmBlackboard`) with AMTP v3.0 handoffs and Chirpy milestones for `DM`, `CTF`, `RPG`, and `ONS`.
- **Headless CI Builder & Bot Heatmap QA (`tools/uah_build.py`, `uah-build.bat`, `core/bot_qa_simulator.py`):** Build any preset or swarm brief offline with `--render-preview --certify --json`, parse botmatch death/pickup/stuck logs, compute navigability scores, and export top-down PNG death heatmaps (`render_heatmap_png`).
- **Bidirectional Cross-Engine Transpiler (`core/level_transpiler.py`):** Converts maps across `UE1 <-> UE2.5 <-> UE5` via `uah.level_ir.v1`, translating inverted UT99 HSV saturation (`255=white`, `0=pure color`) <-> linear RGB, exporting `CSG_Subtract` rooms as inward-facing `.obj` shells, emitting executable UE5 `import_to_ue5.py` scripts (`AssetImportTask`), and validating down-sampled UE5->UE1 `.t3d` builds.

### 7. 🧠 UKS Cognitive Graph Memory, 35 LLM Tools & Authenticated FastAPI Server
- **SQLite WAL Memory & UKS Ontology (`core/memory_engine.py`, `core/learning_engine.py`, `core/skill_genesis.py`):** Schema-versioned fast initialization, W3C JSON-LD export, multi-hop BFS taxonomy inheritance, 30+ Unreal Academy master insights, and automatic `.uah_skill` synthesis.
- **35 LLM Function-Calling Tools (`core/tools_schema.py`, `core/llm_engine.py`):** Supports Google Gemini (`x-goog-api-key` header auth), Anthropic Claude, OpenAI, OpenRouter, Groq, DeepSeek, Mistral, xAI, Together, Fireworks, and local Ollama / LM Studio. API keys load securely from environment variables (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, etc.) or gitignored `config/llm_profiles.local.json` — never stored plaintext in tracked configs.
- **Authenticated FastAPI + WebSocket Server (`server/api_server.py`):** Loopback CORS, CSPRNG `app.state.api_token` Bearer auth (`UAH_API_TOKEN`), `/api/status`, `/api/engine/profiles`, `/api/engine/switch`, `/api/exec`, `/api/spawn_actor`, `/api/chat`, `/api/viewport`, `/api/mcp/info`, `POST /mcp`, and authenticated `WS /ws/logs` (see [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md)).

---

## 🎮 Supported Engine Matrix

| Profile ID | Target Engine & Version | Default System Directory | Target Executable | Primary Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| `ut99_goty` | Unreal Tournament 99 GOTY (UE1 / 469e) | `G:\UnrealTournament\System` | `UnrealEd.exe` | 3D-Printer CSG, Botpack weapons, 5 Skyboxes, Unreal 1 RPG, Native 469e Bridge |
| `ut99_utron` | UTron: Total Conversion Mod (UE1 / 469e) | `G:\UnrealTournament\System` | `UnrealEd.exe` | Identity Discs, Light Cycles, Recognizers, Living Grid Automata, Digital City Hub |
| `ut99_chaosut` | ChaosUT: Evolution Mod (UE1 / 469e) | `G:\UnrealTournament\System` | `UnrealEd.exe` | Crossbow, Proxy mines, Vortex cannons, Gravity belts, Turrets |
| `ut99_tacticalops` | Tactical Ops: Assault on Terror (UE1) | `G:\UnrealTournament\System` | `UnrealEd.exe` | Buy zones, Hostage rescue points, Terrorist/Special Forces spawns |
| `ut2003` | Unreal Tournament 2003 (UE2.0) | `G:\UT2003\System` | `UnrealEd.exe` | Early static mesh brushes, xWeapons, terrain actors |
| `ut2004` | Unreal Tournament 2004 (UE2.5) | `G:\UnrealTournament2004\System` | `UnrealEd.exe` | Valley Fortress 75%, Onslaught PowerNodes, 8 vehicles, Invasion, `PATHS DEFINE` |
| `ut2004_utron2004` | UTron 2004 Port (UE2.5) | `G:\UnrealTournament2004\System` | `UnrealEd.exe` | Cross-gen UTron port with UE2.5 meshes and vehicle bays |
| `ue5` | Unreal Engine 5.x (UE 5.4 – 5.9) | `<ProjectRoot>` | `UnrealEditor.exe` | UE 5.8/5.9 HTTP MCP, Remote Control (`30010`), `HighResShot`, `import_to_ue5.py` |

*Custom engines and total conversions can also be dropped into [`config/engines/*.toml`](config/engines/README.md).*

---

## 🛠️ Quick Start Guide

### Prerequisites
- **Python 3.10+** (Tested through Python 3.14 on Windows 10 / 11)
- **Target Unreal Installation** (e.g., UT99 GOTY / OldUnreal 469e, UT2004, or Unreal Engine 5.x)

### Installation

```powershell
git clone https://github.com/kirklasalle/unrealagentharness.git
cd unrealagentharness
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Set your LLM provider key in the environment (recommended) or gitignored `config/llm_profiles.local.json`:

```powershell
$env:GEMINI_API_KEY = "AIza..."
# or OPENROUTER_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY
```

### Launching UAH

```cmd
:: 1. Interactive Desktop Cockpit (Win32 / Tkinter)
launch_harness_universal.bat
launch_harness_ut99_goty.bat
launch_harness_ut99_utron.bat
launch_harness_ut2004.bat

:: 2. Dedicated MCP Server (stdio JSON-RPC 2.0)
launch_mcp_unrealed99.bat

:: 3. Headless CI Builder, 4-View Preview & QA Certifier
uah-build.bat --preset valley_fortress --output logs\Valley.t3d --render-preview --certify --json
uah-build.bat --swarm "Orbital CTF Fortress" --gametype CTF --theme cyber --certify --json
```

---

## 🏗️ 3D-Printer & 2-Stage CSG Compilation Pipeline

```mermaid
graph TD
    A[MAP NEW] --> B[OBJ LOAD Texture Packages]
    B --> C[Synthesize & Validate Watertight T3D]
    C --> D{3D-Printer Gate OK?}
    D -- No --> E[repair_t3d_file Auto-Heal]
    E --> C
    D -- Yes --> F[MAP IMPORT Monolithic World / Brush]
    F --> G[MAP REBUILD BSP Hierarchy]
    G --> H[LIGHT APPLY Radiosity]
    H --> I[PATHS BUILD / DEFINE AI Lattice]
    I --> J[Layer A Critic + Vision QA + FLUSH]
```

---

## 🌐 Standalone Public Web Suite (`public_html/`)

Includes a 7-page zero-dependency static site in [`public_html/`](public_html/index.html) (`index.html`, `timeline.html`, `mods.html`, `architecture.html`, `academy.html`, `docs.html`, `covenant.html`) featuring 5 selectable historical Unreal visual themes, 60fps ReachSpec constellation canvas, live screengrab showcase, and procedural CSG explorer.

---

## 📁 Repository Structure

```text
unrealagentharness/
├── .agents/skills/                  # 10 domain skills (desert, moonbase, valley, 3D-printer, utron, UKS pillars)
├── assets/                          # Hero crests, concept showcases & verified UnrealEd 469e screengrabs
├── config/                          # Engine, LLM, personality profiles, MCP examples & engines/*.toml
├── core/
│   ├── drivers/                     # BaseEngineDriver, UE1Win32Driver, UE2Win32Driver, UE5MCPDriver, UE1NativeBridgeDriver
│   ├── art_director.py              # Iterative lighting/contrast visual art director
│   ├── bot_qa_simulator.py          # Botmatch log analyzer, bottleneck scorer & PNG death heatmap generator
│   ├── config_manager.py            # Multi-engine switcher, env secret resolver & TOML overlay loader
│   ├── engine_controller.py         # Safe subprocess/Win32 controller, log-sentinel sync & TX management
│   ├── formula_engine.py            # 3D-Printer & 2-stage procedural level generators (UT99, UTron, UT2004)
│   ├── learning_engine.py           # Unreal Academy insight trainer & RAG integration
│   ├── level_transpiler.py          # Phase 5 bidirectional UE1 <-> UE2.5 <-> UE5 transpiler (`uah.level_ir.v1`)
│   ├── llm_engine.py                # 10-provider LLM router, 35 tool executors & PathSandbox guard
│   ├── memory_engine.py             # SQLite WAL + schema-versioned UKS cognitive graph memory
│   ├── mind_synthesizer.py          # Mind-to-World neuro-symbolic builder & 75% Engine Budget guard
│   ├── nexus_bridge.py              # AMTP v3.0 Post Office & Chirpy milestone bridge
│   ├── pathing_engine.py            # Botpack & UT2004 navigation lattice / JumpPad / Lift generator
│   ├── runtime_qa.py                # ValleyBlockoutGate, SkyboxAcceptanceGate & RuntimeQACertifier
│   ├── sculta_sidecar.py            # MIT-safe Sculta CLI bridge & OBJ -> Semi-Solid T3D converter
│   ├── skill_genesis.py             # Automated .uah_skill parameterization & persistence
│   ├── swarm_orchestrator.py        # Phase 3 4-agent blackboard level synthesis swarm
│   ├── t3d_inspector.py             # T3DSceneGraph parser, LayerALevelCritic, assertions & relational helpers
│   ├── t3d_renderer.py              # Zero-GPU 4-view Pillow PNG renderer
│   ├── t3d_validator.py             # Pure-Python watertight Newell/manifold validator & self-healing repair
│   ├── terrain_and_architecture.py  # Parametric terrain, columns, ZonePortals, WaterZones & god-ray sheets
│   ├── tools_schema.py              # 35 strict JSON function schemas for LLM tool calling
│   ├── ue1_constants.py             # Canonical UE1 EPolyFlags, PathSandbox & destructive-command regexes
│   ├── update_engine.py             # SHA-256 & Zip-Slip verified self-updater
│   ├── ut99_mesh_compiler.py        # Wavefront OBJ -> UT99 _d.3d/_a.3d + .uc Vertex Mesh compiler
│   ├── vision_inspector.py          # DPI-aware PrintWindow capture, HOM border tearing & contrast audit
│   └── wizard_builder.py            # Clean Slate & In-Situ Architect Wizard builder
├── native/ue1_469e_bridge/          # Optional C++ 32-bit OldUnreal 469e DLL bridge & UahAuditCommandlet.uc
├── server/
│   ├── api_server.py                # Bearer-authenticated FastAPI + WebSocket + HTTP /mcp server
│   └── mcp_unrealed.py              # Dedicated unrealed99-mcp (MCP 2025-11-25) stdio/HTTP server
├── ui/                              # Win32/Tkinter Cockpit, Wizard/Academy/Settings dialogs & Engine Palettes
├── tools/                           # Headless CI builder (`uah_build.py`), PowerShell compile/extract scripts
├── schemas/                         # JSON schema (`uah_engine_profile.schema.json`)
├── tests/                           # Modular integration suites (Phase A-D, Phases 3-5, Fidelity, Security/Roadmap)
├── docs/                            # 30+ guides, specs, command references & historical architecture audits
├── public_html/                     # Standalone multi-theme static web portal
├── test_harness.py                  # Core 140-test verification suite
├── version.py                       # Release metadata (`v3.4.0`)
└── launch_*.bat / uah-build.bat     # Windows entrypoints
```

---

## 📖 Documentation Library

* **[Master Documentation Index & System Map](docs/00_MASTER_DOCUMENTATION_INDEX_AND_SYSTEM_MAP.md)**
* **[`unrealed99-mcp` & Phase A–D Guide](docs/MCP_UNREALED99_GUIDE.md)**
* **[Phases 3–5 Guide: Swarm, Headless CI, Bot QA & Transpiler](docs/PHASES_3_5_SWARM_CI_TRANSPILER_GUIDE.md)**
* **[OldUnreal 469e Native C++ Bridge Guide](native/ue1_469e_bridge/README.md)**
* **[FastAPI, WebSocket & MCP HTTP API Reference](docs/API_REFERENCE.md)**
* **[Pluggable TOML Engine Profiles Guide](config/engines/README.md)**
* **[Release Changelog (`v3.4.0`)](CHANGELOG.md)** & **[Official Engineering Roadmap (`2026–2027`)](ROADMAP.md)**
* **[Agentic Sacred Covenant](AGENTIC_SACRED_COVENANT.md)** & **[Agentic Prime Directive](AGENTIC_PRIME_DIRECTIVE.md)**
* **[LLM Provider Setup & Secret Management](docs/LLM_PROVIDER_SETUP.md)**
* **[UAH Open Standard v1.0.0](docs/UAH_UNREAL_AGENTIC_HARNESS_STANDARD_SPECIFICATION.md)** | **[Mind-to-World SOTA Spec](docs/UAH_MIND_TO_WORLD_SOTA_SPECIFICATION.md)**
* **[Unreal Academy & Illusions Compendium](docs/UNREAL_ACADEMY_AND_ILLUSION_TRICKS_COMPENDIUM.md)** | **[Architect Wizard Guide](docs/UNREAL_ARCHITECT_WIZARD_GUIDE.md)**
* **[UnrealEd Command Reference](docs/UNREALED_COMMAND_REFERENCE.md)** | **[UnrealScript Reference](docs/02_UNREALSCRIPT_LANGUAGE_REFERENCE.md)** | **[Total Conversions Guide](docs/GAME_MODS_AND_TOTAL_CONVERSIONS_GUIDE.md)**

---

## 🧪 Testing & Verification (`177 / 177` Automated Tests)

UAH runs a comprehensive two-part offline verification suite (no live GPU or UnrealEd binary required):

```powershell
# 1. Core Harness Suite (140 tests: Config, Drivers, Formulas, Pathing, Memory, UKS, 3D-Printer T3D)
.\.venv\Scripts\python.exe -B test_harness.py

# 2. Modular Integration & Hardening Suites (37 tests: MCP A-D, Phases 3-5 Swarm/CI/Transpiler, UI Fidelity, Security)
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## 📜 License & Attribution

Distributed under the **MIT License** ([`LICENSE`](LICENSE)). Created by **Kirk LaSalle** for the Unreal Engine and Unreal Tournament community.  
Official Repository: [https://github.com/kirklasalle/unrealagentharness](https://github.com/kirklasalle/unrealagentharness)
