# Research and plans

The plans, audits and research behind the [ADRs](../adr/README.md). Each document is dated; the status column gives
its own header's status and, once a release implements a plan, that release. A plan's later findings are in its dated
updates.

| Document | Kind | Status | ADR |
|---|---|---|---|
| [Agent-SDLC landscape](2026-11-agent-sdlc-landscape.md) | Research: compliance and traceability tools, agent sandboxes | Research only, no decision | Where ADR-003 to ADR-005 came from |
| [Brokered model credentials at the egress container](2026-11-brokered-credentials-egress-proxy-plan.md) | Plan for ADR-003 follow-up 2 | Parked (8 December 2026): the proxy has no user yet; appendix E1, the provider route policy, is in the README | None yet |
| [Delegation contracts, trajectories and integrated acceptance](2026-11-delegation-contracts-qualification-plan.md) | Plan | Proposed | [ADR-009](../adr/ADR-009-delegation-contracts-qualification.md) |
| [Design challenge and agent-readable onboarding](2026-11-design-challenge-agent-onboarding-plan.md) | Plan | Proposed | [ADR-010](../adr/ADR-010-design-challenge-agent-onboarding.md) |
| [A closed escalation taxonomy and infrastructure CI classification](2026-11-escalation-taxonomy-and-ci-infra-plan.md) | Plan, with its WP0 audit of 8 December 2026 | Accepted (as written, 8 December 2026) | Extends [ADR-008](../adr/ADR-008-harness-inside-agent-factory.md) section 2; no ADR of its own |
| [Factory integration readiness and bounded pilot](2026-11-factory-integration-readiness.md) | Audit, 2026-11-13: the factory prerequisites in main and what a live pilot still needs | | [ADR-008](../adr/ADR-008-harness-inside-agent-factory.md) |
| [Fail-before evidence for bug fixes, and scope reach in review](2026-11-fail-before-merge-readiness-evidence-plan.md) | Plan | Parked (8 December 2026) until the Disputes pilot has bug-fix tasks to measure | None yet |
| [An indeterminate outcome for unobserved side-effecting writes](2026-11-indeterminate-side-effect-outcome-plan.md) | Plan | Proposed; implemented in 0.32.0 (journal and reconcile-or-park; automatic reconciliation deferred) | [ADR-011](../adr/ADR-011-indeterminate-side-effect-outcomes.md) |
| [Review carried-over instructions on every agent model change](2026-11-model-change-instruction-review-plan.md) | Plan | Proposed | [ADR-012](../adr/ADR-012-model-change-instruction-review.md) |
| [Run the open harness plans and ADR follow-ups through Orca](2026-11-orca-self-rollout-plan.md) | Plan | Accepted (its 16 defaults, 10 November 2026) | [ADR-013](../adr/ADR-013-orca-self-rollout.md) |
| [Declared write scope and an assembly check for parallel Orca tasks](2026-11-parallel-task-scope-and-assembly-plan.md) | Plan | Accepted for option B on 8 Dec 2026; option C (declared write scope) deferred | [ADR-009](../adr/ADR-009-delegation-contracts-qualification.md), [ADR-013](../adr/ADR-013-orca-self-rollout.md) |
| [Reviewer-first pull request bodies](2026-11-pr-body-reviewer-opener-plan.md) | Plan | Proposed | [ADR-014](../adr/ADR-014-pr-body-reviewer-opener.md) |
| [A refactor change that edits tests is not low-risk](2026-11-refactor-class-test-change-plan.md) | Plan | Accepted (option B, all test paths, 8 December 2026) | [ADR-015](../adr/ADR-015-refactor-test-change-risk.md) |
| [Runtime dependency and lost-write audit](2026-11-runtime-gap-audit.md) | Audit, 2026-11-15 | Its fixes implemented in 0.32.0 | [ADR-011](../adr/ADR-011-indeterminate-side-effect-outcomes.md), [ADR-017](../adr/ADR-017-task-dependency-gate.md) |
| [A first eval suite for owned harness skills](2026-11-skill-eval-suite-plan.md) | Plan | Accepted for WP1 only, the CI lint (8 December 2026); WP2 to WP4 parked | None yet |
| [A counterexample test for specs during the grill](2026-11-spec-counterexample-test-plan.md) | Plan | Parked (8 December 2026) until a real spec lets a wrong build through | None yet |
| [An optional code-like skeleton in the spec's Architecture section](2026-11-structural-skeleton-spec-plan.md) | Plan | Proposed, parked after WP0 | [ADR-016](../adr/ADR-016-structural-skeleton-spec.md) |
| [One dependency gate for `(after: ...)` task lines](2026-11-task-dependency-gate-plan.md) | Plan | Proposed; implemented in 0.32.0 | [ADR-017](../adr/ADR-017-task-dependency-gate.md) |

A new plan or audit gets a row here in the same pull request.
