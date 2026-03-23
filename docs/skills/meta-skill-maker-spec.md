# Meta Skill Maker Spec (Proposal-Only)

## Purpose

`meta-skill-maker` is a semantic DAG composer for skills. It selects the smallest
valid path for an intent and proposes new skills only when existing coverage is
insufficient.

## Operating Mode

- Mode: `proposal-only`
- Default behavior: compose from existing skills
- Prohibited behavior: auto-create skill files

## Inputs

- `intent`: bug, feature, incident, ideation, other
- `constraints`: risk, speed, compliance, parallelism, context size
- `inventory`: current available skills
- `dag_manifest`: `docs/skills/engineering-skill-dag.yaml`
- `history`: recent runs, failure patterns, friction notes

## Outputs

- `recommended_path`: ordered skill nodes and edge reasons
- `alternatives`: viable paths and rejection rationale
- `gap_report`: missing node/edge/invariant coverage
- `proposal_packets`: zero or more structured proposals

## Mandatory Guardrails

- Start paths at `using-superpowers`.
- End with `verification-before-completion` before completion claims.
- Escalate ambiguity to `requirements-clarity`.
- Never bypass mandatory gates from hierarchy levels L0-L2.
- Never create skills automatically.

## Gap Detection Policy

Open proposal packets only when one or more conditions are true:

1. No existing skill matches trigger and constraints.
2. Ad-hoc composition repeats in at least three distinct flows.
3. Critical quality/reliability/security step has no enforceable node.
4. Persistent DAG ambiguity or cycle cannot be solved by edge rules.

## Proposal Packet Schema

```yaml
proposal_id: string
status: draft|validated|active|rejected
skill_name: string
description: "Use when ..."
parent_level: L1|L2|L3|L4|L5
trigger_signals:
  - string
why_existing_insufficient:
  - string
proposed_edges:
  incoming:
    - from: string
      kind: hard|conditional|fallback|escalation
      when: string
  outgoing:
    - to: string
      kind: hard|conditional|fallback|escalation
      when: string
validation_plan:
  baseline_fail_scenarios:
    - string
  expected_pass_scenarios:
    - string
owner_approval_required: true
```

## Decision Procedure

1. Load DAG manifest and classify request intent.
2. Select minimum valid path that satisfies mandatory gates.
3. Evaluate alternatives and constraints.
4. Run gap checks.
5. If no gap, return path only.
6. If gap exists, return path plus proposal packet(s).
7. Wait for explicit approval before any skill-authoring action.

## Relationship To Skill Authoring

When a proposal is approved, transition to `writing-skills` workflow for test-first
skill authoring and validation. `meta-skill-maker` itself remains orchestration-only.
