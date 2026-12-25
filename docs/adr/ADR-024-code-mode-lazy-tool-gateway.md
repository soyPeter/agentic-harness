# ADR-024: Sandboxed Code-Mode execution gateway with lazy tool discovery and explicit side-effect labels

## Status
Proposed (drafted 2026-12-24; not implemented, not approved, not committed)

## Date
2026-12-24

## Context
As `agentic-harness` integrates more MCP servers, connectors, and verification tools, loading every tool schema eagerly into agent context increases token cost, crowds out repo/spec context, and degrades tool selection. At the same time, multi-step read/filter/join workflows executed via individual tool calls incur repeated model round-trips.

On 2026-12-23, Anomaly/OpenCode published a technical note describing **Code Mode** (`https://anoma.ly/notes/codemode`): exposing a single `execute` tool plus a lazy `search` function (BM25 + eager pinning for core tools) running inside a custom bytecode JS VM (PsychoScript) with suspend/resume durability that distinguishes `idempotent`, `durable`, and non-suspendable host calls. Separately, Boris Cherny (Anthropic) highlighted repo-local nested `verify` skills and in-repo `docs/PRODUCT.md`, `docs/DESIGN.md`, and `docs/SECURITY.md` threat models as high-leverage agent context (X thread, 2026-12-23).

Runtime behavior of OpenCode/PsychoScript was **not audited**, and OpenCode's DeepSWE benchmark figures (~15% fewer steps, ~18% fewer tokens across 113 tasks on three open models) are **vendor claims**, not independently reproduced.

## Decision (Proposed)
Pilot a **sandboxed Code-Mode execution gateway with lazy tool discovery and explicit side-effect typing** as an optional execution mode — while keeping existing direct tool schemas available until qualification passes — and **without** building a custom durable bytecode VM:

1. **Lazy catalog + pinning:** Expose a compact namespace header per connector/toolset, a `search(query)` lookup returning exact schemas on demand, and pin only a small core set of ubiquitous read/shell primitives eagerly.
2. **Explicit side-effect classification (reusing ADR-011):** Every callable tool registered in the gateway carries a host-enforced class: `read_only` (safe to retry), `idempotent_write` (verified postcondition or idempotency key), or `non_idempotent_write` (requires explicit human approval gate or ADR-011 attempt journaling; never auto-replayed on interruption or timeout).
3. **Hard sandbox boundary (reusing ADR-003):** Code-Mode scripts execute inside the existing isolated sandbox backend with no direct credential exposure and strict egress controls. No in-process host eval of untrusted code.
4. **Repository context check (companion convention):** Document optional repo-local `docs/SECURITY.md` threat-model boundaries and nested `verify` skill pointers only as **human-reviewed context inputs**, never as authorization to auto-approve commands or PRs.
5. **Governance invariants preserved:** Human merge, independent verification, shared acceptance criteria, ADR-006 external-resource admission, and existing Linear/Monday reporting remain unchanged. Do **not** adopt LLM-only auto-approval of destructive tool calls or automated PR approvals.

## Alternatives considered
### Option A: Keep eager flat tool schemas only
- **Pros:** Zero new gateway complexity; predictable schema availability; matches existing agent integrations.
- **Cons:** Context cost scales linearly with every connected MCP server; multi-step filter/join/count operations require many model turns.

### Option B: Sandboxed lazy Code-Mode gateway with pinned core tools and explicit effect labels (Proposed)
- **Pros:** Reduces upfront schema bloat and multi-turn chatter; enforces ADR-011 side-effect safety and ADR-003 isolation at one choke point; incremental rollout behind an explicit opt-in flag.
- **Cons:** Requires maintaining a small search catalog, effect-label metadata, and evaluation fixtures; smaller models can emit syntax/API mistakes requiring retries.

### Option C: Custom in-process bytecode VM with suspend/resume durability (PsychoScript-style)
- **Pros:** Lightweight in-process execution and mid-script checkpoint/resume across server restarts.
- **Cons:** Disproportionate engineering, security, and audit surface (same rationale as ADR-011 rejecting a durable workflow runtime). In-process execution weakens isolation compared to ADR-003 sandbox backends and still cannot guarantee exactly-once remote writes.

## Consequences
### Positive
- Measurable reduction in prompt schema overhead and turn count on read-heavy multi-tool workflows.
- Centralized enforcement point for side-effect classification and secret redaction.

### Negative / Risks
- Models unfamiliar with the gateway helper API may burn extra turns on syntax/type errors.
- Misclassified `write` tools labeled `read_only` would create silent duplicate-side-effect risk; catalog admission must default unknown tools to `non_idempotent_write`.
- Adds one layer of indirection when debugging failed tool calls.

## Failure threshold, stress case, and decision gates
- **Failure threshold:** Abort or roll back the pilot if (a) any `non_idempotent_write` is silently replayed after a simulated interruption, (b) task pass rate drops below the eager-schema baseline on the qualification suite, or (c) net tokens (including retries and `search` calls) fail to improve by at least 10% on high-tool-count tasks (>=30 tools available).
- **Stress case:** 100+ MCP tool definitions loaded across 3+ connectors where a script hits a timeout mid-loop immediately after issuing an external write and before recording its result.
- **Decision gates:**
  - Gate 0 (qualification): Baseline eager-schema vs. Code-Mode pass rate, turn count, token cost, and retry rate measured on a fixed task set.
  - Gate 1 (safety): Automated fault-injection proves `unknown` defaults to `non_idempotent_write` and ADR-011 prevents duplicate replay.
  - Gate 2 (adoption): Human owner explicitly enables the mode per workflow; no automatic activation.

## Pending human decisions
1. Confirm whether to pilot Option B in `agentic-harness` or defer until tool-catalog size triggers concrete context pressure.
2. Select target sandbox runtime for script execution (e.g., restricted Node/Deno/TS runner under ADR-003) and decide which core tools are pinned eagerly.
3. Confirm whether repo-level `docs/SECURITY.md` threat-model templates and nested `verify` skill conventions belong in a separate ADR or inside existing onboarding docs (ADR-010).

## Sources
- Anomaly / OpenCode — *Code Mode*: https://anoma.ly/notes/codemode (read in full 2026-12-24; vendor claims not audited)
- Boris Cherny (@bcherny) — *How I use Claude Code today* (X thread, 2026-12-23): https://x.com/bcherny/status/2135821781680509089 (author claims not audited; automated approval/merge claims explicitly rejected for harness governance)
- Related repo ADRs: `ADR-003-sandbox-backends.md`, `ADR-006-external-agent-resource-admission.md`, `ADR-010-design-challenge-agent-onboarding.md`, `ADR-011-indeterminate-side-effect-outcomes.md`
