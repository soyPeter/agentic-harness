# ADR-019: Evaluate Docker Sandboxes as an optional sandbox backend

## Status
Proposed

## Date
2026-12-18

## Context
[ADR-003](ADR-003-sandbox-backends.md) (Accepted) defines the six-operation sandbox backend interface in `scripts/harness/lib/sandbox.py` (`create`, `exec`, `copy_in`/`copy_out`, `egress_policy`, `teardown`, `identity`), keeps the local `devcontainer` backend (plus the 2026-12-05 rootful-Docker external command amendment on GCP) as the only supported backends, and states that *"Vendor backends come later, each with its own decision."* ADR-003 also requires the CI floor (`harness-verify`) to depend on nothing beyond the engine and git, and notes that no reviewed hosted sandbox vendor publishes a PCI-DSS attestation.

On 2026-12-17, Docker announced **Docker Sandboxes with built-in inference** and the **`sbx+`** plan ([Docker blog](https://www.docker.com/blog/docker-sandboxes-built-in-inference/)):

- **Documented capabilities (vendor blog):**
  - Isolated microVM environment locally (free) and extensible to Docker-managed 24/7 cloud sandboxes (`sbx+` at $20/month including one 24/7 cloud sandbox, $30/month built-in inference credit, and $0.07/vCPU-hour for extra sandboxes; pay-as-you-go `sbx flex` also available).
  - Built-in opt-in inference for open-weight models (GLM 5.3, GLM 5.3 Flash, Kimi K3.1 Pro, DeepSeek 4.1 Flash) routed through Docker without separate inference API keys, while still supporting bring-your-own-key frontier models.
  - Explicit support for Claude Code, Codex, Hermes, and OpenCode.
- **Vendor claims not independently audited:**
  - Docker claims *"zero data retention or logging that lives longer than your sandbox"* for built-in inference routing.
- **Gaps / unverified areas (source-access limitations):**
  - The announcement provides **no PCI-DSS attestation**, SOC 2 scope details, or data-processing addendum for regulated/banking codebases.
  - It does not document a deterministic egress allowlist API or per-session egress log compatible with ADR-003's `egress_policy()` and `identity()` receipt evidence contracts.
  - Runtime behavior, CLI flags, exit-code semantics, and host-vs-cloud workspace copy behavior have not been audited.

## Decision (Proposed)
**Defer** adding a `docker-sandboxes` production backend to `HARNESS_SANDBOX_BACKEND` until a bounded, non-sensitive evaluation spike verifies microVM isolation, egress-evidence compatibility, and CLI stability. Keep `devcontainer` and the accepted external-command wrapper as the sole production backends and keep `harness-verify` vendor-free.

### Alternatives considered

1. **Option A (Recommended): Defer production adapter; run a bounded evaluation spike on non-sensitive repos only**
   - *Rationale:* Preserves ADR-003's fail-closed posture and compliance boundary while testing whether Docker's local microVM runtime improves host isolation over rootful/bind-mount Docker containers for personal/non-regulated repos.
   - *Consequences:* No immediate cloud-sandbox offload; avoids premature vendor coupling and unaudited egress/retention assumptions.
2. **Option B: Implement `HARNESS_SANDBOX_BACKEND=docker-sandboxes` immediately (local + `sbx+` cloud)**
   - *Rationale:* Gains microVM boundary and 24/7 cloud compute right away, with native OpenCode/Codex/Claude Code compatibility.
   - *Consequences:* Introduces an unaudited third-party runtime/inference path, risks weakening ADR-003 receipt/egress guarantees, and cannot be used on PCI/regulated repos without compliance attestation.
3. **Option C: Reject Docker Sandboxes permanently; standardize exclusively on self-hosted microVMs (Firecracker/Kata) on GCP**
   - *Rationale:* Full control over kernel, egress proxy, and compliance scope.
   - *Consequences:* Higher maintenance burden for local laptop workflows where free local Docker microVMs could otherwise be a clean low-ops upgrade.

### Failure threshold, stress case, and decision gates
- **Failure threshold:** Reject adapter promotion if (a) outbound network egress cannot be deterministically restricted and reported in `egress_policy()` / receipt `identity()`, (b) a session timeout fails to tear down the microVM cleanly, or (c) built-in inference cannot be hard-disabled when bring-your-own-key / zero-third-party-routing is required.
- **Stress case:** An unattended agent attempts to bypass egress allowlists, spawn background processes surviving `teardown()`, or leak workspace files across consecutive task runs; the backend must fail closed and surface verifiable evidence in the receipt.
- **Decision gates (human-owned):**
  - *Gate 1 (Owner decision):* Approve or decline running the bounded evaluation spike (non-sensitive test repo only).
  - *Gate 2 (Evidence review):* Maintainer reviews spike test results against ADR-003's 6-operation contract and compliance scope before any PR adding an adapter is opened.

## Bounded Evaluation Plan (Proposed , not authorized for implementation)

| Package | Scope | Dependencies | Acceptance / evaluation evidence |
|---|---|---|---|
| P1: Contract & CLI audit | Inspect Docker Sandboxes local CLI, microVM lifecycle, exit codes, and built-in inference opt-out controls (read-only docs + local test) | Gate 1 approval; local Docker Desktop/CLI | Written capability matrix mapping each ADR-003 operation (`create`, `exec`, `copy_in`/`copy_out`, `egress_policy`, `teardown`, `identity`) |
| P2: Egress & teardown verification | Verify whether outbound egress allowlisting and post-timeout cleanup can be enforced outside the guest microVM | P1 | Reproducible pass/fail transcript against `tests/test-sandbox-egress.py` and `tests/test-sandbox-gate.py` criteria on a throwaway repo |
| P3: Promotion decision | Update ADR-019 status to Accepted (with adapter spec) or Rejected | P2 + Gate 2 human review | Maintainer sign-off; `docs/adr/README.md` updated only on decision |

## Risks and Rollback
- **Risks:** Vendor API/pricing churn (noted in ADR-003 for sandbox vendors), accidental use on regulated/Triple repos before compliance review, or silent fallback to Docker-routed inference.
- **Rollback:** Because no production code or `HARNESS_SANDBOX_BACKEND` default changes during this proposal, rollback is zero-cost (delete spike artifacts / mark ADR-019 Rejected). If an adapter were ever promoted later, `HARNESS_SANDBOX_BACKEND` remains opt-in and reverts to `devcontainer` via a single config change.

## Governance
- Preserves human PR merge (ADR-002), independent CI verification (`harness-verify`), and explicit maintainer approval for status transitions. This Proposed ADR is not authorization to implement code, install paid plans, or modify runtime configs.

ADR numbering: ADR-018 is already used by the Proposed model-change review instrument ADR on branch `soyPeter/anthropic-audit-instrument-adr-2026-12-09`, so this record is ADR-019.
