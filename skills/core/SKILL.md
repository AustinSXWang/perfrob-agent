---
name: core
description: Shared Perf contracts for trace services, SQL templates, thresholds, models, and time units; use when extending any analysis skill.
---

# Shared contracts

Business skills import the dependency-free modules in `skills/_shared`. The
files in `scripts/` are compatibility entry points matching the architecture
document. Keep SQL parameterized, use task-scoped output directories, and
return “不足以判定” when evidence is missing.

`scripts/runtime_paths.py` is the portable path resolver. Use it when a skill
needs the workspace root, local `.tools/trace_processor`, configuration files,
or a task-scoped output directory; do not hard-code a developer's home path.
