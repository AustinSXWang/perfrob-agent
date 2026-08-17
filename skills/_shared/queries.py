from __future__ import annotations

import json


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def thread_state(pid: int, tid: int | None, start_us: int, end_us: int) -> str:
    where = f"utid IN (SELECT utid FROM thread WHERE tid = {tid})" if tid else f"utid IN (SELECT utid FROM thread WHERE upid IN (SELECT upid FROM process WHERE pid = {pid}))"
    return f"SELECT ts, dur, state, cpu FROM thread_state WHERE {where} AND ts < {end_us} AND ts + dur > {start_us} ORDER BY ts LIMIT 100000"


def slices(name: str | None = None, process: str | None = None, start_us: int | None = None, end_us: int | None = None) -> str:
    clauses = []
    if name: clauses.append(f"name = {_quote(name)}")
    if process: clauses.append(f"process_name = {_quote(process)}")
    if start_us is not None: clauses.append(f"ts < {end_us or start_us} AND ts + dur > {start_us}")
    return "SELECT ts, dur, name, category, track_id FROM slice" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY ts LIMIT 100000"


def counter(name: str, start_us: int | None = None, end_us: int | None = None) -> str:
    clauses = [f"name = {_quote(name)}"]
    if start_us is not None: clauses.append(f"ts >= {start_us}")
    if end_us is not None: clauses.append(f"ts <= {end_us}")
    return "SELECT ts, value, name FROM counter WHERE " + " AND ".join(clauses) + " ORDER BY ts LIMIT 100000"


def to_sql_literal(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)
