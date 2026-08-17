#!/usr/bin/env python3
"""Create a compact, evidence-preserving comparison for two widget-drag runs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def metric(result: dict[str, Any], kind: str, field: str) -> float | None:
    for row in result.get("event_summary", []):
        if row.get("kind") == kind:
            value = row.get(field)
            return float(value) if value is not None else None
    return None


def causal(result: dict[str, Any], kind: str, field: str) -> float | None:
    for row in result.get("causal_summary", []):
        if row.get("kind") == kind:
            value = row.get(field)
            return float(value) if value is not None else None
    return None


def ms(value: float | None) -> float | None:
    return round(value / 1_000_000, 3) if value is not None else None


def sample(result: dict[str, Any]) -> dict[str, Any]:
    summary = result.get("summary", {})
    start = summary.get("motion_window_start_ns")
    end = summary.get("motion_window_end_ns")
    frame_rows = result.get("frame_summary", [])
    full_rows = result.get("frame_summary_full", [])
    return {
        "device": result.get("meta", {}).get("device"),
        "trace_path": result.get("meta", {}).get("trace_path"),
        "drag_window_ms": round((end - start) / 1_000_000, 3) if start is not None and end is not None else None,
        "refresh_hz": summary.get("refresh_hz"),
        "frame_budget_ms": summary.get("frame_budget_ms"),
        "motion_count": summary.get("motion_count"),
        "input_consumer_avg_ms": ms(metric(result, "input_consumer", "avg_ns")),
        "input_consumer_max_ms": ms(metric(result, "input_consumer", "max_ns")),
        "on_touch_avg_ms": ms(metric(result, "on_touch", "avg_ns")),
        "on_touch_max_ms": ms(metric(result, "on_touch", "max_ns")),
        "vri_avg_ms": ms(metric(result, "vri", "avg_ns")),
        "vri_max_ms": ms(metric(result, "vri", "max_ns")),
        "draw_layers_avg_ms": ms(metric(result, "draw_layers_recording", "avg_ns")),
        "draw_layers_max_ms": ms(metric(result, "draw_layers_recording", "max_ns")),
        "present_recording_avg_ms": ms(metric(result, "present_recording", "avg_ns")),
        "present_recording_max_ms": ms(metric(result, "present_recording", "max_ns")),
        "wms_lock_max_ms": ms(causal(result, "monitor_contention", "max_ns")),
        "wms_lock_total_ms": ms(causal(result, "monitor_contention", "total_ns")),
        "wms_relayout_max_ms": ms(causal(result, "wms_relayout", "max_ns")),
        "wms_relayout_total_ms": ms(causal(result, "wms_relayout", "total_ns")),
        "drag_frame_count": summary.get("frame_count"),
        "drag_late_frame_count": summary.get("late_frame_count"),
        "full_frame_jank_rows": sum(1 for row in full_rows if str(row.get("jank_type")) not in {"None", "[NULL]", "NoneType"}),
        "full_late_frame_count": sum(int(row.get("late_count") or 0) for row in full_rows),
        "findings": result.get("findings", []),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", required=True)
    parser.add_argument("--competitor", required=True)
    parser.add_argument("--output_dir", default=".")
    args = parser.parse_args()
    test = sample(load(args.test))
    competitor = sample(load(args.competitor))
    comparison = {
        "schema_version": "1.0",
        "scenario": "drag_screen_recording_widget",
        "unit": {"trace_duration": "ns", "presentation_duration": "ms"},
        "samples": {"test_device": test, "competitor_device": competitor},
        "interpretation": [
            "两台设备的应用 View.onTouchListener、VRI、Recording Display draw 没有几十毫秒级长尾；竞品机 present 峰值约 10.453 ms，但拖动窗口内仍未出现 late frame；",
            "两台设备都能看到输入管线和 WindowManager relayout/锁竞争，测试机的峰值和持续量更高；",
            "拖动窗口内 Actual Frame Timeline 没有 late frame，不应把该窗口直接定性为 SurfaceFlinger 丢帧；完整 trace 中的其他窗口 Jank 需与拖动时间分开解释。",
            "输入目录只有两份 Perfetto trace，没有 Android logcat；因此不能从日志侧判定查杀、冻结或关联拉起。",
        ],
    }
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison_summary.json").write_text(json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# 录屏悬浮窗拖动对比摘要",
        "",
        "| 指标 | 测试机 | 竞品机 |",
        "|---|---:|---:|",
    ]
    labels = [
        ("drag_window_ms", "拖动窗口 (ms)"), ("motion_count", "MOVE 数"),
        ("input_consumer_avg_ms", "InputConsumer 平均 (ms)"), ("input_consumer_max_ms", "InputConsumer 最大 (ms)"),
        ("wms_lock_max_ms", "WMS 锁竞争最大 (ms)"), ("wms_lock_total_ms", "WMS 锁竞争累计 (ms)"),
        ("wms_relayout_max_ms", "WMS relayout 最大 (ms)"), ("wms_relayout_total_ms", "WMS relayout 累计 (ms)"),
        ("on_touch_max_ms", "View.onTouchListener 最大 (ms)"), ("vri_max_ms", "VRI 最大 (ms)"),
        ("draw_layers_max_ms", "Recording Display draw 最大 (ms)"), ("present_recording_max_ms", "Recording Display present 最大 (ms)"),
        ("drag_frame_count", "拖动窗口帧数"), ("drag_late_frame_count", "拖动窗口 late 帧"),
        ("full_frame_jank_rows", "完整 trace Jank 类型行数"), ("full_late_frame_count", "完整 trace late 帧"),
    ]
    for key, label in labels:
        lines.append(f"| {label} | {test.get(key)} | {competitor.get(key)} |")
    lines += ["", "## 结论", ""] + [f"- {item}" for item in comparison["interpretation"]] + [""]
    (out / "comparison_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(out / "comparison_summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
