---
name: io
description: Analyze thread IO waits plus text-trace EROFS/F2FS read pages, prefetch effectiveness, long IO, and repeated LBA evidence.
---

# IO analysis

The SQL scripts cover aggregate IO, pre-read, and top long events. Text scripts
cover filesystem pages and LBA repetition; `trace_splitter.py` bounds large
inputs by time window.
