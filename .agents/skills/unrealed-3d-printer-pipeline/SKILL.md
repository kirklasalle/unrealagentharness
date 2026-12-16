---
name: unrealed-3d-printer-pipeline
description: Standard 3D-printer monolithic T3D compilation, watertight integer-grid geometry validation, automated repair, and iterative self-healing loop for Unreal Editor (UT99 / OldUnreal 469e).
---

# UnrealEd 3D-Printer Pipeline Skill

## Overview

The **UnrealEd 3D-Printer Pipeline** treats T3D map generation like precision additive/subtractive 3D printing: commands and geometry go in, get validated mathematically before touching UnrealEd, compile atomically via `MAP IMPORT`, and self-heal automatically if UnrealEd logs any warning or texture load issue.

---

## Core Pipeline Stages (`EngineController`)

1. **Sanitized Material & Package Emission (`FormulaEngine`)**:
   * Every texture reference passes through `_sanitize_ut99_texture_ref` / `UT99_TEXTURE_ALIASES` before hitting disk (`ShaneSky.DaySky1` -> `ShaneDay.Daysky`, `GenEarth.Water1` -> `GenFluid.Water.Water1`, `NaliCast.Bwood` -> `ShaneChurch.Bwood`, `GenEarth.Cble1` -> `NaliCast.Floor.steps`).
   * Ceiling faces (`ceil_tex=None`) safely inherit `floor_tex` instead of missing textures.
   * Face normals are computed strictly via exact unit cross product `normalize(cross(V1 - V0, V2 - V0))` with outward orientation checks.

2. **Pre-Flight Watertight Validation (`validate_t3d_geometry_watertight`)**:
   * Checks every `Begin Brush` / `Begin Poly` / `Begin Actor` block in `.t3d` files for:
     - Closed bounds and valid finite numeric coordinates.
     - Unit-length non-zero face normals.
     - Zero duplicate/collapsed vertices within a polygon.
     - Zero deprecated or known missing texture references (`Engine.DefaultTexture` prevention).

3. **Automated Self-Repair (`repair_t3d_file`)**:
   * Replaces deprecated texture names using `UT99_TEXTURE_ALIASES`.
   * Removes degenerate consecutive duplicate vertices in polygon vertex lists.
   * Recomputes exact outward unit normals from non-collinear vertices.

4. **Atomic Monolithic Compilation (`_resolve_monolithic_complete_t3d`, `_collapse_to_monolithic_commands`, `execute_batch_staged`)**:
   * When a companion `*_Complete.t3d` file exists (`ValleyFortress_Complete.t3d`, `MoonbaseCrater_Complete.t3d`, `DesertRuins_Complete.t3d`) and UnrealEd is attached (`self.cmd_hwnd` active), multi-step `BRUSH IMPORT` sequences collapse into an atomic `MAP IMPORT FILE="*_Complete.t3d"` + `MAP CHECK` + `MAP REBUILD` + `PATHS BUILD` + `FLUSH`.

5. **Iterative Self-Healing Compile Loop (`verify_and_self_heal_build`)**:
   * Parses UnrealEd log deltas via `validate_editor_log` for `missing_texture`, `failed_load`, GPF/BSP errors, and surfaces actionable `suggestions`.
   * Runs `repair_t3d_file` and re-executes up to `max_passes=3` passes until clean compilation is confirmed.
