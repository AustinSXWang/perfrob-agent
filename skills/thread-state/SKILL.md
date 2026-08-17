---
name: thread-state
description: Aggregate thread_state events into Running, Runnable, Sleeping, IO, and Non-IO durations, ratios, thresholds, and evidence.
---

# Thread state

Use `scripts/analyze_thread_state.py` with a URL or fixture events. The window
duration is always the denominator; raw and canonical states are both emitted.
