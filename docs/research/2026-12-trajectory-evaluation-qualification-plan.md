# Two-Stage Trajectory Evaluation Qualification Plan

## Objective
Qualify whether a two-stage trajectory evaluator (projection + decision model, e.g., `raven-1` over ATIF traces) provides higher precision per dollar than deterministic truncation + frontier LLM judging for post-hoc process analysis of long `agentic-harness` runs, without weakening deterministic gates or exposing sensitive data.

## Bounded Work Packages

### WP1, Trace Export & Redaction Boundary (Prerequisite)
- **Scope:** Define a read-only exporter from existing harness run logs to ATIF (or normalized OpenAI/Anthropic turn format) with a deterministic secret/PII/repo-allowlist scrubber.
- **Dependencies:** Maintainer sign-off on Gate 1 (approved repos = public/non-sensitive harness runs only; Triple/regulated repos explicitly excluded).
- **Acceptance Evidence:** Unit test suite with >=10 synthetic canary secrets (API keys, bearer tokens, private paths, bank/card patterns) achieves 0% leakage; exported traces validate against schema.

### WP2, Labeled Historical Evaluation Set
- **Scope:** Curate >=30 historical `agentic-harness` trajectories spanning small (<50K), medium (50K–200K), and stress (>200K tokens) runs, labeled by the maintainer for 4 bounded questions: (1) repeated tool-error thrashing, (2) skipped verification before completion, (3) instruction/spec drift, (4) test-weakening attempts.
- **Dependencies:** WP1.
- **Acceptance Evidence:** Versioned ground-truth rubric and span annotations stored in local research fixtures (no sensitive client data).

### WP3, Offline Shadow-Mode Comparison (Option A vs Option B)
- **Scope:** Run both Option A (deterministic head/tail preprocessing + approved frontier judge) and Option B (two-stage trajectory evaluator) offline against WP2 fixtures.
- **Dependencies:** WP2 and maintainer approval of test provider/endpoint (or self-hosted alternative).
- **Acceptance Evidence:** Comparison table recording precision, recall, evidence-span match rate, latency, and cost per 100K tokens across all length buckets, plus stress-case result.

### WP4, Go / No-Go Decision Gate
- **Scope:** Review WP3 evidence against `ADR-021` failure thresholds (precision >=75%, evidence-span validity >=70%, 0 redaction leaks).
- **Dependencies:** WP3.
- **Acceptance Evidence:** Maintainer updates `ADR-021` status (Accepted / Rejected / Parked). No runtime hook is wired before this gate.

## Risks and Mitigations
- **Sensitive data exfiltration:** Mitigated by strict public-repo-only allowlist in WP1 and zero-tolerance canary redaction tests.
- **Unverified vendor claims:** Mitigated by measuring precision and evidence-span validity directly on `agentic-harness` traces in WP3 rather than trusting vendor benchmarks.
- **Ceremony creep / alert fatigue:** Mitigated by capping evaluation to 4 concrete questions, keeping outputs strictly advisory/post-hoc, and preserving existing Monday-only status governance for Triple.

## Rollback
Because qualification runs offline in shadow mode with no CI or merge-gate integration, rollback at any stage is trivial: delete the exporter/fixture branch and revoke any temporary evaluation API key; deterministic harness behavior is unaffected.
