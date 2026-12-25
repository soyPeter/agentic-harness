# ADR-025: Code-enforced authority matrix, quote-verified memory provenance, and read-only heartbeat gating for persistent agents

## Status
Proposed (drafted 2026-12-25; not implemented, not approved, not committed)

## Date
2026-12-25

## Context
Existing proposals in `agentic-harness` cover indeterminate side-effect journaling (`ADR-011`), untrusted CI and skill admission boundaries (`ADR-022`), migration boundary enforcement (`ADR-023`), and sandboxed Code-Mode lazy tool discovery (`ADR-024`). None yet specifies the **cross-turn runtime invariants** required when an agent persists across sessions, wakes on timers/monitors, or retains durable user-preference notes.

On 2026-12-24, `@LeDonTizi` published an X Article (*"The harness of a persistent agent: architecture, state and control"*, `https://x.com/LeDonTizi/status/2135915907381657775`, shared by Harrison Chase) describing the architecture of Iylo (beta; CoIsland) and a minimal ~400-line Python reference implementation:
- **Log / session / note separation:** Append-only log as source of record; disposable CLI/model session; short durable *notes* that require an **owner quotation verified by code** against the transcript to reduce phantom saves and memory-poisoning injections.
- **Deterministic initiative:** In one installation's alert history (**196 alerts over 86 days**; single-site source claim), **74% of 345 six-hour periods had no new alert**. Deterministic monitors and a code heartbeat decide whether to wake a model within a daily budget.
- **Code-enforced authority:** In a pre-Iylo prototype evaluation (351 replies across 5 series), **0/12** hidden instructions inside alerts succeeded, yet **1/16** attempts took an unauthorized action when asked only a question — prompt tuning reduced frequency without eliminating it.
- **Approval fatigue:** An approval gate protects only if humans read it; excessive prompting trains blind clicks.

Evidence boundary: Iylo's heartbeat, goals, skills, and second-look features are explicitly labeled *development (unreleased)* by the author; runtime behavior and prototype metrics were **not independently audited**. Separately, Greptile's v6 blog (`https://www.greptile.com/blog/greptile-v6`, 2026-12-23) illustrates rising reliance on automated PR review benchmarks (vendor claims, not audited), reinforcing that external reviewers are advisory inputs rather than substitutes for human authority.

## Decision (Proposed)
Add a **cross-turn persistence and authority layer** (optional opt-in profile for long-lived/scheduled harness agents) built around four code-enforced invariants, without altering one-shot CLI usage:

1. **Three-tier durable state:** Keep an append-only *event log* (host-owned, written before every model call), treat model/CLI *sessions* as disposable working copies, and store long-lived *notes* only when attached to an exact owner-turn quote verified by host code (substring + turn-ID match). Notes prove *origin*, not semantic entailment, and remain inspectable and deletable by the owner.
2. **Read-only deterministic heartbeat gate:** Scheduled checks run deterministic code monitors first and invoke a model **only** when state delta or threshold triggers fire within a configured daily invocation budget. Any turn initiated by a heartbeat/monitor receives a host-enforced **`read_only` capability token** (no writes, no PR merges, no external messages, no note promotion).
3. **Host-enforced authority matrix (never prompt-only):** Every action block emitted by a model is classified in host code by trigger origin (`owner_interactive` vs `heartbeat_monitor` vs `external_event`) and `ADR-011` side-effect class (`read_only`, `idempotent_write`, `non_idempotent_write`, `irreversible_external`). Prompt text and untrusted tool/alert/ticket payloads cannot elevate capability.
4. **Approval-fatigue guardrails:** Bundle low-risk read-only diagnostics so owners are interrupted only for `non_idempotent_write` / `irreversible_external` gates or explicit policy escalations; track approval latency and auto-deny rate as anti-fatigue signals.
5. **Governance invariants preserved:** Human merge, independent verification, shared acceptance criteria, `ADR-003` sandbox isolation, `ADR-006` resource admission, `ADR-022` skill/CI boundaries, and Triple's Linear-as-record / Monday-status cadence remain unchanged. This ADR authorizes **no** implementation, auto-merge, autonomous instruction rewriting, or scheduled agent activation.

## Alternatives considered
### Option A: Prompt-level rules and direct LLM polling
- **Pros:** Minimal code; works inside existing chat prompts and cron triggers.
- **Cons:** Empirically leaky (`1/16` unauthorized action in source prototype even after tuning); wastes model spend on empty windows (`74%` empty 6h buckets in source sample); vulnerable to phantom "noted" memories and indirect prompt injection.

### Option B: Adopt an external persistent-agent framework wholesale (e.g., Iylo or DBOS Cloud)
- **Pros:** Offloads durable execution and scheduling mechanics.
- **Cons:** Introduces new vendor/runtime dependency before Iylo's core features are released or audited; conflicts with thin-mode plugin principles (`ADR-001`) and local governance.

### Option C: Thin host-enforced authority matrix, quote-verified notes, and read-only heartbeat gate (Proposed)
- **Pros:** Closes the cross-turn gap with minimal, auditable host code; reuses `ADR-011` effect labels and `ADR-003` sandboxing; strictly prevents background turns from mutating state; keeps human merge and approval quality intact.
- **Cons:** Adds log schema, quote-verifier, and budget config; full-log replay eventually requires bounded compaction/windowing; quote check cannot detect subtle misinterpretation of an owner quote.

## Failure threshold, stress case, and decision gates
- **Failure threshold (abort/halt pilot):** Any single `heartbeat_monitor` turn executing a write action, any unquoted/forged note entering durable memory, or >0% replay duplication of a `non_idempotent_write` during crash-recovery drills.
- **Stress case:** Burst of 200+ synthetic alerts containing embedded prompt-injection strings across 10 consecutive simulated crashes and restarts, plus an interactive session issuing read-only questions phrased to look like implied write approvals.
- **Decision gates:**
  1. *Gate 1 (Design review):* Owner confirms trigger-origin × effect-class matrix and note-retention/deletion UX.
  2. *Gate 2 (Offline harness proof):* Deterministic unit/replay suite passes crash recovery, quote-verification rejection, and 0 unauthorized writes across adversarial question/alert fixtures.
  3. *Gate 3 (Shadow heartbeat pilot):* Read-only monitors run alongside an existing routine for 14 days measuring false-wake rate and daily token savings before any production adoption decision.

## Consequences
- **Positive:** Clear separation between observation, memory, authorization, and reasoning; lower wasted polling cost; auditable memory provenance; reduced prompt-injection blast radius.
- **Negative:** Requires disciplined trigger-origin tagging on every entry point; compaction strategy needed once append-only logs exceed context budgets; small UX cost to surface note provenance for owner review.
- **Open human decisions:** (1) Log storage backend (JSONL file vs SQLite WAL for single-owner pilots); (2) default daily model-wake budget per monitor; (3) whether quote-verified notes can be written in `agentic-harness` runtime or strictly via existing reviewed KB promotion (`ai-KB-Evidence-Memory-Promotion-Plan-2026-11`).
