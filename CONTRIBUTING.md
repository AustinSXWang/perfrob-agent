# Contributing

1. Create a focused branch from `main`.
2. Change shared analysis behavior under `skills/`; keep platform-specific setup
   under `platforms/<os>/`.
3. Keep skill folder names, `SKILL.md` frontmatter, `agents/openai.yaml`, and
   `agents/perf-agent/skills.json` synchronized.
4. Use synthetic fixtures only. Never sanitize a real customer trace and assume
   it is safe enough to publish.
5. Run:

   ```bash
   python3 scripts/validate_skills.py
   python3 agents/perf-agent/scripts/validate_manifest.py
   python3 scripts/check_public_safety.py
   python3 -m unittest discover -s tests
   ```

6. In the pull request, describe evidence, compatibility impact, and any
   remaining `insufficient_evidence` condition.
