param(
    [Parameter(Mandatory=$true)] [string]$TracePath,
    [string]$OutputDir,
    [string]$DeviceName = "unknown",
    [int]$TopN = 20
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot ".."))
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Binary = Join-Path $Root ".tools\trace_processor_shell.exe"
if (-not (Test-Path $Python)) { throw "未找到 .venv，请先运行 scripts\setup_windows_offline.ps1" }
if (-not (Test-Path $TracePath)) { throw "Trace 不存在: $TracePath" }
if (-not $OutputDir) {
    $stem = [IO.Path]::GetFileNameWithoutExtension($TracePath) -replace '[^A-Za-z0-9_-]', '_'
    $OutputDir = Join-Path $Root (Join-Path "runs" $stem)
}
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$Init = Join-Path $Root "skills\trace-start\scripts\init_trace_processor.py"
$Analyze = Join-Path $Root "skills\widget-drag\scripts\analyze_recording_widget_drag.py"
$Cleanup = Join-Path $Root "skills\trace-stop\scripts\cleanup_trace_processor.py"
try {
    & $Python $Init $TracePath --output_dir $OutputDir --binary $Binary
    & $Python $Analyze --service_file (Join-Path $OutputDir "trace_service.json") --output_dir $OutputDir --device_name $DeviceName --top_n $TopN
    if ($LASTEXITCODE -gt 2) { throw "专项分析失败，退出码: $LASTEXITCODE" }
} finally {
    if (Test-Path (Join-Path $OutputDir "trace_service.json")) {
        & $Python $Cleanup --output_dir $OutputDir
    }
}
Write-Host "结果: $(Join-Path $OutputDir 'recording-widget-drag-result.json')"
