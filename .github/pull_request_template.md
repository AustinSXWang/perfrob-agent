## Change

Describe the agent, skill, or platform behavior changed.

## Evidence and validation

- [ ] `python scripts/validate_skills.py`
- [ ] `python agents/perf-agent/scripts/validate_manifest.py`
- [ ] `python scripts/check_public_safety.py`
- [ ] Tests use synthetic data only

## Data-safety confirmation

- [ ] No real trace, logcat, report, device identifier, local path, internal URL, or credential is included
- [ ] Missing evidence remains explicitly marked `insufficient_evidence`
