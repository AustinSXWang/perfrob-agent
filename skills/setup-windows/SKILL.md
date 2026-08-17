---
name: setup-windows
description: Prepare and diagnose the supported Windows uv environment for Perf; use for Windows first setup, CI, dependency changes, offline-wheel fallback, or environment troubleshooting. Do not use on macOS or Linux.
---

# Set up Windows

For Windows first-time setup, use the project-level `scripts/setup_windows.ps1`
(or `setup_windows.cmd`) rather than asking an agent to assemble the
environment interactively. It is idempotent, checks Python architecture,
provisions uv and `.venv`, prefers a configured company package index, retries
online installation, and falls back to the bundled wheelhouse. It writes
`windows_environment.json` and `logs/setup_windows.log` for diagnostics. Use
`-Offline` to force the local wheelhouse or `-Online -PackageIndexUrl <url>` to
force an internal index.

For an already prepared environment, run `scripts/prepare_uv_env.py`. It
reports uv/Python versions and checks the lock/project files without changing
state unless `--sync` is supplied.

Do not use this skill on macOS or Linux. Those platforms must create a standard
Python `venv` and install with `pip`; they do not bootstrap, bundle, or require
uv.
