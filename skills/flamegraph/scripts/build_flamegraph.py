#!/usr/bin/env python3
from __future__ import annotations

import argparse
import collections
import hashlib
import html
import re
import sys
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from skills._shared.jsonio import dump_json, load_json
from skills._shared.trace import ServiceInfo, TraceProcessorError, TraceService


ARTIFACT_NAMES = {
    "folded": "flamegraph.folded",
    "json": "flamegraph.json",
    "html": "flamegraph.html",
    "query": "flamegraph-query.sql",
}


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def build_query(args: argparse.Namespace) -> str:
    filters = ["1 = 1"]
    if args.pid is not None:
        filters.append(f"p.pid = {args.pid}")
    if args.tid is not None:
        filters.append(f"t.tid = {args.tid}")
    if args.process:
        name = sql_literal(args.process)
        filters.append(f"(p.name = {name} OR p.name LIKE {name} || ':%')")
    if args.start_time_ns is not None:
        filters.append(f"s.ts >= {args.start_time_ns}")
    if args.end_time_ns is not None:
        filters.append(f"s.ts < {args.end_time_ns}")
    if args.cpu_mode:
        filters.append(f"s.cpu_mode = {sql_literal(args.cpu_mode)}")

    where = "\n    AND ".join(filters)
    return f"""WITH RECURSIVE
frame_names AS (
  SELECT
    id,
    REPLACE(REPLACE(
      COALESCE(NULLIF(deobfuscated_name, ''), NULLIF(name, ''), '[unknown]'),
      ';', ':'), CHAR(10), ' ') AS frame_name
  FROM stack_profile_frame
),
callstacks(sample_callsite_id, parent_id, stack, stack_depth) AS (
  SELECT c.id, c.parent_id, f.frame_name, 1
  FROM stack_profile_callsite c
  JOIN frame_names f ON f.id = c.frame_id
  UNION ALL
  SELECT child.sample_callsite_id,
         parent.parent_id,
         parent_frame.frame_name || ';' || child.stack,
         child.stack_depth + 1
  FROM callstacks child
  JOIN stack_profile_callsite parent ON parent.id = child.parent_id
  JOIN frame_names parent_frame ON parent_frame.id = parent.frame_id
  WHERE child.stack_depth < {args.max_depth}
),
resolved AS (
  SELECT sample_callsite_id,
         CASE WHEN parent_id IS NULL THEN stack ELSE '[truncated];' || stack END AS stack
  FROM callstacks
  WHERE parent_id IS NULL OR stack_depth = {args.max_depth}
)
SELECT
  p.pid AS pid,
  COALESCE(p.name, '[unknown process]') AS process_name,
  t.tid AS tid,
  COALESCE(t.name, '[unknown thread]') AS thread_name,
  COALESCE(s.cpu_mode, '[unknown]') AS cpu_mode,
  r.stack AS stack,
  COUNT(*) AS sample_count,
  MIN(s.ts) AS first_ts_ns,
  MAX(s.ts) AS last_ts_ns,
  SUM(CASE WHEN s.unwind_error IS NULL OR s.unwind_error = '' THEN 0 ELSE 1 END) AS unwind_error_count
FROM perf_sample s
JOIN thread t USING (utid)
LEFT JOIN process p USING (upid)
LEFT JOIN resolved r ON r.sample_callsite_id = s.callsite_id
WHERE {where}
GROUP BY p.pid, p.name, t.tid, t.name, s.cpu_mode, r.stack
ORDER BY sample_count DESC
LIMIT {args.max_stacks}"""


def number(value: Any, default: int | None = None) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def clean_frame(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "[unknown]")).strip()
    return (text or "[unknown]").replace(";", ":")


def input_rows(path: str) -> list[dict[str, Any]]:
    value = load_json(path, [])
    if isinstance(value, dict):
        for key in ("samples", "rows", "events", "data"):
            if isinstance(value.get(key), list):
                value = value[key]
                break
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def row_matches(row: dict[str, Any], args: argparse.Namespace) -> bool:
    if args.pid is not None and number(row.get("pid")) != args.pid:
        return False
    if args.tid is not None and number(row.get("tid")) != args.tid:
        return False
    if args.process:
        process_name = str(row.get("process_name", row.get("process", "")))
        if process_name != args.process and not process_name.startswith(args.process + ":"):
            return False
    if args.cpu_mode and str(row.get("cpu_mode", "")) != args.cpu_mode:
        return False
    first_ts = number(row.get("first_ts_ns", row.get("ts")))
    last_ts = number(row.get("last_ts_ns", row.get("ts")))
    if args.start_time_ns is not None and last_ts is not None and last_ts < args.start_time_ns:
        return False
    if args.end_time_ns is not None and first_ts is not None and first_ts >= args.end_time_ns:
        return False
    return True


def normalized_rows(rows: Iterable[dict[str, Any]], args: argparse.Namespace) -> tuple[list[dict[str, Any]], int]:
    normalized: list[dict[str, Any]] = []
    unresolved = 0
    for row in rows:
        if not row_matches(row, args):
            continue
        raw_stack = row.get("stack", row.get("frames"))
        if isinstance(raw_stack, list):
            frames = [clean_frame(frame) for frame in raw_stack]
        elif isinstance(raw_stack, str):
            frames = [clean_frame(frame) for frame in raw_stack.split(";") if frame.strip()]
        else:
            frames = []
        weight = number(row.get("sample_count", row.get("samples", row.get("count", 1))), 0) or 0
        if not frames or weight <= 0:
            unresolved += max(weight, 1)
            continue
        if len(frames) > args.max_depth:
            frames = ["[truncated]"] + frames[-args.max_depth:]

        pid = number(row.get("pid"))
        tid = number(row.get("tid"))
        raw_process = row.get("process_name", row.get("process"))
        raw_thread = row.get("thread_name", row.get("thread"))
        process_name = clean_frame(raw_process) if raw_process else None
        thread_name = clean_frame(raw_thread) if raw_thread else None
        scoped: list[str] = []
        if process_name or pid is not None:
            scoped.append(f"{process_name or '[unknown process]'} [pid {pid if pid is not None else '?'}]")
        if thread_name or tid is not None:
            scoped.append(f"{thread_name or '[unknown thread]'} [tid {tid if tid is not None else '?'}]")
        scoped.extend(frames)
        normalized.append({
            "stack": scoped,
            "analysis_frames": frames,
            "samples": weight,
            "pid": pid,
            "tid": tid,
            "process_name": process_name,
            "thread_name": thread_name,
            "cpu_mode": row.get("cpu_mode"),
            "first_ts_ns": number(row.get("first_ts_ns", row.get("ts"))),
            "last_ts_ns": number(row.get("last_ts_ns", row.get("ts"))),
            "unwind_error_count": number(row.get("unwind_error_count"), 0) or 0,
        })
    return normalized, unresolved


def aggregate_stacks(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, ...], dict[str, Any]] = {}
    for row in rows:
        key = tuple(row["stack"])
        item = grouped.setdefault(key, {"stack": list(key), "analysis_frames": row["analysis_frames"], "samples": 0})
        item["samples"] += row["samples"]
    return sorted(grouped.values(), key=lambda item: (-item["samples"], item["stack"]))


def build_tree(stacks: Iterable[dict[str, Any]]) -> dict[str, Any]:
    root: dict[str, Any] = {"name": "all", "value": 0, "self": 0, "children": {}}
    for item in stacks:
        weight = item["samples"]
        root["value"] += weight
        node = root
        for frame in item["stack"]:
            child = node["children"].setdefault(frame, {"name": frame, "value": 0, "self": 0, "children": {}})
            child["value"] += weight
            node = child
        node["self"] += weight
    return root


def top_frames(stacks: Iterable[dict[str, Any]], total: int, limit: int = 30) -> list[dict[str, Any]]:
    inclusive: collections.Counter[str] = collections.Counter()
    self_samples: collections.Counter[str] = collections.Counter()
    for item in stacks:
        frames = item["analysis_frames"]
        weight = item["samples"]
        for frame in frames:
            inclusive[frame] += weight
        if frames:
            self_samples[frames[-1]] += weight
    names = sorted(inclusive, key=lambda name: (-self_samples[name], -inclusive[name], name))[:limit]
    return [{
        "frame": name,
        "self_samples": self_samples[name],
        "self_percent": round(self_samples[name] * 100 / total, 4) if total else 0,
        "inclusive_samples": inclusive[name],
        "inclusive_percent": round(inclusive[name] * 100 / total, 4) if total else 0,
    } for name in names]


def folded_text(stacks: Iterable[dict[str, Any]]) -> str:
    return "".join(f"{';'.join(item['stack'])} {item['samples']}\n" for item in stacks)


def node_depth(node: dict[str, Any]) -> int:
    return 1 + max((node_depth(child) for child in node["children"].values()), default=0)


def flame_color(name: str) -> str:
    digest = hashlib.sha1(name.encode("utf-8", errors="replace")).digest()
    hue = 8 + digest[0] * 48 / 255
    saturation = 70 + digest[1] * 18 / 255
    lightness = 52 + digest[2] * 16 / 255
    return f"hsl({hue:.1f} {saturation:.1f}% {lightness:.1f}%)"


def svg_frames(tree: dict[str, Any], width: float = 1200.0, frame_height: int = 24) -> tuple[str, int]:
    total = max(int(tree["value"]), 1)
    maximum_depth = max(node_depth(tree) - 1, 1)
    height = maximum_depth * frame_height
    parts: list[str] = []

    def visit(node: dict[str, Any], x: float, depth: int, available: float) -> None:
        cursor = x
        children = sorted(node["children"].values(), key=lambda child: (-child["value"], child["name"]))
        for child in children:
            child_width = available * child["value"] / max(node["value"], 1)
            y = height - (depth + 1) * frame_height
            name = str(child["name"])
            percent = child["value"] * 100 / total
            title = html.escape(f"{name} — {child['value']} samples ({percent:.3f}%)")
            label = html.escape(name)
            rect_width = max(child_width - 0.35, 0.15)
            parts.append(
                f'<g class="frame" data-name="{html.escape(name, quote=True)}" '
                f'data-x="{cursor:.4f}" data-width="{child_width:.4f}">'
                f'<title>{title}</title><rect x="{cursor:.4f}" y="{y}" width="{rect_width:.4f}" '
                f'height="{frame_height - 1}" fill="{flame_color(name)}"/>'
            )
            if child_width >= 28:
                max_chars = max(int(child_width / 7), 1)
                shown = label if len(name) <= max_chars else html.escape(name[:max(max_chars - 1, 1)] + "…")
                parts.append(f'<text x="{cursor + 3:.4f}" y="{y + 16}">{shown}</text>')
            parts.append("</g>")
            visit(child, cursor, depth + 1, child_width)
            cursor += child_width

    visit(tree, 0.0, 0, width)
    return "".join(parts), height


def render_html(title: str, tree: dict[str, Any] | None, summary: dict[str, Any]) -> str:
    safe_title = html.escape(title)
    if tree is None:
        reason = html.escape(str(summary.get("reason") or "缺少采样栈证据"))
        return f"<!doctype html><meta charset='utf-8'><title>{safe_title}</title><h1>{safe_title}</h1><p>insufficient_evidence：{reason}</p>"

    frames, graph_height = svg_frames(tree)
    total = int(tree["value"])
    view_height = max(graph_height, 24)
    return f"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{safe_title}</title>
<style>
body{{font:14px system-ui,sans-serif;margin:20px;color:#17202a;background:#fff}}
.toolbar{{display:flex;gap:8px;align-items:center;margin:12px 0}}
input{{min-width:260px;padding:7px}}button{{padding:7px 12px}}
svg{{width:100%;border:1px solid #ccd1d1;background:#fff}}
.frame{{cursor:pointer}}.frame:hover rect{{stroke:#111;stroke-width:1.2}}
.frame text{{font:12px ui-monospace,monospace;pointer-events:none;fill:#111}}
.frame.dim{{opacity:.18}}.frame.match rect{{stroke:#0057d9;stroke-width:2}}
.note{{color:#566573}}
</style>
<h1>{safe_title}</h1>
<p>{total} samples · click a frame to zoom · double-click the graph to reset</p>
<div class="toolbar"><input id="search" placeholder="Search frame (case-insensitive)"><button id="reset">Reset zoom/search</button></div>
<svg id="flame" viewBox="0 0 1200 {view_height}" preserveAspectRatio="none" height="{view_height}">{frames}</svg>
<p class="note">Sample percentages are relative presence, not exact CPU duration or causal proof.</p>
<script>
const svg=document.getElementById('flame'), frames=[...document.querySelectorAll('.frame')];
const home=`0 0 1200 {view_height}`;
frames.forEach(f=>f.addEventListener('click',e=>{{e.stopPropagation();svg.setAttribute('viewBox',`${{f.dataset.x}} 0 ${{f.dataset.width}} {view_height}`)}}));
svg.addEventListener('dblclick',()=>svg.setAttribute('viewBox',home));
document.getElementById('search').addEventListener('input',e=>{{const q=e.target.value.trim().toLowerCase();frames.forEach(f=>{{const hit=!q||f.dataset.name.toLowerCase().includes(q);f.classList.toggle('dim',!!q&&!hit);f.classList.toggle('match',!!q&&hit)}})}});
document.getElementById('reset').addEventListener('click',()=>{{svg.setAttribute('viewBox',home);const input=document.getElementById('search');input.value='';input.dispatchEvent(new Event('input'))}});
</script>"""


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Query sampled Perfetto stacks and build a self-contained flame graph")
    source = result.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", help="synthetic JSON containing samples/rows")
    source.add_argument("--url", help="Trace Processor query URL")
    result.add_argument("--output_dir", required=True)
    result.add_argument("--pid", type=int)
    result.add_argument("--tid", type=int)
    result.add_argument("--process")
    result.add_argument("--start_time_ns", type=int)
    result.add_argument("--end_time_ns", type=int)
    result.add_argument("--cpu_mode")
    result.add_argument("--max_stacks", type=int, default=5000)
    result.add_argument("--max_depth", type=int, default=128)
    result.add_argument("--title", default="Perf sampled CPU flame graph")
    return result


def validate_args(args: argparse.Namespace, argument_parser: argparse.ArgumentParser) -> None:
    if args.start_time_ns is not None and args.end_time_ns is not None and args.end_time_ns <= args.start_time_ns:
        argument_parser.error("--end_time_ns must be greater than --start_time_ns")
    if not 1 <= args.max_stacks <= 100000:
        argument_parser.error("--max_stacks must be between 1 and 100000")
    if not 1 <= args.max_depth <= 512:
        argument_parser.error("--max_depth must be between 1 and 512")


def main() -> int:
    argument_parser = parser()
    args = argument_parser.parse_args()
    validate_args(args, argument_parser)
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {key: (output_dir / name).resolve() for key, name in ARTIFACT_NAMES.items()}
    query = build_query(args)
    query_error: str | None = None

    if args.input:
        raw_rows = input_rows(args.input)
    else:
        paths["query"].write_text(query + "\n", encoding="utf-8")
        service = TraceService(ServiceInfo(0, 0, args.url.rsplit("/query", 1)[0], args.url, "", 0))
        try:
            raw_rows = service.query(query)
        except (TraceProcessorError, OSError, ValueError) as exc:
            raw_rows = []
            query_error = str(exc)

    rows, unresolved = normalized_rows(raw_rows, args)
    unresolved += sum(number(row.get("unwind_error_count"), 0) or 0 for row in rows)
    stacks = aggregate_stacks(rows)
    total = sum(item["samples"] for item in stacks)
    status = "ready" if total else "insufficient_evidence"
    if query_error:
        reason = "Trace Processor sampling-stack query failed: " + query_error
    elif not raw_rows:
        reason = "No perf_sample rows matched the selected process/thread/time window; the trace may not contain CPU stack sampling"
    elif not stacks:
        reason = "Samples were present but no positive-weight callsite resolved to a stack"
    else:
        reason = None

    top_stack_rows = [{
        "stack": item["stack"],
        "samples": item["samples"],
        "percent": round(item["samples"] * 100 / total, 4),
    } for item in stacks[:30]] if total else []
    timestamps = [value for row in rows for value in (row["first_ts_ns"], row["last_ts_ns"]) if value is not None]
    artifacts = {key: str(path) for key, path in paths.items() if key != "query" or args.url}
    result = {
        "schema_version": "1.0",
        "status": status,
        "reason": reason,
        "meta": {
            "source": str(Path(args.input).expanduser().resolve()) if args.input else args.url,
            "filters": {
                "pid": args.pid,
                "tid": args.tid,
                "process": args.process,
                "start_time_ns": args.start_time_ns,
                "end_time_ns": args.end_time_ns,
                "cpu_mode": args.cpu_mode,
            },
            "sample_count": total,
            "stack_count": len(stacks),
            "unresolved_or_unwind_error_samples": unresolved,
            "observed_first_ts_ns": min(timestamps) if timestamps else None,
            "observed_last_ts_ns": max(timestamps) if timestamps else None,
        },
        "top_stacks": top_stack_rows,
        "top_frames": top_frames(stacks, total) if total else [],
        "evidence": [{
            "id": "flamegraph.sampled-stacks",
            "type": "perfetto_perf_sample",
            "sample_count": total,
            "stack_count": len(stacks),
            "limits": "Sample ratios are not exact CPU duration or causal proof",
        }],
        "artifacts": artifacts,
    }

    tree = build_tree(stacks) if total else None
    paths["folded"].write_text(folded_text(stacks), encoding="utf-8")
    paths["html"].write_text(render_html(args.title, tree, result), encoding="utf-8")
    dump_json(result, paths["json"])
    print(paths["json"])
    if status == "insufficient_evidence":
        print("insufficient_evidence / 不足以判定: " + str(reason), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
