# Engineering Skill DAG

This document is the human-readable view of `docs/skills/engineering-skill-dag.yaml`.

## Hierarchy

| Level | Concern | Skills |
|---|---|---|
| L0 | Protocol | `using-superpowers` |
| L1 | Governance | `requirements-clarity`, `brainstorming`, `writing-clearly-and-concisely`, `session-handoff` |
| L2 | Build discipline | `systematic-debugging`, `test-driven-development`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review` |
| L3 | Planning/execution | `writing-plans`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `using-git-worktrees` |
| L4 | Delivery/closeout | `commit-work`, `finishing-a-development-branch` |
| L5 | Domain/tooling | `react-dev`, `mui`, `database-schema-designer`, `openapi-to-typescript`, `qa-test-planner`, `mermaid-diagrams`, `c4-architecture`, `codex`, `gemini`, `perplexity`, `dependency-updater` |
| L6 | Meta orchestration | `meta-skill-maker` (proposal-only) |

## Composition Rules

- Always start with `using-superpowers`.
- Always run `verification-before-completion` before completion claims.
- Use `requirements-clarity` as the escalation target for ambiguity.
- Allow `dispatching-parallel-agents` only after independence checks.
- Keep domain/tooling skills as context adapters, not process bypasses.

## Intent Routers

### Bug/failure

`using-superpowers -> requirements-clarity -> systematic-debugging -> test-driven-development -> verification-before-completion -> commit-work`

### Feature/change

`using-superpowers -> brainstorming -> writing-plans -> (executing-plans | subagent-driven-development) -> test-driven-development -> requesting-code-review -> verification-before-completion -> commit-work -> finishing-a-development-branch`

### Incident/RCA

`using-superpowers -> requirements-clarity -> systematic-debugging -> writing-clearly-and-concisely -> qa-test-planner -> verification-before-completion -> commit-work`

### Ideation/research

`using-superpowers -> brainstorming -> (perplexity | gemini | codex) -> writing-plans -> execution path -> verification-before-completion`

## Graph View

```mermaid
flowchart TD
    A[using-superpowers] --> B[requirements-clarity]
    B --> C{Intent}

    C -->|bug| D[systematic-debugging]
    D --> E[test-driven-development]

    C -->|feature/ideation| F[brainstorming]
    F --> G[writing-plans]
    G --> H[executing-plans]
    G --> I[subagent-driven-development]
    I --> J[dispatching-parallel-agents]
    H --> E
    I --> E

    D --> K[writing-clearly-and-concisely]
    K --> L[qa-test-planner]
    L --> M[verification-before-completion]

    E --> N[requesting-code-review]
    N --> M
    E --> M

    M --> O[commit-work]
    O --> P[finishing-a-development-branch]

    Q[meta-skill-maker proposal-only] -.selects path.-> C
    Q -.proposes gaps.-> R[writing-skills workflow]
```

## Meta Layer

`meta-skill-maker` does not create skills automatically. It composes existing
paths and emits proposal packets when a real graph gap is detected.
