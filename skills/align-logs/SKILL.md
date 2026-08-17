---
name: align-logs
description: Map trace windows to Android log timestamps using nearest SurfaceFlinger commit anchors and explicit uncertainty reporting.
---

# Trace/log alignment

Use `scripts/find_log_start_end.py`. If no anchor can be matched, the result is
“不足以判定” and explains the time-base mismatch or missing evidence.
