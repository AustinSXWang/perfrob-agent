# Perf Android Performance Agent

> [!IMPORTANT]
> 本项目基于 macOS 环境搭建，并且目前只在 macOS 上完成了实际开发与验证。
> Windows 和 Linux 版本尚未经过真实环境及真实 trace 的端到端验证；Windows
> 离线环境配置包同样未经验证。Windows/Linux 使用者应结合 AI，依据目标机器的
> Python、网络、代理、架构和权限情况完成环境搭建与排障。AI 必须先阅读对应平台
> 文档，不得绕过 SHA-256/依赖校验，也不得上传或同步真实 trace、logcat 和分析结果。
>
> 仓库 CI 仅验证 manifest、skill 结构、脚本语法边界和信息泄露规则，不代表
> Windows/Linux 性能分析运行链路已经验证。

Perf is a shareable `@perf-agent` for evidence-linked Android performance
diagnosis. It combines Perfetto traces, thread-state analysis, Android logs,
product thresholds, and reproducible JSON/Markdown/HTML reports.

The repository contains agent code and synthetic tests only. Real traces,
logcat captures, analysis runs, generated reports, local paths, device data,
and credentials are explicitly excluded and checked in CI.

## Repository layout

```text
perf-agent/
├── .github/                 GitHub issue, pull-request, and CI configuration
├── agents/perf-agent/       Agent definition and 27-skill manifest
├── skills/                  Shared, platform-independent analysis skills
├── platforms/
│   ├── macos/               venv + pip setup; no uv bootstrap
│   ├── linux/               venv + pip setup; no uv bootstrap
│   └── windows/             Windows-only uv bootstrap and offline-bundle hooks
├── scripts/                 Safety, synchronization, and validation tools
├── tests/fixtures/          Synthetic fixtures only
└── docs/skill-spec.md       Architecture and skill contracts
```

Business logic is shared once under `skills/`. The platform directories contain
only setup and runtime adapters, which prevents the macOS, Linux, and Windows
versions from drifting apart.

## Platform setup

### macOS

```bash
./platforms/macos/setup.sh
```

### Linux

```bash
./platforms/linux/setup.sh
```

### Windows

```powershell
.\setup_windows.cmd
```

Windows is the only platform that bootstraps uv, and its lock is isolated at
`platforms/windows/uv.lock`. macOS and Linux use Python's standard `venv` plus
pinned `pip` dependencies and do not install or require uv.

## Invoke the agent

```text
@perf-agent

request_id: launch-20260817-001
输入: <absolute trace/log paths>
场景: Android 冷启动卡顿
范围: 初始化 Trace Processor、定位窗口、根因分析、生成报告
预期产物: standardized_analysis.json、report.md、report.html
```

Follow `agents/AGENT_PROTOCOL.md`. A trace query failure, missing table, absent
counter, or unavailable log anchor must be reported as `insufficient_evidence`.

## Skills

The 27 registered skills use short, stable names:

| | | | |
| --- | --- | --- | --- |
| `core` | `setup-windows` | `trace-start` | `trace-stop` |
| `log-prep` | `launch-analyze` | `scroll-analyze` | `widget-drag` |
| `report` | `batch-analyze` | `cluster-results` | `export-excel` |
| `cpu-topology` | `find-process` | `find-launch` | `find-jank` |
| `align-logs` | `thread-state` | `running` | `flamegraph` |
| `runnable` | `system-load` | `memory` | `sleeping` |
| `io` | `blocking` | `logs` | |

Standard artifact names such as `standardized_analysis.json` remain stable.

## Safe local synchronization

From this repository, synchronize only agent and skill source from the parent
Perf workspace:

```bash
./scripts/sync_from_workspace.sh
python3 scripts/check_public_safety.py
```

The synchronization script uses an allowlist and never copies `runs/`, traces,
logs, reports, virtual environments, downloaded tools, or environment state.

## Connect to GitHub

The directory is already initialized as a Git repository on branch `main`.
After creating an empty GitHub repository, review the safety check and connect
the remote:

```bash
python3 scripts/check_public_safety.py
git add .
git commit -m "Initial public Perf agent"
git remote add origin <github-repository-url>
git push -u origin main
```

No remote is configured automatically because its URL and ownership must come
from the repository owner.

## License

Apache-2.0. See `LICENSE`.
