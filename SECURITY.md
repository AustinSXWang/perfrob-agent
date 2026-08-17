# Security and data handling

## Reporting a vulnerability

Use GitHub's private security-advisory flow. Do not open a public issue that
contains a trace, log excerpt, device identifier, internal package URL, token,
or customer information.

## Data that must never be committed

- Real Perfetto, ftrace, systrace, heap, tombstone, or profiling captures.
- Real logcat files or copied analysis excerpts.
- `runs/`, reports, `standardized_analysis.json`, Trace Processor state, or
  service logs.
- Local absolute paths, usernames, hostnames, device serials, application data,
  internal repository URLs, authenticated package indexes, or credentials.
- `.venv`, `.bootstrap`, `.tools`, downloaded binaries, and environment state.

Only deliberately authored synthetic fixtures using placeholder identities such
as `com.example.app` are acceptable. Run `python scripts/check_public_safety.py`
before publishing. If the scanner reports a possible leak, treat it as a block
until a human confirms the file is synthetic and safe.
