param([switch]$Force)
$ErrorActionPreference = "Stop"
$setupArgs = @("-Offline")
if ($Force) { $setupArgs += "-Force" }
& (Join-Path $PSScriptRoot "setup_windows.ps1") @setupArgs
exit $LASTEXITCODE
