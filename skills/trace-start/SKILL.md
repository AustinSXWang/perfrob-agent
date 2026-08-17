---
name: trace-start
description: Start and health-check a Perfetto Trace Processor HTTP service for a trace, persist task-scoped metadata, and return its query URL.
---

# Initialize Trace Processor

Use `scripts/prepare_trace_processor.py` once to install a verified local
binary, then use `scripts/init_trace_processor.py` before SQL-backed analysis.
The initializer discovers `.tools/trace_processor`, Windows `.exe` variants,
`PERF_TRACE_PROCESSOR`, or a PATH binary. Pass a trace and output directory;
it chooses a free port, validates with a real `/query` request, and writes
`trace_service.json`. Use `--url` for an already running service. The Windows
offline bundle includes a verified `trace_processor_shell.exe`, so no download
step is required on a network-restricted machine.

The project pins the matching `perfetto` Python binding in `pyproject.toml`; it
handles the protobuf RPC response used by newer Trace Processor releases.
