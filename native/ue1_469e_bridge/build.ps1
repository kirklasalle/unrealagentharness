param(
    [string]$OldUnrealSdkDir = $env:OLDUNREAL_SDK_DIR,
    [string]$BuildDir = "$PSScriptRoot\build"
)

$ErrorActionPreference = "Stop"

$cmakeArgs = @("-S", $PSScriptRoot, "-B", $BuildDir, "-A", "Win32")
if ($OldUnrealSdkDir -and (Test-Path $OldUnrealSdkDir)) {
    Write-Host "Configuring UahEditorBridge with OldUnreal 469e SDK at: $OldUnrealSdkDir"
    $cmakeArgs += "-DOLDUNREAL_SDK_DIR=$OldUnrealSdkDir"
} else {
    Write-Host "OLDUNREAL_SDK_DIR not set; configuring standalone UahBridgeMock (Win32)..."
}

& cmake @cmakeArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& cmake --build $BuildDir --config Release
exit $LASTEXITCODE
