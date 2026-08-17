# Linux

> [!WARNING]
> Linux 版本尚未在真实 Linux 环境及真实 trace 上完成端到端验证。下面的脚本是基于
> macOS 已验证实现提供的适配入口。建议结合 AI 检查发行版、CPU 架构、Python、
> 网络、代理和权限后再搭建；不要让 AI 上传 trace，或绕过依赖及二进制校验。

Perf on Linux uses the system Python launcher, `venv`, and pinned `pip`
dependencies. It does not install, bundle, bootstrap, or require uv.

```bash
./platforms/linux/setup.sh
source .venv/bin/activate
```

The setup script requires Python 3.10 or newer, creates `.venv`, installs
`perfetto==0.57.2` and `protobuf==7.35.1`, then downloads the matching verified
Trace Processor into the ignored local `.tools/` directory.

Do not place traces inside the Git checkout. Use an absolute input path and a
task output directory outside the repository when practical.
