---
name: widget-drag
description: Diagnose severe jank while dragging the Android screen-recording floating widget by correlating input dispatch, app relayout/draw, SurfaceFlinger recording-display work, frame timeline jank, and thread scheduling.
---

# Recording-widget drag analysis

Use `scripts/analyze_recording_widget_drag.py` with a Trace Processor service
file or query URL. The skill is designed for traces containing
`ZUIScreenRecordStatusbarFloatingPanel`, `FloatView`, and `Recording Display`
events, but records explicit insufficient-evidence reasons when a vendor uses
different names.

It emits `recording-widget-drag-result.json` with the selected window, raw
Perfetto nanosecond timestamps, refresh-rate-derived frame budget, event
latencies, frame/jank statistics, target tracks/processes, scheduling
summaries, and evidence-backed findings. It also captures portable causal
patterns (`relayoutWindow`, `performSurfacePlacement`, WindowManager lock
contention, present/GPU waits, and Choreographer work) with overlap counts and
top instances. It keeps the complete top-event lists so a report can link back
to trace timestamps instead of relying on a single maximum.

Perfetto `ts`/`dur` values are nanoseconds; convert to milliseconds with
`value / 1_000_000`. A missing table or failed query is retained in
`failures` and must be reported as insufficient evidence rather than normal
behavior. Use `skills/report/scripts/generate_html_report.py` to
render specialized `findings` alongside the standard `anomalies` schema.
