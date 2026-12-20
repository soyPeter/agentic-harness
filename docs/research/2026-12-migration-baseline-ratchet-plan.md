# Plan: Migration baseline ratchet and bounded stop-hook pilot (ADR-020)

## Objective
Validate whether an opt-in, diff-scoped migration baseline ratchet (plus an optional bounded `Stop` hook) reduces deprecated-pattern reintroduction by coding agents without excessive retry cost or false positives.

## Bounded work packages

### WP0, Scope & baseline rule selection (No runtime changes)
- **Deliverable:** Select 1–2 real active migration rules in a brownfield repo (e.g., forbidden legacy import/API on added lines) and define expected false-positive exclusions.
- **Dependencies:** Maintainer approval of Gate 0.
- **Acceptance evidence:** Written rule spec + 5 historical or fixture diffs (positive and negative cases).

### WP1, Read-only shadow diff check
- **Deliverable:** Small, read-only diff-scanner check (invocable locally or in CI) that reports newly introduced deprecated patterns on added lines only, never blocking merge.
- **Dependencies:** WP0.
- **Acceptance evidence:** Shadow run over >=10 agent tasks recording (a) violation rate, (b) false-positive rate (<10% target), and (c) execution time (<10s target).

### WP2, Optional bounded Stop-hook template & A/B cost check
- **Deliverable:** Opt-in hook template (`exit 2` on failure, stderr diagnostics, skip if no code changed, max 3 retries, <60s timeout) tested on a small before/after task set.
- **Dependencies:** WP1 passing Gate 1.
- **Acceptance evidence:** Measured violation reduction (>=70%), median token delta (<=+15%), and verified clean escalation when the 3-retry cap is reached (stress case).

## Risks and rollback
- **Risk, Token burn / infinite retry loops:** Mitigated by hard 3-retry cap, <60s timeout, and diff-only scope.
- **Risk, Brittle regex false positives:** Mitigated by shadow-only WP1 and preferring native linters (e.g., Detekt/ESLint/Ruff) over regex where available.
- **Rollback:** Because both the diff check and Stop hook are strictly opt-in project config entries, rollback is removing the config entry or hook stanza with zero impact on existing harness gates.
