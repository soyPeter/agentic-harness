# ADR-021: Two-stage trajectory evaluation as an advisory closed-loop signal for long agent traces

## Status
Proposed

## Date
2026-12-21

## Context
Unattended runs in `agentic-harness` (`harness.py run` and Orca workers) generate long multi-step trajectories spanning tens of thousands to hundreds of thousands of tokens of tool calls, file reads, test outputs, and retries. Today, the harness enforces deterministic acceptance gates (`ADR-002`, `ADR-004`, `ADR-007`): requirements, acceptance criteria, test execution, and verdict fingerprints. Those gates prove whether the final tree passed checks, but they do not cheaply detect *process-level* regressions across long trajectories (for example, repeated tool-error thrashing, skipped self-checks before final pass, or instruction drift across model upgrades as tracked in `ADR-012`).

External primary-source evidence from LangChain (2026-12-16, *"How we built raven-1 to evaluate million-token agent trajectories"*) introduces a two-stage "Trajectory Model" architecture:

- **Documented architecture (primary source):** Decouples *projection* (a 70M-parameter model scoring 128-token chunks of the full trajectory,up to 5M tokens,against evaluation questions to assemble a compressed, order-preserving projection) from *decision* (a distilled MoE model,`Qwen3.6-35B-A3B` pruned by 8 layers, ~3B active parameters,answering structured questions in one pass and returning supporting evidence spans). Accepts OpenAI, Anthropic, and ATIF trajectory formats via the System One API (and routed via OpenRouter / Vercel Gateway).
- **Vendor benchmark claims (not independently audited):** On LangChain's internal benchmark, `raven-1` reports 90% of Opus 5.5 accuracy at 450x lower cost, outperforming fixed-window baselines especially above 1M tokens, with 74.8% of returned evidence spans matching reference evidence.
- **Caveats and governance boundaries:**
  - Vendor-reported metrics have not been audited on `agentic-harness` traces; a 74.8% evidence-span match implies ~25% of cited spans may miss or drift from the true evidence.
  - Sending raw trajectories to an external hosted API introduces secret-leakage, proprietary-code, and regulated-data (e.g., PCI/bank) exposure risks.
  - Runtime behavior of the hosted service and its retention policies have not been audited.

Saving or merging this ADR does not authorize implementation, external API activation, or changes to deterministic merge gates.

## Alternatives Considered

### Option A: Deterministic preprocessing + sampled frontier LLM-as-a-judge
Keep existing deterministic gates and periodically sample completed traces, compressing them via heuristic head/tail truncation before sending them to a frontier LLM judge.
- **Pros:** No new specialized model dependency; works with existing model providers already approved by the project.
- **Cons:** Heuristic truncation silently drops mid-trajectory failures on long (>100K token) runs; full-coverage evaluation is cost-prohibitive, so sampling misses low-frequency regressions.

### Option B (Proposed): Two-stage trajectory evaluator as an advisory, post-hoc closed-loop signal on redacted traces
Evaluate a two-stage projection + decision trajectory model (such as `raven-1` or an equivalent self-hosted/approved two-stage pipeline) strictly **off the critical merge path** as a post-hoc, advisory closed-loop input (`ADR-007`) over **redacted, non-sensitive** traces (ATIF/OpenAI/Anthropic format).
- **Pros:** Scales to long (>100K–1M token) traces without naive truncation; returns structured answers plus evidence spans for human triage; keeps deterministic test/verdict gates and human PR merge untouched.
- **Cons:** Adds a redaction/export boundary and an external model dependency (unless self-hosted); ~25% evidence-span miss rate in vendor benchmarks requires human verification before acting on findings.

### Option C: Status quo (deterministic gates only, no trajectory-level evaluation)
Rely solely on deterministic test results, receipts, and manual trace inspection when incidents occur.
- **Pros:** Zero external data exposure, zero extra inference cost, no judge false positives.
- **Cons:** Blind to silent process degradation (thrashing, token waste, near-miss policy violations) until a deterministic gate fails or post-deploy incidents accumulate.

## Decision (Proposed)
Qualify **Option B** in offline shadow mode on redacted, non-sensitive `agentic-harness` traces before considering any recurring advisory hook:
1. **Advisory only:** Trajectory-model outputs never block, auto-approve, or auto-merge PRs; `ADR-002` change-class gates, independent judge verification, and human merge remain authoritative.
2. **Mandatory redaction boundary:** Only traces scrubbed of secrets, tokens, and private client/Triple data may leave the local machine; regulated repositories remain excluded unless a self-hosted or approved-DPA endpoint is qualified.
3. **Evidence-backed triage:** Findings are surfaced only with cited message/tool spans so a maintainer can verify them in <2 minutes.

## Failure Threshold
Abandon or pause adoption if, during shadow-mode qualification on >=30 historical harness traces:
- Precision on maintainer-labeled process defects (thrashing, skipped verification, instruction drift) falls below **75%**, OR
- Evidence-span accuracy (cited span actually contains the reported behavior) falls below **70%**, OR
- Any redaction leak of a synthetic canary secret occurs in pre-export validation (zero-tolerance gate).

## Stress Case
A 500K+ token unattended refactor trace containing repetitive compiler logs, interleaved subagent tool outputs, and one subtle late-session policy violation (e.g., weakening an assertion after 40 retries). The projection step must retain the assertion-weakening span rather than crowding the budget with earlier compiler errors; otherwise the evaluator misses the highest-value signal.

## Decision Gates
1. **Gate 1 (Redaction & data-handling sign-off):** Maintainer approves trace schema (ATIF or normalized JSON), redaction rules, and provider data-retention terms (or requires local/self-hosted-only execution).
2. **Gate 2 (Offline shadow-mode qualification):** Compare Option B against Option A (deterministic preprocessing + approved LLM) on the same >=30 labeled traces for precision, recall, evidence-span validity, and cost per trace.
3. **Gate 3 (Advisory integration):** Only after Gates 1–2 pass, decide whether to emit an optional post-run summary note alongside `harness.py receipt` (never as a required CI check).

## Consequences
- **Positive:** Creates a bounded, evidence-checked path to monitor long unattended runs without weakening deterministic gates or exploding judge costs.
- **Negative / Risks:** External API governance overhead; potential alert fatigue if evaluation questions are too broad; vendor lock-in if coupled solely to System One API rather than standard ATIF export.
- **Pending Human Decisions:** (1) Confirm ADR sequence number (`ADR-021` vs local drafts); (2) approve whether external hosted APIs (OpenRouter / System One) are acceptable for redacted public-repo traces or whether qualification must wait for a self-hosted/VPC option.

## Sources
- LangChain Blog (2026-12-16): [How we built raven-1 to evaluate million-token agent trajectories](https://www.langchain.com/blog/how-we-built-raven-1-million-token-trajectories)
- Harrison Chase (@hwchase17) announcement (2026-12-20): https://x.com/hwchase17/status/2134759201042002108
