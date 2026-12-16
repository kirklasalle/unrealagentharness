---
name: desert-ruins-synthesis
description: Comprehensive level design and CSG synthesis skill for generating the Desert Ruins sunlit sandstone canyon world in Unreal Engine 1 / UT99, matching reference Builderbutton_desert_01.jpg.
---

# Desert Ruins World Synthesis Skill

## Overview

The **Desert Ruins World Synthesis Skill** synthesizes the sunlit Egyptian sandstone canyon and oasis ruins depicted in `Builderbutton_desert_01.jpg` for UT99 / OldUnreal 469e via `FormulaEngine.generate_ut99_desert_canyon_ruins` (alias `generate_ut99_desert_ruins`), emitting `DesertActors.t3d`, modular brushes, and the monolithic `DesertRuins_Complete.t3d`.

---

## Verified UTX Packages & Textures

Always load and reference strictly verified stock UT99 packages:
* `Egypt.utx` & `Ancient.utx`: Hieroglyph temple blocks, weathered desert sandstone walls, and fluted colonnade shafts (`Ancient.Deco.COLUMN2A`).
* `GenEarth.utx`, `ShaneChurch.utx`, `NaliCast.utx`: Canyon cliff stone, sandy wash floor, and ancient steps (`NaliCast.Floor.steps`).
* `GenFluid.utx`: Oasis water sheets (`GenFluid.Water.Water1`, `GenFluid.Water.WaterSm` — never deprecated `GenEarth.Water1` / `GenFluid.water2`).
* `ShaneDay.utx` & `SkyBox.utx`: Isolated bright desert skybox (`ShaneDay.Daysky`, `SkyBox.Lnd_1`).

---

## Architectural & CSG Landmarks (Matching `Builderbutton_desert_01.jpg`)

1. **Isolated Desert Skybox & Sunlit Canyon**:
   * Subtracted isolated skybox cube with `Engine.SkyZoneInfo` (`ShaneDay.Daysky` + `SkyBox.Lnd_1`) projected onto canyon ceilings via `PF_FakeBackdrop`.
2. **East Grand Pharaonic Temple & Foreground Pavilion**:
   * Multi-tier stepped sandstone East cliff terraces supporting the Grand Pharaonic Temple facade.
   * Paired monumental staircases using directional `Ramp_E` primitives grounded flush against terrace ledges.
   * Foreground East Columned Pavilion supporting a `Botpack.UT_Eightball` rocket launcher on its roof deck.
3. **West Colonnade Galleries & North Arched Aqueduct**:
   * Two-tier western sandstone colonnade galleries with fluted `Ancient.Deco.COLUMN2A` pillars.
   * High North canyon Arched Aqueduct (`Arch` primitive) spanning the upper gorge.
4. **Central Oasis Water Wells & Desert Flora**:
   * Two circular stone Oasis Wells on the canyon floor filled with translucent water sheets (`GenFluid.Water.Water1`, `Flags=4|32`).
   * Desert foliage and relics (`UnrealShare.Plant5` palms/cacti, `UnrealShare.MonkStatue`, `Botpack.UT_FlakCannon`), compiled atomically via `DesertRuins_Complete.t3d`.
