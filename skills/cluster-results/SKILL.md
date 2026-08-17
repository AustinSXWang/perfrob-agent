---
name: cluster-results
description: Normalize and cluster standardized Perf results across samples, preserving traceable source paths and producing an HTML view.
---

# Cluster results

Use `scripts/cluster_analysis.py --input_dir RESULTS --output_dir OUT`.
Metrics are normalized by unit, grouped by root-cause dimensions and app/device,
and linked back to each source JSON.
