---
name: runnable
description: Diagnose long Runnable waits through bounded event-level queries, RT/VIP, affinity, load, preemption, and CPU evidence.
---

# Runnable analysis

Use `scripts/analyze_runnable_detail.py`. It separates candidate extraction,
feature collection, decision rules, and evidence aggregation; query count per
event is capped by configuration.
