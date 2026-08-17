param(
    [switch]$Offline,
    [switch]$Online,
    [switch]$Force,
    [string]$PackageIndexUrl,
    [string]$ExtraIndexUrl,
    [string]$TraceProcessorUrl,
    [string]$TraceProcessorSha256
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\.."))
$Wheelhouse = Join-Path $Root "platforms\windows\offline-wheels"
$Bootstrap = Join-Path $Root ".bootstrap"
$Venv = Join-Path $Root ".venv"
$Binary = Join-Path $Root ".tools\trace_processor_shell.exe"
$ExpectedBinary = "100334b6091596fbc97f872556849a5747bf47a7f7190c485ba8cea8d2409c7b"
$LogDir = Join-Path $Root "logs"
$LogPath = Join-Path $LogDir "setup_windows.log"
$InstallAttempts = [System.Collections.Generic.List[object]]::new()

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
"[$(Get-Date -Format o)] Perf Windows setup start" | Add-Content -Encoding UTF8 $LogPath

function Write-Step([string]$Message) {
    $line = "[Perf] $Message"
    Write-Host $line -ForegroundColor Cyan
    "[$(Get-Date -Format o)] $line" | Add-Content -Encoding UTF8 $LogPath
}

function Fail([string]$Message) {
    $line = "[Perf] ERROR: $Message"
    Write-Error $line
    $line | Add-Content -Encoding UTF8 $LogPath
    throw $line
}

function Invoke-Checked([string]$File, [string[]]$Arguments, [string]$Label) {
    Write-Step $Label
    & $File @Arguments 2>&1 | Tee-Object -FilePath $LogPath -Append
    if ($LASTEXITCODE -ne 0) { Fail "$Label 失败，退出码: $LASTEXITCODE" }
}

if ($Online -and $Offline) { Fail "-Online 和 -Offline 不能同时使用" }
$Sums = Join-Path $Wheelhouse "SHA256SUMS.txt"
$HasWheelhouse = (Test-Path $Wheelhouse) -and (Test-Path $Sums)
if ($Offline -and -not $HasWheelhouse) {
    Fail "离线模式需要 platforms\windows\offline-wheels 及 SHA256SUMS.txt"
}
if ($HasWheelhouse) {
    & (Join-Path $PSScriptRoot "verify_windows_bundle.ps1") | Tee-Object -FilePath $LogPath -Append
    if (-not $?) { Fail "Windows 预置文件校验失败" }
} else {
    Write-Step "未配置 Windows 离线 wheelhouse；将使用已配置包源或系统默认包源"
}

$InternalIndex = $PackageIndexUrl
if (-not $InternalIndex) { $InternalIndex = $env:PERF_PYPI_INDEX_URL }
if (-not $InternalIndex) { $InternalIndex = $env:UV_INDEX_URL }
$InternalExtra = $ExtraIndexUrl
if (-not $InternalExtra) { $InternalExtra = $env:PERF_PYPI_EXTRA_INDEX_URL }
$ForceOffline = $Offline -or ($env:PERF_OFFLINE -eq "1")
$ForceOnline = $Online -or ($env:PERF_ONLINE -eq "1")
if (-not $InternalIndex -and $env:PIP_INDEX_URL -and ($ForceOnline -or $env:PIP_INDEX_URL -notmatch "pypi\.org")) { $InternalIndex = $env:PIP_INDEX_URL }
$HasBundledUv = $HasWheelhouse -and [bool](Get-ChildItem $Wheelhouse -Filter "uv-0.12.4-*.whl" -ErrorAction SilentlyContinue | Select-Object -First 1)
$HasBundledDeps = $HasWheelhouse -and (Test-Path (Join-Path $Wheelhouse "perfetto-0.57.2-py3-none-any.whl")) -and [bool](Get-ChildItem $Wheelhouse -Filter "protobuf-7.35.1-*.whl" -ErrorAction SilentlyContinue | Select-Object -First 1)

if ($ForceOffline) {
    $Mode = "offline"
    Write-Step "模式: 工程内置 wheelhouse（强制离线）"
} elseif ($InternalIndex -or $ForceOnline) {
    $Mode = "online_first"
    if ($InternalIndex) { Write-Step "模式: 在线优先，使用已配置的公司包源（地址不写入日志）" }
    else { Write-Step "模式: 在线优先，使用系统默认包源" }
} elseif ($HasBundledDeps) {
    $Mode = "bundled_first"
    Write-Step "模式: 工程内置依赖优先；如依赖缺失再尝试在线包源"
} else {
    $Mode = "online_first"
    Write-Step "模式: 未找到完整 wheelhouse，使用在线包源"
}

Write-Step "查找 64 位 Python 3.10+"
$pythonExe = $null
$pythonArgs = @()
$pythonPath = $null
$pythonCandidates = @()
$pyCommand = Get-Command py -ErrorAction SilentlyContinue
if ($pyCommand) { $pythonCandidates += [pscustomobject]@{ Exe = $pyCommand.Source; Args = @("-3") } }
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCommand) { $pythonCandidates += [pscustomobject]@{ Exe = $pythonCommand.Source; Args = @() } }
foreach ($candidate in $pythonCandidates) {
    try {
        $probe = & $candidate.Exe @($candidate.Args) -c "import json,sys,struct; print(json.dumps({'exe':sys.executable,'version':list(sys.version_info[:3]),'bits':struct.calcsize('P')*8}))"
        if ($LASTEXITCODE -eq 0) {
            $info = $probe | ConvertFrom-Json
            $validVersion = ($info.version[0] -gt 3) -or (($info.version[0] -eq 3) -and ($info.version[1] -ge 10))
            if ($validVersion -and $info.bits -eq 64) { $pythonExe = $candidate.Exe; $pythonArgs = @($candidate.Args); $pythonPath = $info.exe; break }
        }
    } catch { }
}
if (-not $pythonExe) { Fail "需要 64 位 Python 3.10 或更高版本" }
Write-Step "使用 Python: $pythonPath"

& $pythonExe @pythonArgs -m pip --version | Out-Null
if ($LASTEXITCODE -ne 0) { Invoke-Checked $pythonExe (@($pythonArgs) + @("-m", "ensurepip", "--upgrade")) "修复 Python pip" }

$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $uv) { $uv = Join-Path $Bootstrap "Scripts\uv.exe" }
if (-not (Test-Path $uv)) {
    if (-not (Test-Path (Join-Path $Bootstrap "Scripts\python.exe"))) {
        Invoke-Checked $pythonExe (@($pythonArgs) + @("-m", "venv", $Bootstrap)) "创建 uv 引导环境"
    }
    $bootstrapPython = Join-Path $Bootstrap "Scripts\python.exe"
    if ($HasBundledUv) {
        $uvWheel = Get-ChildItem $Wheelhouse -Filter "uv-0.12.4-*.whl" | Select-Object -First 1
        Invoke-Checked $bootstrapPython @("-m", "pip", "install", "--no-index", "--find-links", $Wheelhouse, "--upgrade", $uvWheel.FullName) "从本地 wheel 安装 uv"
    } elseif (-not $ForceOffline) {
        $pipArgs = @("-m", "pip", "install", "--upgrade", "uv")
        if ($InternalIndex) { $pipArgs += @("--index-url", $InternalIndex) }
        if ($InternalExtra) { $pipArgs += @("--extra-index-url", $InternalExtra) }
        Invoke-Checked $bootstrapPython $pipArgs "从在线包源安装 uv"
    } else { Fail "没有本地 uv wheel，且已指定离线模式" }
    $uv = Join-Path $Bootstrap "Scripts\uv.exe"
}
if (-not (Test-Path $uv)) { Fail "找不到 uv" }

if ($Force -and (Test-Path (Join-Path $Venv "Scripts\python.exe"))) {
    Write-Step "Force 模式：保留现有虚拟环境并重新安装固定依赖"
}
if (-not (Test-Path (Join-Path $Venv "Scripts\python.exe"))) {
    Invoke-Checked $uv @("venv", $Venv, "--python", $pythonPath) "创建项目 uv 环境"
}
$venvPython = Join-Path $Venv "Scripts\python.exe"

if ($InternalIndex -and -not $ForceOffline) {
    $env:UV_INDEX_URL = $InternalIndex
    $env:PIP_INDEX_URL = $InternalIndex
    if ($InternalExtra) { $env:UV_EXTRA_INDEX_URL = $InternalExtra; $env:PIP_EXTRA_INDEX_URL = $InternalExtra }
}

function Install-Dependencies([string]$Strategy) {
    if ($Strategy -eq "local") {
        $args = @("pip", "install", "--python", $venvPython, "--offline", "--no-index", "--find-links", $Wheelhouse, "--upgrade")
    } else {
        $args = @("pip", "install", "--python", $venvPython, "--upgrade")
        if (Test-Path $Wheelhouse) { $args += @("--find-links", $Wheelhouse) }
    }
    if ($Force) { $args += "--reinstall" }
    $args += @("perfetto==0.57.2", "protobuf==7.35.1")
    $InstallAttempts.Add([ordered]@{ strategy = $Strategy; started_at = (Get-Date -Format o) })
    & $uv @args 2>&1 | Tee-Object -FilePath $LogPath -Append
    $code = $LASTEXITCODE
    $InstallAttempts[$InstallAttempts.Count - 1].returncode = $code
    return $code
}

$installCode = 1
if ($Mode -eq "offline" -or $Mode -eq "bundled_first") {
    Write-Step "从工程内置 wheelhouse 安装 Perfetto 依赖"
    $installCode = Install-Dependencies "local"
}
if ($installCode -ne 0 -and $Mode -ne "offline") {
    Write-Step "本地依赖安装未完成，切换在线包源并重试"
    for ($attempt = 1; $attempt -le 3 -and $installCode -ne 0; $attempt++) {
        if ($attempt -gt 1) { Start-Sleep -Seconds ([Math]::Min(8, $attempt * 2)) }
        $installCode = Install-Dependencies "online"
    }
}
if ($installCode -ne 0 -and $HasBundledDeps) {
    Write-Step "在线包源不可用，回退到工程内置 wheelhouse"
    $installCode = Install-Dependencies "local"
}
if ($installCode -ne 0) { Fail "Perfetto 依赖安装失败；请查看 logs\setup_windows.log" }

if ($TraceProcessorUrl) {
    Write-Step "从指定内部地址获取 Trace Processor"
    New-Item -ItemType Directory -Force -Path (Split-Path $Binary) | Out-Null
    Invoke-WebRequest -Uri $TraceProcessorUrl -OutFile $Binary -UseBasicParsing
}
if (-not (Test-Path $Binary) -and -not $ForceOffline) {
    Invoke-Checked $venvPython @((Join-Path $Root "skills\trace-start\scripts\prepare_trace_processor.py"), "--output", $Binary) "下载并校验 Windows Trace Processor"
}
if (-not (Test-Path $Binary)) { Fail "缺少 Trace Processor；离线模式请预置 .tools\trace_processor_shell.exe，在线模式可传入 -TraceProcessorUrl" }
$actualBinary = (Get-FileHash -Algorithm SHA256 $Binary).Hash.ToLowerInvariant()
$expected = if ($TraceProcessorSha256) { $TraceProcessorSha256.ToLowerInvariant() } else { $ExpectedBinary }
if ($actualBinary -ne $expected) { Fail "Trace Processor SHA-256 校验失败: $actualBinary" }

Invoke-Checked $venvPython @("-c", "import perfetto, google.protobuf; print('perfetto=', getattr(perfetto,'__version__','installed')); print('protobuf=', google.protobuf.__version__)") "执行 Python 依赖自检"
Invoke-Checked $venvPython @((Join-Path $Root "skills\trace-start\scripts\init_trace_processor.py"), "--help") "执行 Trace Processor 脚本自检"

$envInfo = [ordered]@{
    platform = "windows-amd64"
    python = $pythonPath
    venv = $Venv
    uv = $uv
    trace_processor = $Binary
    network_mode = $Mode
    package_index_configured = [bool]$InternalIndex
    package_index_source = if ($InternalIndex) { "configured (credentials omitted)" } else { "system_default" }
    network_required = ($Mode -eq "online_first" -and -not ($InstallAttempts | Where-Object { $_.strategy -eq "local" -and $_.returncode -eq 0 }))
    network_used = [bool]($InstallAttempts | Where-Object { $_.strategy -eq "online" -and $_.returncode -eq 0 })
    dependencies = @("perfetto==0.57.2", "protobuf==7.35.1")
    install_attempts = $InstallAttempts
    log = $LogPath
    completed_at = (Get-Date -Format o)
}
$envInfo | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 (Join-Path $Root "windows_environment.json")
Write-Step "环境部署完成，可直接运行 scripts\run_recording_widget_drag.ps1"
