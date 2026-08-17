---
name: trace-stop
description: Idempotently stop only the Trace Processor recorded for a Perf task and remove its task metadata.
---

# Clean up Trace Processor

Use `scripts/cleanup_trace_processor.py --output_dir RUN_DIR` in success and
failure paths. It validates the recorded PID, never kills by process name, and
succeeds when no service metadata exists.
