# Perfetto sampled-stack contract

## Required tables

The primary query joins these Perfetto tables:

- `perf_sample`: timestamp, thread, CPU, CPU mode, callsite, and unwind status.
- `stack_profile_callsite`: leaf-to-parent callsite chain and frame IDs.
- `stack_profile_frame`: symbol/deobfuscated frame names.
- `thread` and `process`: stable trace-scoped thread/process identifiers.

The script resolves each sampled leaf to a root-to-leaf stack with a recursive
CTE. It groups identical stacks and counts samples; it does not sum slice
durations. Table or column errors are evidence gaps because Perfetto schemas can
vary by producer, trace configuration, and Trace Processor version.

## Interpretation

- `samples / total_samples` estimates relative sampled presence in the selected
  scope. It is not exact CPU time.
- A frame's self samples count stacks ending at that frame. Inclusive samples
  include stacks in which the frame appears anywhere in the path.
- Kernel and user samples may coexist. Filter with `--cpu_mode` when the trace's
  producer reports a useful `cpu_mode` value.
- Missing symbols, unwind errors, sparse sampling, short windows, and biased
  sampling lower confidence. Preserve these limits in conclusions.
- Process and thread labels are added above the sampled call stack so a graph
  spanning multiple targets cannot silently merge their weights.

## Capture limitations

Many Android traces do not contain CPU stack samples by default. A scheduler or
atrace-only recording can support thread-state analysis while still being
insufficient for a flame graph. In that case, report the missing sampling stack
evidence; do not synthesize stacks from slices.

Symbolization depends on the capture and symbol pipeline. Native addresses or
unknown frames are valid raw evidence but usually cannot support a function-level
root-cause claim without symbols. Java/JIT frames may also depend on producer and
Perfetto version support.

## Safety

Generated folded stacks, SQL, HTML, and JSON can reveal application identifiers,
thread names, and function names. Store them only under the task run directory.
Do not add them to Git, issues, Actions artifacts, or external services.
