# Proposed plan: active-migration rule enforcement and consistency escape-hatch audit (ADR-023)

- **Status:** Proposed. Not accepted, not implemented, and not permission to modify code, instruction files, CI workflows, or repository settings.
- **Date:** 2026-12-23 (Europe/Madrid)
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Companion ADR:** [ADR-023](../adr/ADR-023-migration-boundary-rule-enforcement.md) (number pending reconciliation against `ADR-018..022`)
- **Decision authority (proposed role, unassigned):** repository maintainer. PR merge stays with the user.
- **Primary source:** Spotify Portal, *Our AI agents broke our rules 83% of the time. This is the reason why.* (10 Dec 2026): https://portal.spotify.com/blog/agents-broke-our-rules

## Scope boundary
- **In scope:** Auditing instruction templates for unguarded *"match surrounding code"* escape hatches; documenting a lightweight baseline-gated CI pattern; running a small synthetic pilot eval on one active deprecation pattern.
- **Out of scope:** Automated codebase-wide migrations, hiding files from agents at prompt time, changing existing test-change escalation (`ADR-015`) or skill-admission rules (`ADR-022`), introducing new ceremonies or auto-merge.
- **Unaudited assumption:** Current `AGENTS.md`/`CLAUDE.md` wording and active half-migrated modules in consumer repositories have **not** been audited in this draft.

## Bounded work packages

| WP | Deliverable | Depends on | Acceptance / evaluation evidence |
| --- | --- | --- | --- |
| **WP0 — Inventory** | One-page read-only inventory of (a) `agentic-harness` instruction templates containing consistency wording, and (b) up to 3 active migrations/deprecations in opt-in consumer repos (if any). | Human go-ahead | Table listing file path, exact phrase, pattern status, and whether a mechanical check already exists. |
| **WP1 — Instruction precedence diff (draft)** | Proposed wording edit replacing unguarded *"follow existing patterns"* phrases with explicit precedence: *"Active deprecation/migration rules override surrounding legacy code."* | WP0 | Diff reviewed by maintainer; no unrelated instruction edits; preserves existing governance (human merge, Linear record). |
| **WP2 — Baseline-gated CI pattern spec** | Minimal reusable template/example showing how to fail on *new* legacy pattern usages with a checked-in baseline and reviewer gate on baseline growth. | WP0 + chosen pilot pattern | Synthetic positive test (new legacy call blocked) and synthetic negative test (existing baselined call allowed; canonical call allowed). |
| **WP3 — Small pilot eval** | Replicate Spotify's check on one opted-in module/pattern (pre-fix vs. baseline-gated CI, <= 5–10 runs per side, prompt omits the migration name). Record pass rate, false-positive rate, and whether the agent tries to edit the baseline file. | WP1 + WP2 + human approval | Short results note with raw counts, token/spend comparison (empty cache verified), and explicit recommendation: adopt / narrow / drop. |

## Risks & rollback
- **Risk: Agent edits baseline snapshot to silence CI.** Mitigation: require explicit human diff check on baseline file changes (optional CODEOWNERS rule); include this exact case in WP3.
- **Risk: False-positive blocks hurt velocity.** Mitigation: run new checks in advisory (warn) mode first; promote to blocking only after human review confirms <10% false positives.
- **Risk: Extra rule bloat in `AGENTS.md`.** Mitigation: keep precedence statement to 1–2 lines; prefer linking to the enforcing check rather than duplicating prose lists.
- **Rollback:** All WPs are reversible doc/config PRs. Revert the CI check step or switch it back to non-blocking mode and restore the previous instruction template text; no runtime state or data migration is involved.

## Governance & verification notes
- Human merge authority and independent review remain unchanged.
- Any follow-up implementation tasks belong in Linear as the existing source of record; do not create parallel trackers.
