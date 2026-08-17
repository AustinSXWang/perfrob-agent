---
name: log-prep
description: Discover, safely decompress, deduplicate, and stream-merge Android logcat files from folders or archives.
---

# Preprocess Android logs

Use `scripts/preprocess_logs.py --log_path INPUT --output_dir RUN_DIR`.
Supported ZIP/TAR/GZ/BZ2/XZ archives are unpacked into a temporary task folder;
matching `applogcat-log*` and `*_adb_logcat_*` files are sorted and merged.
The JSON summary records skipped/corrupt files and never treats missing logs as
proof that no issue exists.
