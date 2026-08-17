---
name: cpu-topology
description: Resolve Android trace fingerprints to a versioned CPU topology knowledge base, with explicit unknown-device fallback.
---

# CPU architecture

Use `scripts/get_cpu_architecture.py`. Supply `--fingerprint` when available or
`--url` to query trace metadata. Unknown products remain unknown and retain the
original fingerprint.
