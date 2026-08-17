---
name: flamegraph
description: Query Perfetto CPU sampling call stacks and build evidence-linked folded stacks, JSON summaries, and self-contained HTML flame graphs. Use for Android hot-path, sampled CPU, native/Java stack, or "where is CPU time spent" analysis when a trace contains perf_sample and stack_profile tables, or when synthetic sampled-stack JSON is supplied.
---

# Build a flame graph

Use `scripts/build_flamegraph.py` after `trace-start` has initialized Trace
Processor. Treat a flame graph as sampled-stack evidence, not wall-clock time or
proof of causality.

## Workflow

1. Select one PID, TID, process name, and/or explicit trace window. Keep
   Perfetto timestamps in nanoseconds.
2. Run the script with the task's Trace Processor query URL:

   ```bash
   python3 skills/flamegraph/scripts/build_flamegraph.py \
     --url http://127.0.0.1:9001/query \
     --pid 1234 --start_time_ns 1000000000 --end_time_ns 2000000000 \
     --output_dir run_<request_id>/flamegraph
   ```

3. Inspect `flamegraph.json` before interpreting `flamegraph.html`. Confirm the
   sample count, selected scope, top stacks, top self frames, and unresolved
   sample count.
4. Correlate hot frames with thread-state, frequency, runnable, IO, launch, or
   jank evidence before assigning a root cause.
5. Keep all four generated artifacts in the task-scoped run directory. Never
   sync them, the trace, or Trace Processor query records to the public repo.

Use `--input synthetic.json` instead of `--url` for fixtures. Fixture objects
may contain `samples` or `rows`; each row accepts `stack` as a semicolon-delimited
root-to-leaf string or a frame list, plus `samples` or `sample_count`.

## Evidence rules

- Return `insufficient_evidence` when the required Perfetto tables are missing,
  the query fails, no samples match the scope, or no callsite resolves to a
  stack. Preserve the concrete reason.
- Do not interpret sample count as nanoseconds, duration, CPU utilization, or
  exact function cost. Report sample percentages only.
- Treat `[unknown]`, `[truncated]`, unwind errors, and missing symbols as lower
  confidence. Do not fabricate symbol names.
- Keep PID/TID and time-window filters in the JSON evidence contract. Use
  absolute artifact paths in the handoff.
- Read `references/perfetto-sampling.md` when changing the SQL or diagnosing
  schema/symbolization compatibility.

## Outputs

- `flamegraph.folded`: deterministic folded stacks and integer sample weights.
- `flamegraph.json`: status, filters, coverage, top stacks/frames, and artifacts.
- `flamegraph.html`: self-contained SVG flame graph with zoom and search.
- `flamegraph-query.sql`: exact local query when `--url` is used; never publish.
