# Proposed implementation plan — Persistent-agent authority matrix, quote-verified notes, and read-only heartbeat gate

## Status
Proposed (drafted 2026-12-25; paired with `docs/adr/ADR-025-persistent-agent-authority-and-memory-provenance.md`; not implemented, not approved, not committed)

## Objective & non-goals
Translate `ADR-025` into bounded, reversible work packages once a human approves Gate 1.
- **Non-goals:** No auto-merge, no automatic activation of scheduled monitors, no replacement of `ADR-003` sandbox or `ADR-011` journaling, no multi-user RBAC, no autonomous editing of standing instruction files (`CLAUDE.md` / `AGENTS.md`).

## Bounded packages
| Package | Scope | Depends on | Acceptance / evaluation evidence |
| --- | --- | --- | --- |
| **P1 — Trigger-origin & authority matrix schema** | Define typed entry origins (`owner_interactive`, `heartbeat_monitor`, `external_event`) mapped against `ADR-011` effect classes (`read_only`, `idempotent_write`, `non_idempotent_write`, `irreversible_external`) in host policy config. | Gate 1 owner sign-off | Schema validation tests; 100% rejection of write/external calls under `heartbeat_monitor` origin even when model output requests them. |
| **P2 — Pre-call append-only log & crash replay harness** | Persist user/monitor input before model invocation; record step outputs keyed by `(run_id, step_id)` so restarts resume at first unfinished step without re-executing completed `non_idempotent_write` steps. | P1 | Crash-injection test killing process at all 4 moments (pre-reply, mid-step, post-effect pre-ack, restart); zero duplicate side effects. |
| **P3 — Quote-verified durable note gate** | Require `{ note_text, owner_turn_id, exact_quote }` on note-save actions; host verifies `exact_quote` exists verbatim in the referenced `owner_interactive` turn (rejects `external_event` / `heartbeat_monitor` origins). Emit save receipt only after persistence succeeds. | P2 | Unit tests rejecting phantom saves, mismatched quotes, and alert-injected quotes; owner list/delete view smoke test. |
| **P4 — Deterministic monitor + heartbeat shadow pilot** | Implement code-only delta monitor and 1-minute tick scheduler with daily wake-budget cap. Run in **shadow/dry-run** logging mode for 14 days (no autonomous notifications or mutations). | P1, P2 | Report comparing wake count, empty-window skip rate, and token cost vs fixed-interval polling. |
| **P5 — Adversarial authority & anti-fatigue suite** | Fixture suite with (a) indirect prompt injections in external alert payloads and (b) ambiguous read-only questions designed to provoke unrequested actions. Track approval-prompt volume per active hour. | P1–P3 | 0 unauthorized tool executions across all fixtures; approval-prompt count logged and reviewed by owner. |

## Risks & mitigations
- **False sense of safety from quote check:** Quote presence proves origin, not faithful paraphrase. *Mitigation:* Display saved notes with their exact quote and provide one-click delete; never auto-promote notes into system instructions.
- **Unbounded log growth:** Replaying full append-only logs eventually overflows context windows. *Mitigation:* Keep raw log append-only on disk/store while bounding model context with deterministic windowing + explicit pointers (design in P2 follow-up).
- **Approval fatigue:** Too many low-value prompts erode human review. *Mitigation:* Bundle read-only diagnostics; enforce explicit opt-in before adding new gated actions.
- **Scope creep into production automation:** *Mitigation:* Shadow mode only in P4; every production enablement requires a separate human decision.

## Rollback
- All packages live behind an opt-in persistent-mode feature flag. Disabling the flag returns `agentic-harness` to stateless/direct turn execution.
- Append-only logs and notes are stored in a dedicated pilot directory/schema and can be archived without touching existing repo specs, `ADR-011` journals, or Linear records.

## Sources & status notes
- Primary inspiration: `@LeDonTizi` X Article, *"The harness of a persistent agent: architecture, state and control"* (`https://x.com/LeDonTizi/status/2135915907381657775`, read in full 2026-12-25; Iylo beta/unreleased features not audited).
- Companion context: Greptile v6 blog (`https://www.greptile.com/blog/greptile-v6`, vendor claims not audited); existing `ADR-003`, `ADR-011`, `ADR-022`, `ADR-024`, and KB note `ai-KB-Evidence-Memory-Promotion-Plan-2026-11.md`.
