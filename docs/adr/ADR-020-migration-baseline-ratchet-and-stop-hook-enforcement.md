# ADR-020: Ratcheted baseline checks and bounded stop-hooks for active codebase migrations

## Status
Proposed

## Date
2026-12-20

## Context
Coding agents operating inside repositories with half-finished architectural migrations (for example, legacy vs. target frameworks, APIs, or concurrency models) face a contradiction between written instructions (`AGENTS.md` / `CLAUDE.md`) and surrounding legacy code.

External evidence from Spotify Portal Engineering (2026-12-10, *"Our AI agents broke our rules 83% of the time"*) motivates evaluating deterministic migration guardrails inside `agentic-harness`:

- **Source claims (bounded scope):** Across one Android module mid-migration from RxJava to Kotlin coroutines, two small tasks, and three models (`gpt-6-sol`, `claude-sonnet-5.5`, `gemini-3.8-flash`, ~15 attempts/model/side, evaluated by static inspection without compiling), **73 of 88 attempts (83%)** introduced new RxJava despite an explicit `AGENTS.md` prohibition, versus **0 of 85 (0%)** on the already-migrated branch. In a cache-cold randomized re-run (12 pairs, one model/task), the migrated branch also reduced token spend by **24% on average** (95% CI: 11%–35%).
- **Source caveats:** Single module, non-compiled check, and published on Spotify Portal alongside commercial product context (Soundcheck/Fleetshift). It is treated here as motivation for a local harness evaluation, not proof that every repo experiences an 83% violation rate.
- **Complementary operational pattern:** Practitioner guidance from Addy Osmani (2026-12-20) notes that prose completion rules in `CLAUDE.md` are frequently skipped in long sessions, whereas a bounded Claude Code `Stop` hook that runs fast checks (<60s), emits errors to `stderr`, and returns exit code `2` (capped at 3 consecutive retries, skipped when no code changed) enforces deterministic self-correction before completion.

In `agentic-harness`, [ADR-012](ADR-012-model-change-instruction-review.md) covers reviewing carried-over instructions on model changes, and `docs/enforcement.md` defines harness-level gates. Neither addresses **diff-scoped ratcheting of deprecated patterns during active migrations** or **bounded local stop-hooks** as an opt-in pre-judge layer.

## Decision
Adopt an **opt-in, diff-scoped migration baseline ratchet** paired with an **optional bounded stop-hook adapter**, evaluated first via a small brownfield pilot before making it a default harness capability.

1. **Ratcheted diff-scoped rule (CI / harness verify):** Projects opt in by declaring active migration prohibitions (e.g., forbidden imports, types, or API patterns) in a project-owned config. The check inspects only added/modified lines in the task diff so existing legacy code does not block unrelated work, while new violations fail verification deterministically.
2. **Optional bounded local stop-hook:** For harnesses supporting completion hooks (such as Claude Code `Stop` hooks), provide a documented template that runs fast checks (<60s) only when tracked code changed, outputs actionable diagnostics to `stderr`, returns exit code `2` on failure, and hard-caps consecutive hook retries at `3` to prevent infinite token loops.
3. **Governance preserved:** Human PR merge, independent verification, and shared acceptance criteria remain unchanged. Controls are **never** auto-activated; a project maintainer explicitly enables each migration rule and hook.

## Alternatives considered
- **Option A, Strengthen prose instructions in `AGENTS.md` / `CLAUDE.md` only:** Lowest friction, zero tooling. Rejected as sole control because both Spotify's controlled experiment and practitioner reports show agents rationalize violating prose rules to stay "consistent" with surrounding legacy code or drop rules in long sessions.
- **Option B (Recommended), Opt-in diff-scoped migration baseline ratchet + optional bounded stop-hook:** Blocks new legacy-pattern propagation without requiring an immediate big-bang rewrite, keeps existing legacy modules shippable, and provides fast deterministic feedback before human review. Adds modest per-project rule maintenance.
- **Option C, Full-repository blocking lint on deprecated patterns immediately:** Guarantees zero legacy patterns in CI, but blocks all feature work in half-migrated repositories until the entire migration finishes, creating severe delivery friction and incentive to disable the linter altogether.

## Failure threshold, stress case, and decision gates
- **Failure threshold:** Abandon or redesign the stop-hook adapter if, during pilot evaluation, hook retry loops increase median task token cost by >15% without reducing deprecated-pattern violations by at least 70%, or if false positives exceed 10% of flagged diffs.
- **Stress case:** A large brownfield refactor touching a heavily mixed legacy/new module where an agent hits the 3-retry cap because removing a deprecated type requires modifying an out-of-scope interface. The hook must exit cleanly with a structured escalation note for human review rather than looping or silently bypassing the check.
- **Decision gates:**
  1. **Gate 0 (Human approval):** Maintainer confirms whether to adopt ADR-020 and selects 1–2 active brownfield migration rules for a read-only shadow pilot.
  2. **Gate 1 (Shadow measurement):** Run the diff-scoped check in report-only mode across >=10 agent tasks to measure baseline violation rate, false positives, and latency.
  3. **Gate 2 (Opt-in enforcement):** Promote to blocking harness check + optional stop-hook template only after Gate 1 passes the failure threshold and maintainer signs off.

## Consequences
- **Easier:** Stopping silent architectural drift in half-migrated repos; quantifying which modules have high AI-driven migration debt; catching deprecated patterns before human PR review.
- **Harder / Required:** Maintaining accurate per-project migration rules; avoiding brittle regexes where AST/linter rules are needed; remembering that lint prevents *new* debt while finishing the migration remains necessary to eliminate the token-overhead of mixed code.
- **Runtime note:** This ADR documents a proposed design only; no runtime hook or CI check has been implemented or audited in `agentic-harness` yet.

## Sources
- Spotify Portal Engineering (2026-12-10): [Our AI agents broke our rules 83% of the time. This is the reason why.](https://portal.spotify.com/blog/agents-broke-our-rules)
- Addy Osmani on X (2026-12-20): [Claude Code Stop hook exit code 2 pattern](https://x.com/addyosmani/status/2134453729986560380)

ADR numbering: ADR-018 (model-change review instrument) and ADR-019 (Docker Sandboxes evaluation) are Proposed on their own soyPeter/ branches, so this record is ADR-020. Overlap to check at Gate 0: ADR-016 (structural skeleton specs, parked) also covers checks for structural rules.
