# OldUnreal 469e Native In-Process Editor Bridge (Phase D — `v3.4.0`)

This directory contains the optional **Phase D** native C++ bridge (`UahEditorBridge.dll`) and headless `UCC.exe` UnrealScript commandlet (`UahAuditCommandlet.uc`) for Unreal Tournament 99 GOTY / OldUnreal 469e (`UnrealEd.exe`, 32-bit x86).

## Architecture & Security Model

1. **Loopback Only:** The Winsock2 server binds strictly to `127.0.0.1` on an ephemeral OS port.
2. **Bearer Token Handshake & User-Only Pipe Security:** On startup (`UahBridge_Init`), the DLL generates a cryptographically random 48-char hex token via `BCryptGenRandom` and atomically writes `<SystemDir>/_uah_native_bridge.json` (while enforcing a user-only SDDL DACL when pipe transport is active). Every JSON-RPC 2.0 request must include `"token"`.
3. **Automatic Python Fallback:** `core/drivers/ue1_native_bridge.py` (`UE1NativeBridgeDriver`) auto-discovers `_uah_native_bridge.json` when present, and falls back transparently to `UE1Win32Driver` when the DLL is not loaded.
4. **Supported RPC Methods:**
   - `ping` — liveness & protocol check
   - `exec` — synchronous `GEditor->Exec(...)` with captured `FOutputDevice` output (eliminates log-polling races)
   - `query_actors` — live `ULevel::Actors` traversal
   - `point_check` / `line_check` — native `ULevel::SinglePointCheck` / `SingleLineCheck` for exact `PlayerStart` capsule clearance

## Building (Windows 32-bit x86)

UT99 / OldUnreal 469e `UnrealEd.exe` is a 32-bit (`Win32`) process; always build with `-A Win32`:

```powershell
# Standalone loopback protocol mock (no SDK required):
.\build.ps1

# Full OldUnreal 469e DLL (with SDK headers & Core.lib / Engine.lib / Editor.lib):
$env:OLDUNREAL_SDK_DIR = "C:\path\to\OldUnreal-SDK-469e"
.\build.ps1
```

## Headless `UCC.exe` Commandlet

Copy `uc/UahAuditCommandlet.uc` into a script package's `Classes/` directory, compile with `UCC.exe make`, and invoke via `UCCCommandletRunner.run_audit(...)` or:

```cmd
UCC.exe YourPkg.UahAuditCommandlet DM-Deck16][
```
