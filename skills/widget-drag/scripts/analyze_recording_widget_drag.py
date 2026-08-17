#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.jsonio import dump_json
from skills._shared.trace import ServiceInfo, TraceService, load_service
from skills._shared.thresholds import load_thresholds


def number(value: Any, default: float = 0.0) -> float:
    if value is None or str(value) in {"[NULL]", "None", "null"}: return default
    try: return float(value)
    except (TypeError, ValueError): return default


def query(tp: TraceService, sql: str) -> list[dict[str, Any]]:
    return tp.query(sql)


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze dragging of a screen-recording floating widget")
    parser.add_argument("--service_file", help="trace_service.json produced by trace-start")
    parser.add_argument("--url", help="Trace Processor base URL or /query URL")
    parser.add_argument("--output_dir", default=".")
    parser.add_argument("--device_name", default="unknown")
    parser.add_argument("--top_n", type=int, default=20)
    parser.add_argument("--thresholds", help="Optional product threshold JSON")
    args = parser.parse_args()
    if args.service_file:
        info = load_service(str(Path(args.service_file).parent))
    elif args.url:
        base = args.url.rstrip("/")
        if base.endswith("/query"): base = base[:-6]
        info = ServiceInfo(0, 0, base, base + "/query", "", 0)
    else:
        raise SystemExit("one of --service_file or --url is required")
    tp = TraceService(info, timeout=30)
    evidence: list[dict[str, Any]] = []
    failures: list[str] = []

    def run(label: str, sql: str) -> list[dict[str, Any]]:
        try:
            rows = query(tp, sql); evidence.append({"id": f"evidence-{label}", "source": label, "type": "sql_rows", "rows": len(rows), "sql": sql}); return rows
        except Exception as exc:
            failures.append(f"{label}: {exc}"); return []

    # Perfetto's built-in ts/dur columns are nanoseconds. Keep raw values in
    # ns and convert to milliseconds only in human-facing findings.
    bounds = run("trace_bounds", "select min(ts) as start_ns,max(ts+dur) as end_ns from slice")
    start_ns = number(bounds[0].get("start_ns")) if bounds else 0
    end_ns = number(bounds[0].get("end_ns")) if bounds else 0
    target = "(name like '%ZUIScreenRecordStatusbarFloatingPanel%' or name like '%Recording Display%' or name like '%FloatView%')"
    events = run("widget_events", f"""
      select ts,dur,name,track_id from slice where {target}
      order by dur desc limit 1000
    """)
    summary = run("widget_event_summary", f"""
      select case
        when name like 'InputConsumer processing%' then 'input_consumer'
        when name like 'View.onTouchListener%' then 'on_touch'
        when name like 'VRI[ZUIScreenRecordStatusbarFloatingPanel]%' then 'vri'
        when name like 'draw-VRI[ZUIScreenRecordStatusbarFloatingPanel]%' then 'draw'
        when name like 'present for Recording Display%' then 'present_recording'
        when name like 'drawLayersInternal for Recording Display%' then 'draw_layers_recording'
        when name like '%action=MOVE%' then 'move_dispatch'
        else 'other' end as kind,
        count(*) as count, sum(dur) as total_ns, avg(dur) as avg_ns, max(dur) as max_ns
      from slice where {target} group by kind order by total_ns desc
    """)
    motion = run("motion_events", """
      select ts,dur,name,track_id from slice
      where name like '%ZUIScreenRecordStatusbarFloatingPanel%' and name like '%action=MOVE%'
      order by ts limit 1000
    """)
    motion_start = min((number(row.get("ts")) for row in motion), default=start_ns)
    motion_end = max((number(row.get("ts")) + number(row.get("dur")) for row in motion), default=end_ns)
    frame_window = f"ts < {int(motion_end)} and ts+dur > {int(motion_start)}"
    frames = run("actual_frames", f"""
      select ts,dur,layer_name,present_type,on_time_finish,jank_type,jank_severity_type,jank_tag,jank_score
      from actual_frame_timeline_slice
      where {frame_window}
      order by ts limit 2000
    """)
    frame_summary = run("frame_summary", f"""
      select layer_name,jank_type,jank_severity_type,jank_tag,present_type,
        count(*) as count,sum(dur) as total_ns,avg(dur) as avg_ns,max(dur) as max_ns,
        sum(case when on_time_finish=0 then 1 else 0 end) as late_count
      from actual_frame_timeline_slice
      where {frame_window}
      group by layer_name,jank_type,jank_severity_type,jank_tag,present_type
      order by late_count desc,count desc limit 100
    """)
    frame_summary_full = run("frame_summary_full", """
      select layer_name,jank_type,jank_severity_type,jank_tag,present_type,
        count(*) as count,sum(dur) as total_ns,avg(dur) as avg_ns,max(dur) as max_ns,
        sum(case when on_time_finish=0 then 1 else 0 end) as late_count
      from actual_frame_timeline_slice
      group by layer_name,jank_type,jank_severity_type,jank_tag,present_type
      order by late_count desc,count desc limit 100
    """)
    tracks = run("target_tracks", f"""
      select s.track_id,count(*) as slice_count,sum(s.dur) as slice_total_ns,
        tt.utid,th.tid,th.name as thread_name,th.upid,p.pid,p.name as process_name,p.cmdline
      from slice s left join thread_track tt on tt.id=s.track_id
      left join thread th on th.utid=tt.utid left join process p on p.upid=th.upid
      where (s.name like '%ZUIScreenRecordStatusbarFloatingPanel%' or s.name like '%Recording Display%' or s.name like '%FloatView%')
      group by s.track_id,tt.utid,th.tid,th.name,th.upid,p.pid,p.name,p.cmdline
      order by slice_total_ns desc limit 100
    """)
    target_tids = sorted({int(number(row.get("tid"))) for row in tracks if number(row.get("tid"))})
    scheduling: dict[str, Any] = {}
    if target_tids:
        tid_sql = ",".join(str(tid) for tid in target_tids[:30])
        scheduling["thread_state"] = run("target_thread_state", f"""
          select ts,dur,state,utid from thread_state
          where utid in (select utid from thread where tid in ({tid_sql}))
            and ts < {int(motion_end)} and ts+dur > {int(motion_start)}
          order by dur desc limit 1000
        """)
        scheduling["sched_top"] = run("target_sched", f"""
          select ss.ts,ss.dur,ss.cpu,ss.utid,th.tid,th.name, p.pid,p.name as process_name
          from sched_slice ss join thread th using(utid) left join process p using(upid)
          where th.tid in ({tid_sql}) and ss.ts < {int(motion_end)} and ss.ts+ss.dur > {int(motion_start)}
          order by ss.dur desc limit 100
        """)
        scheduling["thread_state_summary"] = run("target_thread_state_summary", f"""
          select th.tid,th.name,ts.state,count(*) as slice_count,sum(ts.dur) as dur_ns,
            avg(ts.dur) as avg_ns,max(ts.dur) as max_ns
          from thread_state ts join thread th using(utid)
          where th.tid in ({tid_sql}) and ts.ts < {int(motion_end)} and ts.ts+ts.dur > {int(motion_start)}
          group by th.tid,th.name,ts.state order by th.tid,dur_ns desc
        """)
        scheduling["sched_summary"] = run("target_sched_summary", f"""
          select th.tid,th.name,count(*) as slice_count,sum(ss.dur) as dur_ns,
            avg(ss.dur) as avg_ns,max(ss.dur) as max_ns
          from sched_slice ss join thread th using(utid)
          where th.tid in ({tid_sql}) and ss.ts < {int(motion_end)} and ss.ts+ss.dur > {int(motion_start)}
          group by th.tid,th.name order by dur_ns desc
        """)

    # These names are deliberately broad Android/WindowManager patterns. They
    # are useful across vendor builds and expose the usual source of drag
    # stalls: WMS relayout/placement, monitor locks, compositor fences, and
    # application traversal. Keep both aggregate and top instances so a report
    # can distinguish recurring cost from one pathological event.
    causal_patterns = [
        ("wms_relayout", "relayoutWindow%"),
        ("surface_placement", "performSurfacePlacement%"),
        ("surface_changes", "applySurfaceChanges%"),
        ("post_layout_policy", "applyPostLayoutPolicy%"),
        ("input_monitor_update", "android.os.Handler: com.android.server.wm.InputMonitor%"),
        ("monitor_contention", "monitor contention%"),
        ("lock_contention", "Lock contention%"),
        ("present_fence_wait", "waiting for presentFence%"),
        ("gpu_completion_wait", "waiting for GPU completion%"),
        ("wait_forever", "waitForever%"),
        ("perform_layout", "performLayout%"),
        ("choreographer_do_frame", "Choreographer#doFrame%"),
        ("frame_signal", "CG_Sf_FrameSignal]%"),
    ]
    causal_values = ",".join(
        "('%s', '%s')" % (kind.replace("'", "''"), pattern.replace("'", "''"))
        for kind, pattern in causal_patterns
    )
    causal_summary = run("causal_summary", f"""
      with patterns(kind,pattern) as (values {causal_values})
      select patterns.kind,count(*) as count,sum(s.dur) as total_ns,avg(s.dur) as avg_ns,max(s.dur) as max_ns
      from slice s join patterns on s.name like patterns.pattern
      where s.ts < {int(motion_end)} and s.ts+s.dur > {int(motion_start)}
      group by patterns.kind order by total_ns desc
    """)
    causal_top = run("causal_top", f"""
      with patterns(kind,pattern) as (values {causal_values})
      select s.ts,s.dur,patterns.kind,s.name,s.track_id,th.tid,th.name as thread_name,
        p.pid,p.name as process_name
      from slice s join patterns on s.name like patterns.pattern
      left join thread_track tt on tt.id=s.track_id left join thread th on th.utid=tt.utid
      left join process p on p.upid=th.upid
      where s.ts < {int(motion_end)} and s.ts+s.dur > {int(motion_start)}
      order by s.dur desc limit {max(args.top_n, 1) * 10}
    """)
    causal_overlap = run("causal_overlap", f"""
      with moves as (
        select ts,dur from slice
        where name like '%ZUIScreenRecordStatusbarFloatingPanel%' and name like '%action=MOVE%'
          and ts < {int(motion_end)} and ts+dur > {int(motion_start)}
      ), patterns(kind,pattern) as (values {causal_values})
      select patterns.kind,count(*) as overlapping_move_count,
        max(s.dur) as max_ns
      from moves join slice s on s.ts < moves.ts+moves.dur and s.ts+s.dur > moves.ts
        join patterns on s.name like patterns.pattern
      group by patterns.kind order by overlapping_move_count desc
    """)

    render_rate = run("render_rate", f"""
      select count(*) as count,avg(cast(substr(name, instr(name,' ')+1, instr(name,' Hz')-instr(name,' ')-1) as double)) as avg_hz,
        max(cast(substr(name, instr(name,' ')+1, instr(name,' Hz')-instr(name,' ')-1) as double)) as max_hz
      from slice where name like 'renderRate%Hz' and ts < {int(motion_end)} and ts+dur > {int(motion_start)}
    """)
    thresholds = load_thresholds(args.thresholds or str(Path(__file__).resolve().parents[2] / "configs" / "product_spec_and_standard.json"))
    refresh_hz = number(render_rate[0].get("max_hz"), 60.0) if render_rate and number(render_rate[0].get("max_hz"), 0) > 0 else 60.0
    frame_budget_ms = 1000.0 / refresh_hz
    findings = []
    if not events:
        findings.append({"id": "finding-no-widget-events", "severity": "unknown", "conclusion": "不足以判定", "reason": "未找到录屏悬浮窗事件；可能是厂商命名不同或 Trace 未覆盖拖动阶段。"})
    if motion:
        max_motion = max(motion, key=lambda row: number(row.get("dur")))
        if number(max_motion.get("dur")) / 1_000_000 > frame_budget_ms:
            findings.append({"id": "finding-input-latency", "severity": "high", "conclusion": "拖动输入发布耗时超过当前刷新率的一帧预算", "actual_ms": number(max_motion.get("dur")) / 1_000_000, "threshold_ms": frame_budget_ms, "refresh_hz": refresh_hz, "evidence_refs": ["evidence-motion_events", "evidence-render_rate"]})
    input_rows = [row for row in summary if row.get("kind") == "input_consumer"]
    if input_rows and number(input_rows[0].get("avg_ns")) / 1_000_000 > frame_budget_ms:
        findings.append({"id": "finding-input-consumer-latency", "severity": "high", "conclusion": "InputConsumer 处理平均耗时超过一帧预算，拖动事件可能在输入管线中排队", "actual_avg_ms": number(input_rows[0].get("avg_ns")) / 1_000_000, "actual_max_ms": number(input_rows[0].get("max_ns")) / 1_000_000, "threshold_ms": frame_budget_ms, "refresh_hz": refresh_hz, "evidence_refs": ["evidence-widget_event_summary", "evidence-causal_summary"]})
    contention = next((row for row in causal_summary if row.get("kind") == "monitor_contention"), None)
    if contention and number(contention.get("max_ns")) / 1_000_000 > frame_budget_ms:
        findings.append({"id": "finding-wms-lock-contention", "severity": "high", "conclusion": "WindowManager/system_server 在拖动期间发生明显 relayout 锁竞争，阻塞 InputMonitor/动画或 binder 线程", "actual_max_ms": number(contention.get("max_ns")) / 1_000_000, "total_ms": number(contention.get("total_ns")) / 1_000_000, "threshold_ms": frame_budget_ms, "evidence_refs": ["evidence-causal_summary", "evidence-causal_top", "evidence-causal_overlap"]})
    relayout = next((row for row in causal_summary if row.get("kind") == "wms_relayout"), None)
    if relayout and number(relayout.get("max_ns")) / 1_000_000 > frame_budget_ms:
        findings.append({"id": "finding-wms-relayout", "severity": "high", "conclusion": "com.android.systemui 的 WMS relayout 在拖动窗口内超过一帧预算", "actual_max_ms": number(relayout.get("max_ns")) / 1_000_000, "total_ms": number(relayout.get("total_ns")) / 1_000_000, "threshold_ms": frame_budget_ms, "evidence_refs": ["evidence-causal_summary", "evidence-causal_top"]})
    late = sum(int(number(row.get("late_count"))) for row in frame_summary)
    frame_count = sum(int(number(row.get("count"))) for row in frame_summary)
    jank_rows = [row for row in frame_summary if str(row.get("jank_type")) not in {"None", "[NULL]", "NoneType"}]
    if late:
        findings.append({"id": "finding-frame-jank", "severity": "high", "conclusion": "录屏悬浮窗/Recording Display 存在实际帧未按时完成", "late_frames": late, "frame_count": frame_count, "ratio": late / frame_count if frame_count else None, "evidence_refs": ["evidence-frame_summary", "evidence-actual_frames"]})
    if jank_rows:
        findings.append({"id": "finding-jank-type", "severity": "high", "conclusion": "拖动窗口内出现明确的 SurfaceFlinger/显示链路 Jank 类型", "jank_types": jank_rows[:args.top_n], "evidence_refs": ["evidence-frame_summary"]})
    if not tracks:
        findings.append({"id": "finding-track-attribution-missing", "severity": "unknown", "conclusion": "不足以判定", "reason": "录屏悬浮窗 Slice 未能回链到 thread/process track。"})
    result = {
        "schema_version": "1.0", "status": "ready" if events else "insufficient_evidence",
        "meta": {"device": args.device_name, "trace_path": info.trace_path, "trace_time_unit": "ns", "window_start_ns": start_ns, "window_end_ns": end_ns, "thresholds_path": args.thresholds or str(Path(__file__).resolve().parents[2] / "configs" / "product_spec_and_standard.json")},
        "scenario": "drag_screen_recording_widget", "target_pattern": target,
        "thresholds": thresholds,
        "summary": {"motion_count": len(motion), "widget_event_count": sum(int(number(row.get("count"))) for row in summary), "frame_count": frame_count, "late_frame_count": late, "motion_window_start_ns": motion_start, "motion_window_end_ns": motion_end, "refresh_hz": refresh_hz, "frame_budget_ms": frame_budget_ms, "failure_count": len(failures)},
        "event_summary": summary, "motion_events_top": motion[:args.top_n], "frame_summary": frame_summary,
        "frames_top": sorted(frames, key=lambda row: number(row.get("dur")), reverse=True)[:args.top_n], "frame_summary_full": frame_summary_full,
        "target_tracks": tracks, "scheduling": scheduling, "causal_summary": causal_summary, "causal_overlap": causal_overlap, "causal_top": causal_top, "render_rate": render_rate, "findings": findings, "evidence": evidence,
        "failures": failures,
    }
    output = Path(args.output_dir); output.mkdir(parents=True, exist_ok=True); target_path = output / "recording-widget-drag-result.json"; dump_json(result, target_path); print(target_path); return 0 if events else 2


if __name__ == "__main__": raise SystemExit(main())
