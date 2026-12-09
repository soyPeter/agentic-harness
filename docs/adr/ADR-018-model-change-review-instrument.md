# ADR-018: Pick the instrument for the model-change instruction review

## Status
Proposed

## Date
2026-12-09

## Context
[ADR-012](ADR-012-model-change-instruction-review.md) (Proposed, option C recorded by Pedro on 10 November 2026)
reviews carried-over instructions when an agent model changes. Its WP3 plans a small standard-library lint that lists
absolute rules without a stated reason and drift between the Claude and OpenCode role files. That lint is not built.

On 4 December 2026 Anthropic added `harness-audit` and `prompt-audit` to the public `claude-api` skill
(`anthropics/skills`, commit `c82f95bc`, Apache-2.0). On 8 December 2026 the blog post
"Unhobbling agent harnesses" described them. Both are read-only: each produces an audit report and a proposed diff,
and applies nothing unless asked. They cover far more than ADR-012's WP3: pressure language, scaffolds, fixed
process, narrow tools, sub-agent splits, review stages, undersized or hidden budgets, missing time signals,
cache breakers and a keep list that protects permission gates, safety reviewers and exact scripts. Their cost numbers
come from a toy support-desk benchmark with problems the authors planted, so they motivate a test and set no
threshold.

The [plan](../research/2026-12-anthropic-harness-audit-instrument-plan.md) reads the harness at `origin/main`
`705a678` against that checklist. Findings: no booster language, no reasoning scaffolds, no generic verification
rituals. Fixed process, fixed role agents, forced delegation through the orchestrator scope and a skill gate before
edits are present by design. Effort is `high` on 8 of 10 role agents (the deliverer is `medium`, the scribe runs on `haiku`), the run and task cost caps are not shown to
the model, and no role is told the date or elapsed time. None of these has a recorded failure, so ADR-009 does not
justify changing them. They are inputs for ADR-012's WP1 measurement.

## Decision
Pending. The maintainer chooses one option below. Recommended: **B**.

## Options
- **A. Keep ADR-012 WP3 as written.** Build the small custom lint. Vendor-neutral, works for the Codex and OpenCode
  role files, and checks the Claude and OpenCode drift. It checks two things and misses harness-level patterns such
  as hidden budgets, forced delegation and review stages.
- **B. Use Anthropic's two audits as the review instrument, and cut WP3 to the drift check.** The maintainer runs
  `/claude-api prompt-audit` over `payload/owned` and `/claude-api harness-audit` over the engine in Claude Code, when
  a model change is proposed, and keeps the reports with the WP1 results. Nothing is vendored. Only the Claude
  routes are covered, so OpenCode and Codex role text is reviewed through the checklist (WP2) and the drift check.
  The audits read the working copy only. They propose, a person decides each edit, and ADR-012's guardrails hold.
- **C. B, plus a pinned copy of the skill in the repository.** Reproducible, and works offline. It adds about 3 MB (the whole `claude-api` folder)
  of vendor text that goes stale at each model release, and it conflicts with the harness being vendor-neutral.
- **D. Apply the audit's suggestions now** (drop the skill gate, loosen the orchestrator scope, show the cost cap).
  Rejected here: it changes gates without measurement, against ADR-009 and ADR-012.

## Consequences
- Under B or C, ADR-012's WP3 shrinks and WP1 gains a fixed list of harness settings to measure: effort per role,
  cost per task for the judge and three reviewers, the shown versus hidden run limits, and the value of a clock.
- The audit is advice from the vendor of one of the models the harness runs on. Its keep list protects the harness's
  permission and safety gates, and the plan records where the harness meets it.
- Whatever the choice, human merge, spec approval, independent judgment, risk escalation and secrets controls stay.
  No removal of a gate follows from a report without a before and after run.
- The plan's addendum of 2026-12-09 adds one more proposal for ADR-012's WP1 and WP4: record the model and instruction version on run events, keep transcripts for the length of the baseline, and fill the WP1 counts in a written scoring sheet. It leaves the choice of method (E, F or G) and of transcript retention (R1, R2 or R3) to Pedro.
- Roll back by reverting the documents. No runtime state is involved.
