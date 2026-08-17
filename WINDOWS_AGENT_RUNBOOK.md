# Perf Windows Agent Runbook

> **验证状态警告：** 本项目基于 macOS 环境搭建并验证，Windows 版本尚未在真实
> Windows 环境及真实 trace 上完成端到端验证，Windows 离线环境配置包也未经验证。
> 建议结合 AI 按目标机器实际情况搭建和排障；AI 不得绕过 SHA-256/依赖校验，也不得
> 上传、同步或提交真实 trace、logcat 和分析结果。本文描述的是预期流程，不构成
> Windows 已验证声明。

这是在 VS Code Windows 工作区中执行 Perf 的主说明。Windows Agent 必须先阅读本文件，再执行环境和分析任务。

你在 Windows VS Code 打开工程后，可以直接对 Agent 说：

> 请先阅读 `WINDOWS_AGENT_RUNBOOK.md`，然后完成 Perf 的完整流程。
> request_id：`<request_id>`  
> 输入 trace：`<absolute_trace_path>`  
> 场景：`<scenario>`  
> 请完成环境初始化、trace 分析和报告生成，最后用中文返回基于证据的结论，并列出所有产物的绝对路径。

## 1. Agent 角色和边界

当前工作区根目录是包含 `pyproject.toml`、`skills/`、`agents/` 的目录。所有命令必须在该目录执行，不要假设 Unix 路径，也不要从 GitHub clone 或下载工程代码。

如果当前 Agent 不是 `perf-agent`，必须按项目协议使用 `@perf-agent` 委派：

```text
@perf-agent

request_id: <request_id>
输入: <absolute trace/log paths>
场景: <scenario>
范围: 初始化环境、分析 trace、生成报告
预期产物: standardized_analysis.json、Markdown/HTML 报告、简明根因总结
```

不要通过导入另一个 Agent 的 Python 模块来代替 `@` 调用。Agent ID 必须使用 `perf-agent`。

## 2. 先做工作区和 Python 检查

在 VS Code 的 PowerShell 终端执行：

```powershell
$Root = (Get-Location).Path
if (-not (Test-Path (Join-Path $Root "pyproject.toml"))) {
  throw "请先把 VS Code 工作区切换到 Perf 工程根目录"
}
Get-Command py,python -ErrorAction SilentlyContinue
```

目标机器需要 64 位 Python 3.10+。不要让 Agent 临时执行不受控的 `pip install` 或 `uv sync` 来猜环境；统一使用项目初始化入口。

## 3. 一键初始化环境

推荐命令：

```powershell
Set-Location $Root
& ".\setup_windows.cmd"
if ($LASTEXITCODE -ne 0) {
  Get-Content ".\logs\setup_windows.log" -Tail 120
  throw "Perf 环境初始化失败"
}
```

`setup_windows.cmd` 会调用 `platforms\windows\scripts\setup_windows.ps1`，完成：

1. 检查 Python 架构和版本；
2. 创建 `.bootstrap` 并安装工程固定版本的 uv；
3. 创建项目 `.venv`；
4. 安装 `perfetto==0.57.2` 和 `protobuf==7.35.1`；
5. 校验 Windows Trace Processor；
6. 生成 `windows_environment.json` 和 `logs\setup_windows.log`。

部署策略是自动选择：

- 设置了 `PERF_PYPI_INDEX_URL` 或 `UV_INDEX_URL`：在线优先使用公司包源；
- 未设置公司包源：使用系统默认 Python 包源；
- 如果额外配置了已校验的 Windows 离线 wheelhouse，在线安装失败后才回退；
- 认证、代理和包源地址只从当前 Windows 环境读取，不写入工程文件。

如公司环境已经提供内部包源，可以显式设置（不要把带密码的 URL 写进文档或回复）：

```powershell
$env:PERF_PYPI_INDEX_URL = "https://<company-index>/simple"
& ".\setup_windows.cmd"
```

强制选项：

```powershell
# 强制使用可选的 Windows 离线依赖包；缺少校验清单会失败
& ".\scripts\setup_windows.ps1" -Offline

# 强制使用在线包源，适合需要刷新依赖时
& ".\scripts\setup_windows.ps1" -Online -PackageIndexUrl $env:PERF_PYPI_INDEX_URL

# 重新安装固定版本依赖，但不删除已有虚拟环境
& ".\scripts\setup_windows.ps1" -Force
```

初始化是幂等的。失败时先看：

```powershell
Get-Content ".\logs\setup_windows.log" -Tail 200
Get-Content ".\windows_environment.json" -ErrorAction SilentlyContinue
```

若配置了 `platforms\windows\offline-wheels` 且完整性校验失败，先执行：

```powershell
& ".\scripts\verify_windows_bundle.ps1"
```

不要绕过 SHA-256 校验，也不要删除 `.tools` 或
`platforms\windows\offline-wheels` 后继续执行。

## 4. 环境自检

初始化成功后执行：

```powershell
$Python = Join-Path $Root ".venv\Scripts\python.exe"
& $Python -c "import perfetto, google.protobuf; print('Perfetto environment ready')"
& $Python ".\skills\setup-windows\scripts\prepare_uv_env.py" --project_dir $Root
```

如果这里只是诊断，不要再次运行安装命令。`.bootstrap\Scripts\uv.exe` 是
Windows 安装入口管理的本地 uv，`.\.venv\Scripts\python.exe` 是唯一推荐的项目 Python。

## 5. 输入和任务目录

支持的输入：

- `.perfetto-trace` / `.pftrace`
- `.ftrace`
- Android `logcat` 文本

任务必须有唯一 `request_id`，输出放在隔离目录：

```powershell
$RequestId = "drag-widget-$(Get-Date -Format yyyyMMdd-HHmmss)"
$OutputDir = Join-Path $Root "runs\$RequestId"
New-Item -ItemType Directory -Force $OutputDir | Out-Null
```

如果用户没有提供 trace 路径，Agent 只能在当前工作区和用户明确提供的目录中查找；不要扫描整个磁盘，也不要覆盖已有 `runs` 目录。

## 6. 录屏悬浮窗拖动分析

对 `ZUIScreenRecordStatusbarFloatingPanel`、`FloatView`、`Recording Display`、拖动卡顿场景，使用项目封装入口：

```powershell
& ".\scripts\run_recording_widget_drag.ps1" `
  -TracePath "C:\absolute\path\device.perfetto-trace" `
  -OutputDir $OutputDir `
  -DeviceName "device"
```

该入口会自动：

- 启动 `.tools\trace_processor_shell.exe`；
- 运行 `widget-drag`；
- 生成 `recording-widget-drag-result.json`；
- 无论成功或失败都清理 Trace Processor 服务。

如果需要手工调用，必须使用 `try/finally`：

```powershell
try {
  & $Python ".\skills\trace-start\scripts\init_trace_processor.py" `
    "C:\absolute\path\device.perfetto-trace" `
    --output_dir $OutputDir `
    --binary ".\.tools\trace_processor_shell.exe"
  & $Python ".\skills\widget-drag\scripts\analyze_recording_widget_drag.py" `
    --service_file (Join-Path $OutputDir "trace_service.json") `
    --output_dir $OutputDir `
    --device_name "device"
} finally {
  & $Python ".\skills\trace-stop\scripts\cleanup_trace_processor.py" `
    --output_dir $OutputDir
}
```

专项结果使用 Perfetto 原始纳秒时间戳；展示给用户时才转换为毫秒。120 Hz 设备的一帧预算约为 8.33 ms，实际刷新率以 trace 中的 `renderRate` 为准。

## 7. 报告和多设备对比

单个结果生成 HTML/Markdown/标准化 JSON：

```powershell
& $Python ".\skills\report\scripts\generate_html_report.py" `
  --input $OutputDir `
  --output_dir (Join-Path $OutputDir "report")
```

两台设备对比：

```powershell
& $Python ".\skills\widget-drag\scripts\compare_widget_results.py" `
  --test "C:\absolute\path\test\recording-widget-drag-result.json" `
  --competitor "C:\absolute\path\competitor\recording-widget-drag-result.json" `
  --output_dir (Join-Path $Root "runs\comparison")
```

交付前应至少存在：

- `recording-widget-drag-result.json`
- `standardized_analysis.json`
- `report.md`
- `report.html`
- 多设备任务额外生成 `comparison_summary.json` 和 `comparison_summary.md`

## 8. 证据判定规则

- 查询失败、表不存在、字段缺失：标记 `insufficient_evidence` / `不足以判定`，不能当作正常；
- 没有 logcat：明确写“日志证据不可用，不能从 Android logcat 侧判定查杀、冻结或关联拉起”；
- 结论必须包含实际值、阈值、严重度、原因和 evidence references；
- 不要只报告单个最大值，保留 top Slice、时间窗口和线程/进程归属；
- `View.onTouchListener`、VRI、draw/present、InputConsumer、WMS relayout、锁竞争、PresentFence/GPU wait 必须区分，不要把所有耗时归因给应用主线程；
- 完整 trace 的 Jank 必须和拖动时间窗分开解释。

## 9. 失败重试顺序

1. 查看 `logs\setup_windows.log` 和 `windows_environment.json`；
2. 检查 Python 是否 64 位且版本满足要求；
3. 如果配置了 Windows 离线包，运行 `verify_windows_bundle.ps1`；
4. 只有存在已校验离线包时，网络异常后才执行 `setup_windows.ps1 -Offline`；
5. 有公司包源但在线安装失败时检查 `PERF_PYPI_INDEX_URL`、代理和证书，再执行 `-Online`；
6. 环境成功后再启动 Trace Processor，不要在环境未就绪时分析 trace；
7. 分析完成后确认 `trace_service.json` 已被清理。

不要删除 `.venv`、`.bootstrap`、`.tools` 或 `offline-wheels` 作为第一步修复手段；只有明确需要重建时才由用户授权删除。

## 10. Agent 最终回复格式

```yaml
status: completed | insufficient_evidence | failed
agent: perf-agent
request_id: <request_id>
environment:
  status: ready | fallback_local_wheels | failed
  state_file: C:\absolute\path\windows_environment.json
artifacts:
  - path: C:\absolute\path\recording-widget-drag-result.json
    type: recording-widget-drag-result.json
  - path: C:\absolute\path\standardized_analysis.json
    type: standardized_analysis.json
  - path: C:\absolute\path\report.html
    type: report.html
summary: concise Chinese conclusion
evidence_refs: []
next_agent: null
```

最终回复必须说明环境采用了公司包源还是本地 wheel 回退，并列出实际生成的绝对路径。
