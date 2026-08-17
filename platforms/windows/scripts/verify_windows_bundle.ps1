$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\.."))
$Sums = Join-Path $Root "platforms\windows\offline-wheels\SHA256SUMS.txt"
if (-not (Test-Path $Sums)) { throw "缺少校验清单: $Sums" }
$failed = $false
foreach ($line in Get-Content $Sums) {
    if ($line -match '^([0-9a-fA-F]{64})\s+(.+)$') {
        $expected = $Matches[1].ToLowerInvariant()
        $relative = $Matches[2].Trim() -replace '/', '\\'
        $path = Join-Path $Root $relative
        if (-not (Test-Path $path)) { Write-Error "缺少文件: $relative"; $failed = $true; continue }
        $actual = (Get-FileHash -Algorithm SHA256 $path).Hash.ToLowerInvariant()
        if ($actual -ne $expected) { Write-Error "SHA-256 不匹配: $relative"; $failed = $true }
        else { Write-Host "OK $relative" }
    }
}
if ($failed) { exit 1 }
Write-Host "Perf Windows 离线包校验通过。"
