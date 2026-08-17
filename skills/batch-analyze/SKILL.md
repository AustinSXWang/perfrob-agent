---
name: batch-analyze
description: Analyze many Perfetto traces with isolated per-sample outputs, bounded concurrency, and failure-preserving summaries.
---

# Batch analysis

Use `scripts/batch_analyze.py`. Inputs may be a trace or directory containing
`.pftrace`, `.ftrace`, and `.perfetto`; each sample gets a separate run folder.
One failed sample never hides the others.
