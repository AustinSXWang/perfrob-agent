# Windows

> [!WARNING]
> Windows 版本尚未在真实 Windows 环境及真实 trace 上完成端到端验证，Windows
> 离线环境配置包也未经验证。建议结合 AI，先让它阅读根目录
> `WINDOWS_AGENT_RUNBOOK.md`，再根据目标机器的 Python、公司包源、代理、证书、
> 权限和 CPU 架构搭建环境。不得绕过 SHA-256 校验，也不得向 AI 或外部服务上传
> trace、logcat 或分析结果。

Windows is the only Perf platform that bootstraps uv. Start from the
repository root:

```powershell
.\setup_windows.cmd
```

The setup is idempotent and creates ignored local `.bootstrap`, `.venv`,
`.tools`, `logs`, and `windows_environment.json` state. It uses a configured
company package index when available and otherwise uses the system default
index. The uv lock is kept only at `platforms\windows\uv.lock`; macOS and Linux
do not contain or consume a uv lock.

An optional offline bundle may be placed under
`platforms\windows\offline-wheels`. It must include `SHA256SUMS.txt`; offline
mode refuses to bypass verification. The bundle mechanism and bundle contents
must be validated on the target Windows machine before production use:

```powershell
.\setup_windows_offline.cmd
```

Do not commit generated environment state, package-index URLs, credentials,
Trace Processor logs, traces, or analysis outputs.
