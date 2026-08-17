# Perf contributor instructions

Read `agents/AGENT_PROTOCOL.md` before invoking the Android performance agent.
Use the exact registered mention `@perf-agent` and pass a request ID, absolute
input paths, scope, and expected artifacts.

Validation status is part of the evidence contract: the project was built and
validated on macOS. Windows, Linux, and the Windows offline environment bundle
have not received real-platform, real-trace end-to-end validation. Do not claim
otherwise. When working on Windows or Linux, use AI to inspect and adapt the
environment to the target machine, and retain this limitation as
`insufficient_evidence` until an actual platform run proves the workflow.

Platform setup is intentionally asymmetric:

- Windows: read `WINDOWS_AGENT_RUNBOOK.md`, then start with
  `setup_windows.cmd`; uv bootstrap is supported only here.
- macOS: follow `platforms/macos/README.md`; use standard `venv` and `pip`.
- Linux: follow `platforms/linux/README.md`; use standard `venv` and `pip`.

Never add real traces, logcat captures, generated reports, task output, local
absolute paths, device identifiers, package-index credentials, or Trace
Processor state to this repository. Run `python scripts/check_public_safety.py`
before every commit. Missing evidence must remain `insufficient_evidence`; do
not convert it into a healthy conclusion.
