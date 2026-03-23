# Engineering Skill DAG Design

## Context

This design composes existing skills into a semantic DAG and hierarchy of concerns.
The goal is to route work through consistent, high-signal workflows without creating
new runtime subagent types.

## Goals

- Reuse existing skills first, with explicit mandatory gates.
- Encode intent-based routing for bug, feature, incident, and ideation work.
- Add a proposal-only meta composer (`meta-skill-maker`) for identifying skill gaps.
- Keep the graph human-readable and machine-readable.

## Non-Goals

- No engine-level new subagent registration.
- No automatic skill file creation.
- No bypass of mandatory process gates.

## Hierarchy Of Concerns

### L0 Protocol

- `using-superpowers`

### L1 Governance

- `requirements-clarity`
- `brainstorming`
- `writing-clearly-and-concisely`
- `session-handoff`

### L2 Build Discipline

- `systematic-debugging`
- `test-driven-development`
- `verification-before-completion`
- `requesting-code-review`
- `receiving-code-review`

### L3 Planning And Execution

- `writing-plans`
- `executing-plans`
- `subagent-driven-development`
- `dispatching-parallel-agents`
- `using-git-worktrees`

### L4 Delivery And Closeout

- `commit-work`
- `finishing-a-development-branch`

### L5 Domain Or Tooling Skills

- `react-dev`, `mui`, `database-schema-designer`, `openapi-to-typescript`
- `qa-test-planner`, `mermaid-diagrams`, `c4-architecture`
- `codex`, `gemini`, `perplexity`, `dependency-updater`

### L6 Meta Orchestration

- `meta-skill-maker` (proposal-only)

## DAG Semantics

### Node Types

- `gate`: required entry/exit checks
- `core`: primary workflow nodes
- `optional`: context-specific helpers
- `terminal`: completion check nodes

### Edge Types

- `hard`: unconditional transition
- `conditional`: transition on detected signal
- `fallback`: safety transition before closing a task
- `escalation`: send back to clarification or planning when uncertainty rises

### Invariants

- All routes begin with `using-superpowers`.
- All routes pass through `verification-before-completion` before completion claims.
- Delivery routes pass through `commit-work` before branch closeout decisions.
- Lower levels cannot bypass higher-level mandatory gates.

## Intent Routers

### Bug Or Failure

`using-superpowers -> requirements-clarity -> systematic-debugging -> test-driven-development -> verification-before-completion -> commit-work`

### Feature Or Change

`using-superpowers -> brainstorming -> writing-plans -> (executing-plans | subagent-driven-development) -> test-driven-development -> requesting-code-review -> verification-before-completion -> commit-work -> finishing-a-development-branch`

### Incident And RCA

`using-superpowers -> requirements-clarity -> systematic-debugging -> writing-clearly-and-concisely -> qa-test-planner -> verification-before-completion -> commit-work`

### Ideation And Research

`using-superpowers -> brainstorming -> (perplexity | gemini | codex) -> writing-plans -> execution path -> verification-before-completion`

## Meta-Skill-Maker Contract (Proposal-Only)

### Inputs

- Intent and constraints (risk, speed, compliance, parallelism)
- Available skill inventory
- Current DAG manifest
- Recent failures/friction logs

### Outputs

- Recommended skill path with rationale
- Rejected alternatives with rationale
- Gap report
- New skill proposal packet(s), if gaps are confirmed

### Guardrails

- Existing skills first
- Mandatory gates cannot be skipped
- No automatic skill file creation
- Human approval required for any new skill proposal

### Gap Criteria

Open a proposal only when one or more conditions hold:

- No existing skill maps to the trigger and constraints.
- The same ad-hoc orchestration appears in at least three separate flows.
- A critical quality/reliability step has no enforceable node.
- DAG ambiguity/cycle cannot be resolved by edge rules.

## Artifacts

- `docs/skills/engineering-skill-dag.yaml` (machine-readable DAG)
- `docs/skills/engineering-skill-dag.md` (human-readable map)
- `docs/skills/meta-skill-maker-spec.md` (proposal-only meta composer spec)

## Acceptance Criteria

- Hierarchy and router paths are explicit and reviewable.
- Mandatory gates are represented as invariants.
- Graph supports semantic composition without creating new subagent types.
- Meta layer can propose new skills but cannot create them automatically.
