#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(cd "$script_dir/.." && pwd)
default_source=$(cd "$repo_root/../.." && pwd)
source_root=${1:-$default_source}

if [[ ! -f "$source_root/agents/perf-agent/skills.json" || ! -d "$source_root/skills" ]]; then
  echo "Not a Perf workspace: $source_root" >&2
  exit 2
fi
if [[ "$source_root" == "$repo_root" ]]; then
  echo "Source and public repository must be different directories" >&2
  exit 2
fi

exclude=(
  --exclude '__pycache__/'
  --exclude '*.pyc'
  --exclude '*.pftrace'
  --exclude '*.ftrace'
  --exclude '*.perfetto'
  --exclude '*.perfetto-trace'
  --exclude '*.trace'
  --exclude '*.log'
  --exclude 'runs/'
  --exclude 'run_*/'
  --exclude 'logs/'
  --exclude '.tools/'
  --exclude '.venv/'
  --exclude '.bootstrap/'
  --exclude 'trace_service.json'
  --exclude 'standardized_analysis.json'
)

rsync -a "${exclude[@]}" "$source_root/agents/" "$repo_root/agents/"
rsync -a "${exclude[@]}" "$source_root/skills/" "$repo_root/skills/"
if [[ -f "$source_root/skill_spec.md" ]]; then
  rsync -a "$source_root/skill_spec.md" "$repo_root/docs/skill-spec.md"
fi

python3 "$repo_root/agents/perf-agent/scripts/validate_manifest.py"
python3 "$repo_root/scripts/validate_skills.py"
python3 "$repo_root/scripts/check_public_safety.py"
echo "Safe agent/skill synchronization completed. Review git diff before commit."
