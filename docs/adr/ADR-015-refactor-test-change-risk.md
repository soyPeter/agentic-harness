# ADR-015: Escalate refactors that change tests for human approval

## Status
Accepted

## Date
2026-11-13, accepted 2026-12-08

## Context
[ADR-002](ADR-002-change-class-ladder.md) allows policy approval of a low-risk `refactor`, defined as a
rename/extraction without behavior change. Editing tests with the implementation can also change the expected
behavior. The [refactor/test-change plan](../research/2026-11-refactor-class-test-change-plan.md) reports a
code-read gap at `dd2f9e9`: `class_mismatch()` checks docs changes but has no corresponding refactor/test rule.
That is a dated read, not runtime qualification or evidence about current projects' configured risk paths.

Tester fingerprints protect acceptance tests within a task when enabled; they do not establish that ordinary
tests in a later refactor stayed unchanged. The source article is motivation, not measured benefit for this harness.

## Decision
Option B: a refactor that changes a configured test path is not eligible for low-risk policy approval.
Route it through the existing risk/escalation and human approval flow rather than banning legitimate test changes.

- WP1 first counts recent refactor tasks and test changes in this repository and the Triple pilot. If none touched
  tests, report that result and obtain the maintainer's decision before implementation.
- Subject to that go-ahead, extend the existing class-mismatch check to changed paths matching
  `HARNESS_TEST_PATHS` or `HARNESS_ACCEPTANCE_PATHS`. The scope is both sets: the user confirmed all test paths, not
  acceptance-only, on 2026-12-08.
- Report the reason with affected files: `Change-Class refactor doesn't cover a change to tests: <files>`.
  Do not write a low-risk policy approval for that case. Preserve the existing user-approved elevated-risk path.
- Expose the reason in the receipt and suggest `risk:elevated`. Update ADR-002's rule and HOOKS documentation
  only as part of the separately reviewed implementation, keeping this proposal distinct from accepted policy.
- A code-only refactor keeps current risk treatment. Docs and feature classification retain their existing behavior.

The user accepted option B on 2026-12-08, for all test paths (`HARNESS_TEST_PATHS` and `HARNESS_ACCEPTANCE_PATHS`).
Asked "Accept ADR-015, so a refactor that edits tests needs your approval?" on Dev's item about the open harness
plans, Pedro answered "Accept, all test paths". Acceptance is not implementation: the rule is built in its own
reviewed change.

## Alternatives considered
- Keep the current rule: avoids false alarms but can let a policy-approved refactor change its own oracle unseen.
- Forbid all test edits in refactors: prevents valid moves, import fixes and renames that a human can review.
- Cover only acceptance paths: a narrower fallback if the baseline shows excessive noise, but leaves ordinary-test
  changes outside the rule. It needs an explicit scope decision rather than silent narrowing.

## Consequences
- More legitimate refactors may need a person. Measure that cost through WP1 instead of claiming a proven benefit.
- WP3 qualifies code-only refactors, test-changing refactors, docs and feature cases, including approval refusal
  and the receipt reason. Reuse configured path matching rather than introducing another test registry.
- Roll back the risk branch and documentation through review if needed; no stored-state migration is required.
- Tests-as-data formats, mutation testing and oracle validation remain outside this bounded change.

## Implementation note (2026-12-08)
- **Decision.** Pedro was asked "Accept ADR-015, so a refactor that edits tests needs your approval?" and answered
  "Accept, all test paths" on 8 Dec 2026, on Dev's item about the open harness plans. So the rule covers both
  `HARNESS_TEST_PATHS` and `HARNESS_ACCEPTANCE_PATHS`.
- **WP1 baseline.** Read at `origin/main` `705a678`. This repository's history has no task with
  `Change-Class: refactor`: no ref holds a `backbone/specs/` file, and none of its 123 pull requests carries a
  `class:refactor` label. So 0 of 0 refactor tasks touched tests. The Triple pilot was not counted.
- **What was built is narrower than "any changed test path".** The rule counts a test file that the base commit
  already had and the change modified, deleted or moved. A test file the change adds does not count. The judge gate
  requires every acceptance criterion id to appear in a test file, so every task adds or edits one, and the literal
  rule would refuse every policy-approved refactor at finish. The narrowing was decided during implementation. It is
  Pedro's to confirm when he merges the pull request.
- **Where it applies.** At `approve`, for what the working tree already changes since `HEAD`. At finish, for the
  change since the approval's base commit. On the receipt, which lists the reason and suggests `risk:elevated`. The
  gates don't hold back a refactor the user approved; its receipt still lists the reason.
- **Not done.** The diagram `docs/sdlc/3-change-class.svg` and its source still describe only the docs rule in their
  footnote.
