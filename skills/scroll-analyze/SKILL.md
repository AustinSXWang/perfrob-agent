---
name: scroll-analyze
description: Orchestrate scroll and rendering jank analysis using frame-drop windows and the shared root-cause workflow.
---

# Scroll/frame-drop center

Use `scripts/scroll_frame_drop_analyze_center.py`. It discovers frame-drop
windows, reuses thread-state and threshold analysis, and emits the same
standardized schema as boot analysis.
