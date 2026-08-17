#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(cd "$script_dir/../.." && pwd)
python_bin=${PYTHON:-python3}

"$python_bin" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else "Python 3.10+ is required")'
"$python_bin" -m venv "$repo_root/.venv"
venv_python="$repo_root/.venv/bin/python"
"$venv_python" -m pip install --upgrade pip
"$venv_python" -m pip install "perfetto==0.57.2" "protobuf==7.35.1"
"$venv_python" "$repo_root/skills/trace-start/scripts/prepare_trace_processor.py" --output "$repo_root/.tools/trace_processor"
"$venv_python" -c 'import perfetto, google.protobuf; print("Perf macOS environment ready")'
