---
name: utron-map-curation
description: "Use when curating, auditing, restoring or generating UTron UT99/GOTY maps with UnrealAgentHarness: preserve originals, inventory package imports and duplicates, stage hash-pinned working copies, review T3D proposals and require editor/gameplay evidence."
---

# UTron map curation

Use the `ut99_utron` UE1 profile, not a new standalone engine or the UT2004 lane.
This skill guides a coding agent; it does not add a cockpit button, automatically
populate Academy memory or enforce permissions in the editor controller.

## Resources

In the current sibling-project layout:

- [Curation playbook](../../../../GameDevelopment/TheUTronProject/docs/UTron_Map_Curation_Playbook.md)
- [Audit and open blockers](../../../../GameDevelopment/TheUTronProject/docs/UTron_Code_Documentation_Audit_2026-11-01.md)
- [Beta comparison and newest-working queue](../../../../GameDevelopment/TheUTronProject/docs/UTron_Beta_Reference_and_Curation_Queue.md)
- [Formal gametype prefixes, HUD/UI and gameplay restoration gates](../../../../GameDevelopment/TheUTronProject/docs/UTron_Gameplay_Standards_and_Restoration_Plan.md)
- [Offline curation CLI](../../../../GameDevelopment/TheUTronProject/tools/curate_maps.py)
- [Isolated cycle lifecycle regression](../../../../GameDevelopment/TheUTronProject/tools/Test-CycleLifecycle.ps1)

Resolve the actual UTron checkout before using these resources. If it is not
available, stop with the missing path; do not infer classes or create substitute
project assets.

## Procedure

1. Read the current audit and playbook. Identify the user's map/domain goal.
   Inspect both worktrees; preserve pre-existing changes and all original assets.
   Read the gameplay standard: current P0 is beta-grounded Deadly Disc
   restoration and LightCycle/baton lifecycle, before expanded playable content.
2. Inspect `config/engine_profiles.json` without rewriting it. Confirm
   `ut99_utron`, its UE1 parent, engine root and editor/game INIs. Profile presence
   is not a successful launch or package load.
3. Run the CLI `inventory` with the project root and installed engine root,
   writing to a new external scratch report. Exit 1 retains a report with review
   blockers; exit 2 is an operational failure. Read the report in either case.
4. Classify candidates by provenance, intended rules and observed imports.
   Record exact duplicate relationships; never delete aliases or choose a
   canonical map by filename, suffix or newest timestamp.
   When given a previous release, use `compare-reference` against its extracted
   content root without running its executables. Prefer the newest **tested
   working** revision; keep older working fallbacks and explicit repair queues.
   The beta reference is `G:\utronarcadebeta1x\UTronArcadebeta1\UTronProject`.
5. Run `stage` for one source filename and its inventoried SHA-256, always
   supplying `--engine-root`. Use a new workspace outside both repositories and
   the engine installation. Staging copies no dependencies and proves no
   gameplay behavior.
6. Resolve package/object imports and INI search order in a disposable engine
   context. Identify the actual exported classes and matching package versions.
   Source checks must recognize both UnrealScript `extends` and `expands`.
7. For a new-map proposal, call the existing FormulaEngine generator with an
   explicit fresh scratch `system_dir`; save its command list without executing.
   Run `check-t3d`, then review properties, tags, class semantics and geometry.
   `IdentityDisc` is not the `DeadlyDisc` weapon. Current Living Grid clock wiring
   is an open blocker; do not bypass it because generated-text tests pass.
8. Before editor mutation, confirm the intended editor has no unrelated unsaved
   work. Keep restoration distinct from generation: `MAP NEW` or plain
   `MAP IMPORT` must not run on a heritage map. Save changes as a new revision.
9. Treat command dispatch success as transport only. Require scoped logs,
   actual saved output, geometry/lighting/path review, per-start spawn checks,
   correct game class, bots, and dedicated-server/two-client evidence.
   Require the applicable disc/cycle and per-gametype HUD state tests; record
   untested gates. UTron Dev Inventory is an incomplete development prototype,
   not evidence of usable pickups or valid balance/progression. Do not deploy
   its INT registration without a rebuilt package containing the class.
   The new Cycle Baton/authority lifecycle passed 181 checks / 20 cycles in a
   separate UTronCycleCheck package. Use the regression runner with a new
   external workspace; its server pass does not certify production packages,
   client replication, HUD or final baton artwork. Retain the Disc asset blocker.
10. Record every pass, failure and untested gate in the curation job. Preserve
    failed revisions/logs for diagnosis. Release approval requires a reviewed
    map/package allowlist, clean installation and provenance/rights review.

## Boundaries and completion

- Never run legacy migration helpers that write at import time.
- Never send private assets, screenshots or correspondence to external services
  without authorization; offline inspection requires no model.
- Do not change engine profiles, original maps, compiled packages or game rules
  merely to make a check pass.
- Do not assume DOT, the 1982 four-game arcade circuit, film jai-lai, UTron DDA
  and noncombat hubs share rules.
- Apply formal prefixes to curated copies only; migrate/test manifests, menu
  discovery, rotations and I/O destinations before publishing new names.
  A prefix or HUD profile ID does not implement a ruleset or HUD class.
- Preserve the default disc. The Cycle Baton must be a distinct inventory tool:
  dismount retains one baton; selected baton + primary Fire mounts authoritatively.
  GuardStaff and cycleMorph do not satisfy that requirement. The diffuser tile
  is not an inventory weapon; do not fabricate a successful grant.
- Product lanes: UTron Arcade = Gridbugs/Tanks/Lightcycles/MCP; Discs of UTron
  Arcade = platform-disc combat; ReDigitized = full player/NPC quest RPG. Its
  maps connect through I/O ports to other maps and server/city hubs. Record
  quest IDs, NPC roles, port destinations and player-state handoff. Do not
  certify RPG persistence from a working Teleporter or a static quest array.
- A curation investigation completes with evidence and a disposition, including
  `blocked` when appropriate. `release-ready` requires every applicable playbook
  gate, not a file count, a hash match or a successful command dispatch.
