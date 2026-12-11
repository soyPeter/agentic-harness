# Proposed plan: architecture fitness functions for the harness (CI re-check of guardrails, a TypeScript architecture option, linked gates)

- **Status:** Proposed. Not authorised for implementation. No ADR yet; an ADR is only needed if WP1 changes what `verify` enforces (see Decisions).
- **Date:** 2026-12-11 (Europe/Madrid).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-12-architecture-fitness-functions-plan.md`.
- **Decision authority (proposed role, unassigned):** repository maintainer; PR merge stays with the user as today.
- **Related:** `payload/owned/backbone/HOOKS.md` (guardrails, protected files); `docs/enforcement.md`; `.github/workflows/harness-verify.yml`; `backbone/templates/adr.md` and the pending branch `soyPeter/adr-template-decision-audit-2026-12-10` (decision audit). Research note: `peter/10-Architecture/Research/arch-Fitness-Functions-Research-Triple-Harness-2026-12.md` in `soyPeter/knowledge-base`.

## Evidence and baseline

Read at `origin/main` `6fa2a4a`. Code read, not executed, except where stated.

### What exists

- **Guardrails are write-time and commit-time sensors.** `payload/owned/scripts/harness/guardrails.core.conf` has 15 rules in the format `<block|warn> | <path regex or @bash> | <content regex> | <message>`. `RULE_FILES` (`harness.py` L125) loads the core file and `backbone/guardrails.conf`. Claude Code hooks refuse a matching edit, and `git_pre_commit` (L14112) refuses a matching commit.
- **Packs carry rules.** `catalog/quarkus/options/hexagonal-layers/guardrails.conf` (3 rules) and `catalog/jdbi/options/hexagonal-layers/guardrails.conf` (1 rule) keep the domain framework-free and the application layer off infrastructure. `catalog/triple/options/disputes-pci/guardrails.conf` has 11 rules that park auth, billing, PAN, migrations, PCI evidence and secrets. `catalog/typescript/guardrails.conf` has 2 rules and no layer rule.
- **Drift is visible on demand.** `scan()` (L1344) lists rule violations already present in tracked files. `report --rules` lists rules that never fire.
- **The verifier is protected from the pull request.** `harness-verify.yml` takes the verifier from the base branch or a pin, so a PR cannot change the check that judges it. Changes to the harness or to user-only settings fail unless a maintainer adds the `harness-change-approved` label. `HOOKS.md` L500 describes a snapshot of `backbone/`, `scripts/harness/`, `.claude/`, `AGENTS.md` and `CLAUDE.md` with `tamper` logging in autonomous mode.
- **Project commands run as sensors.** `HARNESS_TEST_CMD` and `HARNESS_BUILD_CMD` are run by the judge recorder and by pre-commit.

### The gaps

1. **CI `verify` does not re-run guardrails.** `verify_changes` (L5192) and `harness-verify.yml` have no guardrail or `scan` step (code read). A commit made with hooks skipped can pass CI with a line a `block` rule would have refused. The enforcement docs call CI the hard floor, so this is a mismatch between the docs and the code. **Confirm in WP0 by running it.**
2. **Layer rules exist for JVM packs only.** A regex rule sees one file's added lines. It cannot see transitive imports or cycles. The TypeScript pack, used by the Disputes pilot, has no architecture option.
3. **Gates are manual checks.** The decision audit adds a failure threshold, a stress case and decision gates to ADRs and RFCs. Nothing links a gate to the command that tests it.
4. **Rule rot is invisible until someone runs `report --rules`.** Project rules have no fixture that proves they can fire. Pack rules do (`tests/run-tests.sh`).
5. **Project architecture tests, baselines and thresholds are outside the protected set.** The base-branch verifier protects the harness. It does not stop an agent from loosening a project's own architecture test in the same PR. Role write scopes may cover part of this; WP0 checks.

### External evidence, and its limits

Primary tool docs: ArchUnit user guide sections 8.6 (freezing) and 10.4 (fail on empty should), dependency-cruiser `--baseline`, import-linter `unmatched_ignore_imports_alerting`. Practitioner sources: Böckeler, "Harness engineering for coding agent users" (martinfowler.com, 2 Apr 2026); Niessen, "Fitness functions for AI-generated code" (archunit.net, 20 Aug 2026; the site sells an enterprise product). No controlled study shows that these checks improve agent output. Treat the case as engineering logic plus practitioner reports.

## Problem

The harness enforces its workflow through gates every path shares. Guardrails are the exception: they are strong at write time and commit time, and absent at the one point the docs call the floor. For TypeScript projects there is no structure check at all, and the gates a human writes in an ADR stay prose.

## Options

| Option | Benefit | Cost / risk |
|---|---|---|
| A. Do nothing; rely on hooks | No change | A skipped hook passes CI. TypeScript pilots have no structure sensor |
| B. Re-check guardrails in CI on added lines, add a TypeScript architecture option, link ADR gates to commands (recommended) | Closes the verified gap. Reuses `load_rules()` and the pack mechanism | CI time and a false-positive risk on old lines; pack scope creep |
| C. Run `scan` (whole tree) in CI as a blocking check | Catches all drift | Old violations block every PR. Needs a baseline and a ratchet first |
| D. Build a generic architecture-rule engine inside the harness | One rule language | Duplicates dependency-cruiser, ArchUnit and import-linter. High cost. Rejected |

**Proposed: B**, with C as a later step once a baseline file exists.

## Proposed behaviour (B)

1. **Guardrail re-check in `verify`.** For the commit range under check, evaluate `block` rules against added lines, using the rules from the base branch or the pin (never the PR's copy). A hit fails `verify` with the rule message and `path:line`. `warn` rules are printed and do not fail. A PR that changes `backbone/guardrails.conf` already needs the label.
2. **Added lines only.** Existing violations are not re-reported, so the check starts quiet. A separate scheduled `scan` job may report drift (option C) and is not blocking.
3. **TypeScript architecture option** `catalog/typescript/options/dependency-cruiser/`. Installs a starter `.dependency-cruiser.cjs` with rules at severity `warn`, a `check:architecture` script suggestion, and a guardrail `warn` rule that tells the agent to run it. The project sets `HARNESS_TEST_CMD` or a CI step to run it. Baseline file: `.dependency-cruiser-known-violations.json`. The option states plainly that transitive-reachability rules can give false positives.
4. **Decision gates link to checks.** The ADR and RFC templates get an optional `Check:` line per gate. It names a command, a test path or a dashboard. A gate with no check says `Check: manual`. `doctor` may warn about a gate with neither.
5. **Rule fixtures.** A project rule may carry a fixture file (`backbone/guardrail-fixtures/`) with one passing and one failing sample. `doctor` warns for a rule with no fixture and for a rule with zero hits in the last N logged sessions.

## Work packages

| WP | Scope | Depends on | Acceptance / evidence |
|---|---|---|---|
| WP0 Audit | Reproduce gap 1 on a fixture repo: commit a line a `block` rule refuses with hooks skipped, run `verify --range`. Check how `verify` gets its rules (base or head). Check whether role write scopes already limit edits to project architecture tests. Count how many existing project rules have fixtures. | none | Findings note with commands and outputs at a pinned commit. If `verify` already re-checks guardrails, stop WP1 |
| WP1 CI guardrail re-check | Evaluate `block` rules on added lines in `verify_changes`; add tests in `tests/run-tests.sh` for a block hit, a warn hit, a hit on a removed line (no failure) and a PR that edits the rules (labelled and unlabelled) | WP0 | A commit with hooks skipped and a `block` hit fails `verify`. The same commit with the rule text unchanged on old lines passes. CHANGELOG and `docs/enforcement.md` updated |
| WP2 TypeScript option | Pack with starter config, docs, a test that the pack installs and renders. Dogfood once on a copy of the Disputes layout (the measured baseline there: 12 `lib` to `components` edges, 2 `components` to `app` edges, 40 cycles) | WP0 | `harness.py` option install works. Starter config runs with 0 errors and the known warnings on the Disputes copy |
| WP3 Gate links | `Check:` line in `backbone/templates/adr.md` and the RFC template, after the decision-audit branch merges; `doctor` warning | the decision-audit branch merged | Template renders. `doctor` flags a gate with no `Check:` line |
| WP4 Rule fixtures | Fixture format, `doctor` warning, docs | WP0 | A rule with no fixture produces a warning. A fixture that fails to trigger its rule produces an error |

Out of scope: a new rule engine (option D), a blocking whole-tree `scan` (option C), changes to approval, judge or merge, edits to Triple repositories.

## Decision gates

| Gate | Failure threshold | Stress case | Check |
|---|---|---|---|
| Ship WP1 | More than 1 false-positive block in 20 consecutive real PRs on a pilot repo, or CI time up by more than 10% | A PR that adds 5,000 lines in one file | `tests/run-tests.sh` cases; a measured run on the pilot |
| Keep the TypeScript option | The starter config produces more than 10% warnings the maintainer judges not useful on the Disputes copy | A repo with a monorepo layout and path aliases | Manual review of a dry run, with the baseline file in the PR |
| Promote `warn` to `block` in any pack | Any false positive in two releases | A generated or vendored directory | `report --rules` hit list |

## Risks and rollback

- **False positives on added lines.** A regex rule may fire on a comment or a test fixture. Mitigation: the same path scoping the hook already uses. Rollback: ship the CI step as warn-only for one release, then make it block.
- **Rules read from the wrong ref.** If `verify` read the PR's rules, a PR could weaken them. WP0 must show which ref is used; the design requires base or pin.
- **Scope creep in the TypeScript option.** Keep it to starter rules and docs. The project owns its config.
- **Prose gates linked to nothing.** `Check: manual` is allowed. The goal is visibility, not a rule that every gate is automated.

## Decisions for the maintainer

1. Approve WP0 only, or WP0 and WP1. Recommendation: WP0 now, WP1 only if the gap is confirmed.
2. Should the CI guardrail re-check ship warn-only for one release? Recommendation: yes.
3. Should the TypeScript option live in the catalog (first-party) or stay a documented recipe? Recommendation: catalog, because the Disputes pilot is the first user.
