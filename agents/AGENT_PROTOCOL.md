# Perf Agent Protocol

This is the project-level contract for all agents under `agents/`.

## 1. Identity and registration

- Every agent has a stable lowercase kebab-case ID, for example
  `perf-agent`.
- The ID is the only routable name. Display names may be changed without
  changing the ID.
- Each agent directory must contain `AGENT.md`, `agent.json`, and a skill
  registry (`skills.json` or an equivalent manifest).
- New agents must be added to `agents/registry.json` before they are called.

## 2. Invocation

Agents call one another only with an explicit `@` mention:

```text
@perf-agent

Context: analyze the supplied Perfetto trace.
Input: /path/to/trace.pftrace
Window: 1230000us-2450000us
Expected output: standardized_analysis.json and a concise root-cause summary.
```

Rules:

- Use the exact registered ID, including hyphens.
- Put the `@agent-id` at the start of the delegation message.
- Include enough context for the target agent to work without hidden state:
  input paths, scope/window, constraints, and expected artifacts.
- Do not invoke another agent by importing its Python modules, calling its
  internal scripts as a substitute for `@`, or relying on an unregistered name.
- A response may mention the caller with `@caller-id` when a follow-up is
  required, but the result must also be returned in the normal response.

## 3. Handoff and response contract

The invoking agent remains responsible for the user-facing conclusion. The
called agent returns:

```yaml
status: completed | insufficient_evidence | failed
agent: <registered-agent-id>
request_id: <caller-provided-id>
artifacts:
  - path: /absolute/path/to/artifact
    type: standardized_analysis.json
summary: concise result or failure explanation
evidence_refs: []
next_agent: null
```

- `insufficient_evidence` is a valid result and must include the missing
  evidence; it must not be converted into a normal/healthy conclusion.
- Artifacts use absolute paths and remain in a task-scoped output directory.
- The caller must preserve the called agent's artifacts and evidence links when
  composing a final report.

## 4. Safety and orchestration

- Pass a `request_id` through every hop and keep a visited-agent list.
- Do not call an agent already in the visited list; this prevents recursive
  loops. Maximum delegation depth is 3 unless the user explicitly requests a
  deeper workflow.
- One agent owns each artifact path. Concurrent agents use separate task or
  sample directories and merge only through the owning orchestrator.
- Agents may call multiple independent agents in parallel, but must bound
  concurrency and report partial failures.
- If no registered agent matches the task, the current agent reports the gap
  instead of guessing an ID.

## 5. Current registry

See [registry.json](registry.json) for the authoritative list and each agent's
manifest path.
