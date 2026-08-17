# macOS

> [!NOTE]
> 本项目基于 macOS 搭建并完成实际开发验证。其他平台目录是适配实现，不代表已在
> 对应真实环境中完成端到端验证。

Perf on macOS uses the system Python launcher, `venv`, and pinned `pip`
dependencies. It does not install, bundle, bootstrap, or require uv.

```bash
./platforms/macos/setup.sh
source .venv/bin/activate
```

The setup script requires Python 3.10 or newer, creates `.venv`, installs
`perfetto==0.57.2` and `protobuf==7.35.1`, then downloads the matching verified
Trace Processor into the ignored local `.tools/` directory.

Do not place traces inside the Git checkout. Use an absolute input path and a
task output directory outside the repository when practical.
