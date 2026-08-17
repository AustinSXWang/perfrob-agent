---
name: launch-analyze
description: Orchestrate Perf startup, cold/warm launch, and page-transition trace analysis into evidence-linked standardized results.
---

# Boot/transition center

Use `scripts/boot_transition_analyze_center.py`. It composes range discovery,
thread-state aggregation, configured thresholds, optional SQL evidence and
reporting. A missing event or failed branch is retained as “不足以判定” with a
reason; cleanup is attempted in a `finally` path.
