# Optional Windows offline bundle

> [!CAUTION]
> Windows 离线环境配置包目前未经真实 Windows 环境验证。即使 SHA-256 校验通过，
> 也只能证明文件完整性，不能证明依赖兼容性或分析链路可用。建议结合 AI 在目标机器
> 上完成 Python 架构、wheel 标签、Trace Processor 和最小分析流程验证。

This directory is Windows-only. A private or release bundle may place the
reviewed uv, Perfetto, and protobuf wheels here together with `SHA256SUMS.txt`.
The setup script verifies every listed file and refuses offline mode when the
manifest is absent.

Do not put credentials, package-index configuration, traces, logs, or analysis
outputs in this directory. macOS and Linux must not receive a copy of this
wheelhouse and do not use uv.
