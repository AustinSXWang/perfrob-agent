---
name: export-excel
description: Export standardized Perf batch results to a spreadsheet when Excel-compatible tabular output is required.
---

# Excel export

Use `scripts/excel_export.py`. It writes `.xlsx` with openpyxl when available,
and otherwise emits a standards-compatible CSV plus a clear fallback status.
