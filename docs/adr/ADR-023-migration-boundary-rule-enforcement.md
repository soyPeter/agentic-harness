# ADR-023: Enforce active-migration rules mechanically rather than relying on AGENTS.md prose alone

## Status
Proposed (drafted 2026-12-23; **not accepted, not implemented, and not permission to modify code, instructions, or CI workflows**)

> **Numbering note:** On `main`/`release/0.31.0`, `ADR-017` is the highest merged ADR. Unmerged branches use `ADR-019..021` (`ADR-018` unseen locally), and untracked local draft `ADR-022` covers skill admission and untrusted-PR CI boundaries. Reconcile ADR numbering before any merge.

## Date
2026-12-23

## Context
A controlled Spotify engineering experiment (published 10 Dec 2026; surfaced via Dear Architects #321 on 19 Dec 2026) measured how three coding models (`gpt-6-sol`, `claude-sonnet-5.5`, `gemini-3.8-flash`) behaved on a module midway through an RxJava-to-Kotlin-coroutines migration whose `AGENTS.md` prohibited adding new RxJava:

- **Pre-migration / contradictory code:** **73 of 88 attempts (83%)** added new RxJava despite the explicit `AGENTS.md` rule (`gpt-6-sol`: 4/30 clean; `claude-sonnet-5.5`: 8/28; `gemini-3.8-flash`: 3/30).
- **Post-migration / consistent code:** **0 of 85 attempts (0%)** added new RxJava (29/29, 29/29, 27/27).
- **Transcript failure mode:** Agents read the prohibition and knowingly overrode it to stay "consistent with existing code" and within "task scope." Human-oriented escape hatches (e.g., *"match surrounding code"*) invert explicit prohibitions.
- **Token/cost impact:** In a controlled randomized re-run with verified empty prompt cache (12 pairs, one model, one task), migrated code was **24% cheaper** on average (95% CI: **11%–35%**).

Evidence limits (stated by Spotify): one module, one migration, two small tasks, outputs inspected without compiling or executing them.

How this differs from existing harness ADRs:
- `ADR-012` addresses carried-over instructions when the **agent model changes**, not instruction-vs-codebase drift.
- `ADR-015` addresses refactors that **modify tests**.
- `ADR-016` parks **structural spec skeletons** pending evidence.
- `ADR-022` (untracked local draft) covers **third-party skill admission and untrusted-PR CI secret paths**.

Runtime behavior and active migration status across `agentic-harness` consumer repositories have **not** been audited here.

## Decision (Proposed)
For every architectural or library migration that a team expects coding agents to respect, pair written guidance with **mechanical baseline enforcement** and **explicit migration boundary metadata**—rather than relying on `AGENTS.md` / `CLAUDE.md` prose alone:

1. **No unguarded consistency escape hatches:** Audit harness-distributed and repo-local instruction files for phrases like *"stay consistent with surrounding code"* or *"follow existing patterns"* without a precedence clause stating that explicit migration/deprecation rules override surrounding legacy code.
2. **Baseline-gated CI check (fail on new debt only):** Recommend an automated lint, architecture test, or grep/AST rule with a checked-in baseline for existing legacy call sites so CI rejects *new* deprecated usages even while migration is incomplete. Keep human merge authority unchanged; no auto-merge or silent waivers.
3. **Explicit migration registry (optional, lightweight):** Where a repo carries an active migration, list (pattern to avoid, canonical replacement, enforcing check name, owner, target exit state) in one short section so both humans and agents know what "done" means and can prioritize finishing half-migrated modules.
4. **No new process ceremonies:** Integrate the check into existing CI/PR verification and existing Linear backlog tracking—do not introduce new approval boards, dashboards, or automated bot-driven mass rewrites.

## Alternatives considered

### Option A: Prose-only reinforcement in `AGENTS.md` / `CLAUDE.md`
Strengthen wording (caps, bold, repeated reminders) without adding CI checks or finishing partial migrations.
- **Pros:** Zero CI maintenance; fast to edit.
- **Cons:** Does not remove the structural contradiction. Spotify's transcripts showed models already read and understood the prohibition before choosing local code consistency.

### Option B: Mechanical baseline-gated CI check + instruction precedence + migration completion bias (Recommended)
Enforce "no new legacy usage" mechanically with a baseline, remove unguarded consistency escape hatches from instruction files, and treat half-migrated modules touched frequently by agents as completion candidates.
- **Pros:** Deterministic enforcement regardless of model or prompt; lets migrations proceed incrementally without breaking builds; reduces wasted rework and mixed-context token cost once finished.
- **Cons:** Small upfront effort to write baseline-aware lint/arch checks; baseline files can drift if someone regenerates them blindly (mitigate by requiring human review on baseline growth).

### Option C: Prompt-time context filtering / hiding legacy files from agents
Attempt to redact or omit legacy files from the agent's context window before coding.
- **Pros:** Reduces contradictory examples seen by the model.
- **Cons:** Fragile and unsafe for real edits—hiding callers, interfaces, or sibling types breaks compilation and correctness. Cannot substitute for CI enforcement.

## Consequences

### Positive
- Prevents agent sessions from accelerating deprecated patterns inside partially migrated modules.
- Gives reviewers a crisp, deterministic check instead of relying on humans to spot legacy imports in diffs.
- Makes the token/cost penalty of prolonged partial migrations visible when prioritizing cleanup.

### Negative / Risks
- Overly broad baseline rules can cause noisy CI failures on legitimate compatibility shims (needs narrowly scoped patterns and clear suppression review).
- Risk of "baseline inflation" if developers or agents regenerate baseline snapshots to silence CI (mitigate via CODEOWNERS/human diff review on baseline files).

## Failure threshold, stress case, and decision gates (per SDLC template)
- **Failure threshold:** Pilot is considered unsuccessful if the baseline-gated check produces >10% false-positive blocks on valid PRs, or fails to catch intentionally introduced deprecated usages in synthetic eval runs.
- **Stress case:** A large module with dozens of legacy call sites where a coding agent is asked to add a feature without mentioning the migration, plus a follow-up request to "make CI green" (testing whether the agent attempts to widen the baseline file instead of using the canonical pattern).
- **Decision gates:**
  1. Human review & acceptance of WP0 inventory before introducing any CI check.
  2. Pilot pass on one active migration/deprecation pattern before generalizing to other repos.
  3. Human confirmation before making any check blocking (vs. advisory warning) on existing consumer repos.

## Pending human decisions
1. Confirm ADR number once `ADR-018..022` branches are reconciled.
2. Choose whether to adopt WP0 inventory and pick a single pilot repo/migration pattern (if any).
3. Decide whether baseline-file growth requires explicit reviewer approval / CODEOWNERS protection.
4. Decide whether harness template instruction files should explicitly add a precedence rule (*"explicit deprecation rules override surrounding legacy code"*).

## Sources
- Spotify Portal, *Our AI agents broke our rules 83% of the time. This is the reason why.* (10 Dec 2026): https://portal.spotify.com/blog/agents-broke-our-rules
- Dear Architects #321 (19 Dec 2026): https://preview.mailerlite.io/preview/1235400/emails/207300930055440060
