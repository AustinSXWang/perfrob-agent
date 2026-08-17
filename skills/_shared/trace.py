from __future__ import annotations

import csv
import io
import json
import os
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .jsonio import dump_json, load_json


@dataclass
class ServiceInfo:
    pid: int
    port: int
    service_url: str
    query_url: str
    trace_path: str
    started_at: float


class TraceProcessorError(RuntimeError):
    pass


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def resolve_trace_processor(binary: str = "trace_processor") -> str:
    """Resolve an explicitly supplied binary, project-local tool, or PATH tool."""
    if binary and binary != "trace_processor":
        return binary
    root = Path(__file__).resolve().parents[2]
    candidates = [
        os.environ.get("PERF_TRACE_PROCESSOR"),
        str(root / ".tools" / "trace_processor"),
        str(root / ".tools" / "trace_processor.exe"),
        str(root / ".tools" / "trace_processor_shell"),
        str(root / ".tools" / "trace_processor_shell.exe"),
        shutil.which("trace_processor"),
        shutil.which("trace_processor_shell"),
    ]
    return next((candidate for candidate in candidates if candidate and Path(candidate).exists()), "trace_processor")


def _post_query(url: str, sql: str, timeout: float) -> list[dict[str, Any]]:
    payload = json.dumps({"query": sql}).encode()
    request = urllib.request.Request(url, payload, {"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    if isinstance(body, dict) and "rows" in body:
        raw_rows = list(body["rows"])
        columns = body.get("columns") or []
        if columns and raw_rows and isinstance(raw_rows[0], (list, tuple)):
            return [dict(zip(columns, row)) for row in raw_rows]
        return raw_rows
    if isinstance(body, list):
        return body
    return []


class TraceService:
    """Small HTTP client and lifecycle manager; works with a real processor or a fixture URL."""

    def __init__(self, info: ServiceInfo | None = None, timeout: float = 10.0):
        self.info, self.timeout = info, timeout

    @property
    def query_url(self) -> str:
        if not self.info:
            raise TraceProcessorError("trace processor service is not initialized")
        return self.info.query_url

    def query(self, sql: str, retries: int = 2) -> list[dict[str, Any]]:
        last: Exception | None = None
        for attempt in range(retries + 1):
            try:
                return _post_query(self.query_url, sql, self.timeout)
            except (OSError, ValueError, urllib.error.URLError) as exc:
                last = exc
                try:
                    return self._query_perfetto_http(sql)
                except Exception as proto_exc:
                    last = proto_exc
                # Perfetto v57's classic HTTP endpoint returns protobuf while
                # older releases return JSON. For a local service, retain a
                # portable CLI fallback so callers do not need protobuf wheels.
                if self.info and self.info.trace_path:
                    try:
                        return self._query_local(sql)
                    except Exception as local_exc:
                        last = local_exc
                if attempt < retries:
                    time.sleep(0.1 * (attempt + 1))
        raise TraceProcessorError(f"query failed after {retries + 1} attempts: {last}")

    def _query_perfetto_http(self, sql: str) -> list[dict[str, Any]]:
        """Use the official Perfetto Python binding for protobuf RPC responses."""
        from perfetto.trace_processor import TraceProcessor
        address = self.info.service_url if self.info else self.query_url.rsplit("/query", 1)[0]
        processor = TraceProcessor(addr=address)
        try:
            result = processor.query(sql)
            return [dict(row.__dict__) for row in result]
        finally:
            processor.close()

    def _query_local(self, sql: str) -> list[dict[str, Any]]:
        binary = resolve_trace_processor()
        if not Path(self.info.trace_path).exists():
            raise TraceProcessorError(f"trace path is unavailable for local fallback: {self.info.trace_path}")
        process = subprocess.run([binary, "query", self.info.trace_path, sql], capture_output=True, text=True, timeout=self.timeout)
        if process.returncode:
            raise TraceProcessorError(process.stderr.strip() or "local trace query failed")
        rows = list(csv.reader(io.StringIO(process.stdout)))
        if not rows: return []
        headers = rows[0]
        return [dict(zip(headers, row)) for row in rows[1:]]


def init_service(trace_path: str, output_dir: str, port: int | None = None, binary: str = "trace_processor") -> ServiceInfo:
    path = Path(trace_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"trace file does not exist: {path}")
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    chosen = port or free_port()
    binary = resolve_trace_processor(binary)
    # Use the current RPC server subcommand. It keeps the trace session alive
    # during long analyses and speaks the protobuf HTTP API used by the pinned
    # Python binding.
    command = [binary, "server", "http", "--port", str(chosen), str(path)]
    log_path = out / "trace_processor.log"
    try:
        # Detach on POSIX so the service survives the short-lived launcher
        # command. Keep output in a task file: a PIPE whose parent exits can
        # deliver SIGPIPE to a long-running Trace Processor.
        log_stream = log_path.open("a", encoding="utf-8")
        process = subprocess.Popen(command, stdout=log_stream, stderr=subprocess.STDOUT, text=True, start_new_session=(os.name != "nt"))
        log_stream.close()
    except OSError as exc:
        raise TraceProcessorError(f"unable to start {binary!r}; run skills/trace-start/scripts/prepare_trace_processor.py or pass --url: {exc}") from exc
    url = f"http://127.0.0.1:{chosen}"
    info = ServiceInfo(process.pid, chosen, url, f"{url}/query", str(path), time.time())
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            TraceService(info, timeout=1.0).query("select 1 as ready", retries=0)
            dump_json(asdict(info), out / "trace_service.json")
            return info
        except Exception:
            if process.poll() is not None:
                message = log_path.read_text(encoding="utf-8", errors="replace")[-4000:] if log_path.exists() else ""
                raise TraceProcessorError(f"trace processor exited during startup: {message}")
            time.sleep(0.2)
    process.terminate(); process.wait(timeout=2)
    raise TimeoutError("trace processor did not become ready within 15 seconds")


def load_service(output_dir: str) -> ServiceInfo | None:
    value = load_json(Path(output_dir) / "trace_service.json")
    return ServiceInfo(**value) if isinstance(value, dict) and value.get("pid") is not None else None


def cleanup_service(output_dir: str) -> dict[str, Any]:
    target = Path(output_dir) / "trace_service.json"
    info = load_service(output_dir)
    terminated = False
    # pid=0 denotes an externally managed service supplied with --url; never
    # signal it (os.kill(0, ...) would target the current process group).
    if info and info.pid > 1:
        try:
            os.kill(info.pid, 15); terminated = True
            for _ in range(20):
                try: os.kill(info.pid, 0)
                except OSError: break
                time.sleep(0.05)
        except OSError:
            if os.name == "nt":
                # Windows may reject POSIX signal semantics; terminate only
                # the recorded Trace Processor PID and its child tree.
                subprocess.run(["taskkill", "/PID", str(info.pid), "/T", "/F"], capture_output=True, text=True)
                terminated = True
    if target.exists(): target.unlink()
    return {"status": "cleaned", "pid": info.pid if info else None, "terminated": terminated}
