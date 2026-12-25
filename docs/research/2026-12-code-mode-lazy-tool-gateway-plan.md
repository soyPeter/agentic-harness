# Proposed plan: sandboxed Code-Mode execution gateway & lazy tool discovery (ADR-024)

**Status:** Proposed (drafted 2026-12-24; not implemented, not committed, no code changes authorized)

## Scope boundary
- **In scope:** Design, catalog metadata, qualification benchmark, and fault-injection fixtures for an optional lazy Code-Mode gateway aligned with ADR-003 and ADR-011.
- **Out of scope:** Building a custom bytecode VM or durable suspend/resume runtime; automatic PR approvals; LLM-only approval of destructive tool calls; changes to live Triple repos or production workflows; new reporting ceremonies.

## Bounded work packages
| WP | Deliverable | Dependencies | Acceptance / evaluation evidence |
| --- | --- | --- | --- |
| **WP0** | Inventory current harness + MCP tool count, average upfront schema token cost, and baseline multi-step turn count on 10 representative read-heavy tasks | None | Written baseline report; stop/defer if upfront schema overhead is immaterial |
| **WP1** | Define catalog schema metadata: namespace header, BM25/keyword searchable summary, pinned flag, and mandatory effect class (`read_only`, `idempotent_write`, `non_idempotent_write`, unknown→`non_idempotent_write`) | WP0 | Schema validation test rejecting unregistered effect classes; default-deny check for unknown tools |
| **WP2** | Prototype isolated `execute` + `search` gateway inside ADR-003 sandbox boundary (behind explicit opt-in flag; zero credentials inside script env) | WP1 | Unit + sandbox tests proving no credential leakage, enforced egress limits, and clean truncation/timeout behavior |
| **WP3** | ADR-011 fault-injection fixtures: interrupt script after external write before result persistence; verify zero silent replay and truthful indeterminate state | WP2 | Passing fixture log covering `read_only` retry, `idempotent_write` reconcile, and `non_idempotent_write` halt |
| **WP4** | Head-to-head eval (eager schemas vs. Code-Mode) on WP0 task set + 3 high-tool-count stress cases; document Go/No-Go recommendation | WP2, WP3 | Comparison table: pass rate, turn count, total tokens (incl. retries & search), error/retry modes; human decision recorded |

## Risks & rollback
- **Risk: Token regressions from malformed scripts.** Mitigate via concise API examples, strict TypeScript/schema feedback on failure, and measuring *total* tokens including retries in WP4.
- **Risk: Unsafe effect classification.** Mitigate by defaulting every newly added or unrecognized tool to `non_idempotent_write` and requiring human review to promote a tool to `read_only` or `idempotent_write`.
- **Risk: Sandbox escape or secret exposure.** Mitigate by reusing ADR-003 isolation and keeping credentials brokered outside the script VM.
- **Rollback:** Mode stays strictly opt-in behind a config flag. Disabling the flag immediately reverts to direct eager tool schemas with no data migration; any pending ADR-011 indeterminate attempts must be reconciled explicitly, never silently replayed on rollback.

## Governance & verification notes
- Proposal only — **not authorization to implement, commit, push, open PRs, or change tool permissions**.
- Human merge, independent verification, and shared acceptance criteria remain unchanged.
- OpenCode/PsychoScript runtime behavior was not audited; WP0–WP4 rely on empirical local measurement rather than vendor benchmarks.
