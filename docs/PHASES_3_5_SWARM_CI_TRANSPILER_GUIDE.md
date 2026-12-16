# Phases 3–5 Guide: Swarm Orchestration, Headless CI/Bot QA & Cross-Engine Transpiler (`v3.4.0`)

## Phase 3 — Multi-Agent Collaborative Swarm (`core/swarm_orchestrator.py`)

`LevelDesignSwarm.synthesize_level(...)` coordinates four specialized agents over a shared `SwarmBlackboard`, emitting AMTP v3.0 handoffs and Chirpy telemetry milestones (`core/nexus_bridge.py`):
1. `MasterArchitectAgent`: Carves central hub, elevated dais, semi-solid columns (`PolyFlags=32`), east/west portals (`connect_portal`), and optional skybox chamber.
2. `AestheticLightingAgent`: Solves HSV `LightHue` / `LightSaturation` / `LightBrightness` key/accent lighting and verified `.utx` textures.
3. `NavigationBalanceAgent`: Places floor-cleared `PlayerStart`s (`+50 UU`), `<= 512 UU` `PathNode` lattices, and balanced weapons/armor.
4. `EncounterObjectiveAgent`: Adds `DM` (`UDamage`), `CTF` (`FlagBase`), `RPG` (`TranslatorEvent`, `Nali`, `SkaarjWarrior`), or `ONS` (`ONSPowerCore`) actors.

## Phase 4 — Headless CI/CD & 16-Bot QA (`tools/uah_build.py`, `core/bot_qa_simulator.py`)

Run headless level builds, certification, previews, or transpilation directly from CLI:

```powershell
# Preset headless build + 4-view quad PNG + QA certification
.\uah-build.bat --preset tournament_arena --output logs\DM-CI.t3d --render-preview --certify --json

# 4-Agent Swarm headless synthesis
.\uah-build.bat --swarm "Orbital CTF Fortress" --gametype CTF --theme cyber --certify --json
```

`BotSimulationQA` parses headless `UCC.exe server ...` botmatch logs into 2D death heatmap bins, pickup frequencies, navigation bottlenecks, and renders top-down PNG heatmaps (`render_heatmap_png`).

## Phase 5 — Bidirectional Cross-Engine Transpiler (`core/level_transpiler.py`)

`UniversalLevelTranspiler` converts levels across Unreal generations via `uah.level_ir.v1`:
- **`UE1 -> UE2.5`** (`transpile_ue1_to_ue25`): Remaps `Botpack.*` actors to `XWeapons.*` / `XPickups.*` / `XGame.*`.
- **`UE2.5 -> UE1`** (`transpile_ue25_to_ue1`): Remaps UT2004 classes back to UT99 and sanitizes textures.
- **`UE1/UE2.5 -> UE5`** (`transpile_legacy_to_ue5`): Emits `level_ir.json`, `ue5_scene.json`, Nanite-ready cm `.obj` meshes (including inward-facing `CSG_Subtract` shells), and an executable `import_to_ue5.py` `AssetImportTask` script with RGB Lumen lights (`ue1_hsv_to_rgb`, accounting for UE1 inverted `LightSaturation` where `255=white`, `0=pure`).
- **`UE5 -> UE1`** (`transpile_ue5_to_ue1`): Down-samples UE5 cm scene/IR JSON into grid-snapped watertight `CSG_Subtract` + `CSG_Add` UT99 `.t3d` maps (`rgb_to_ue1_hsv`) validated by both `validate_t3d_geometry_watertight()` and `LayerALevelCritic.lint()`.
