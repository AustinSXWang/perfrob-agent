---
name: find-jank
description: Group frame-drop events by PID, thread name, and TID, retaining both the worst event and the complete raw list.
---

# Frame drops

Use `scripts/find_frame_drop.py`; provide fixture JSON or a Trace Processor URL.
The output keeps frequent small drops as well as each group's maximum.
