---
name: moonbase-crater-synthesis
description: Comprehensive level design and CSG synthesis skill for generating the Moonbase Crater orbital outpost world in Unreal Engine 1 / UT99, matching reference Builderbutton_moonbase_01.jpg.
---

# Moonbase Crater World Synthesis Skill

## Overview

The **Moonbase Crater World Synthesis Skill** synthesizes the orbital lunar base depicted in `Builderbutton_moonbase_01.jpg` for UT99 / OldUnreal 469e via `FormulaEngine.generate_ut99_orbital_asteroid_outpost` (alias `generate_ut99_moonbase_crater`), exporting individual T3D brushes plus `AsteroidActors.t3d` and the monolithic `MoonbaseCrater_Complete.t3d`.

---

## Verified UTX Packages & Textures

Always load and reference strictly verified stock UT99 packages:
* `SpaceFX.utx`: Deep-space nebula walls (`SpaceFX.nebula3`) and Earth projection (`SpaceFX.earth` on `SkyboxEarthDisc`).
* `ShaneSky.utx`: Starfield dome (`ShaneSky.STARS` — never deprecated `ShaneSky.Stars1`).
* `Starship.utx`, `UTtech1.utx`, `UTtech2.utx`, `GenEarth.utx`, `SkyBox.utx`: Lunar basalt crater hull, industrial plating, grating decks, and truss metalwork in strict `Package.Group.Texture` format where required.

---

## Architectural & CSG Landmarks (Matching `Builderbutton_moonbase_01.jpg`)

1. **Deep-Space Skybox & Low-Gravity Zone**:
   * Isolated Skybox chamber with `Engine.SkyZoneInfo`, `SpaceFX.nebula3`, `ShaneSky.STARS`, and Earth disc (`SkyboxEarthDisc`).
   * Main crater basin enclosed under `PF_FakeBackdrop` sky ceiling with low-gravity `ZoneInfo` (`ZoneGravity.Z = -350`).
2. **Lunar Crater Bowl & Rim Peaks**:
   * 16-sided subtractive crater volume encircled by 12 carved basalt crater rim peaks for dramatic skyline silhouettes.
3. **Central Command Hub & Geodesic Dome**:
   * Central octagonal hub topped with hemispherical `CommandHubDome` (`Dome` primitive) and vertical Lattice Antenna Mast.
   * Connected to 4 radial pressurized habitat arms resting on grounded concrete/steel support piers.
4. **East Starfighter Landing Pad & Spacecraft**:
   * Elevated East helipad deck supported cleanly by 4 grounded truss columns.
   * Multi-brush semi-solid CSG Starfighter craft docked on the pad deck.
5. **Foreground Industrial Catwalk, Pipelines & Outpost Props**:
   * Left foreground steel grating catwalk linked by twin parallel pipeline conduits back to the central command hub.
   * West Comm Lattice Tower, `UnrealI.BigRock` lunar boulders, `Botpack.WarheadLauncher`, and 3D-printer `MoonbaseCrater_Complete.t3d` compilation.
