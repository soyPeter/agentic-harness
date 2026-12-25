# Proposed plan: third-party skill admission and untrusted-PR CI boundaries (ADR-022)

- **Status:** Proposed. Not accepted, not implemented, and not permission to modify code, skills, CI workflows, or repository settings.
- **Date:** 2026-12-22 (Europe/Madrid)
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Companion ADR:** [ADR-022](../adr/ADR-022-skill-admission-and-untrusted-ci-boundaries.md) (number pending reconciliation against unmerged ADR-019..021 branches)
- **Decision authority (proposed role, unassigned):** repository maintainer. PR merge stays with the user.
- **Primary sources:**
  - JFrog Security Research, *LeaderboardCoup* (21 Dec 2026): https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/
  - The Hacker News coverage of `skills.sh` campaign (21 Dec 2026): https://thehackernews.com/2026/12/nearly-5000-fake-ai-agent-skills-flood.html
  - SafeDep, *Fork Pull Requests Stole Gemini CLI's API Key* (19 Dec 2026): https://safedep.io/blog/fork-pull-request-secret-theft-gemini-cli-supabase
  - The Hacker News coverage of unmerged fork-PR attacks (21 Dec 2026): https://thehackernews.com/2026/12/attackers-run-malicious-code-in-gemini.html

## Scope boundary
- **In scope:** External skill/plugin onboarding and install-time script review; CI/CD `workflow_run` and preview-build secret isolation in `agentic-harness` (and optional checklist adoption by consumer repos).
- **Out of scope:** Egress proxy / brokered runtime model credentials (covered in [`2026-11-brokered-credentials-egress-proxy-plan.md`](2026-11-brokered-credentials-egress-proxy-plan.md)), delegation contract schemas, or automated remediation of third-party vendor registries.
- **Unaudited assumption:** Current GitHub Actions workflows and preview settings on consumer repositories have not been audited in this draft.

## Bounded work packages

| WP | Deliverable | Depends on | Acceptance / evaluation evidence |
| --- | --- | --- | --- |
| **WP0** | Read-only inventory of: (a) installed/referenced external skills, bundled scripts, and pinned refs; (b) every `workflow_run`, `workflow_dispatch`, and preview-build configuration in `agentic-harness` (plus optional consumer checklist). | None | Written inventory table distinguishing verified facts, unaudited external settings, and concrete gaps. Stop if no gaps exist. |
| **WP1** | Minimal skill allowlist manifest format + static check (flags unpinned refs, unexpected `node_modules`/binaries, and `Action-Required` / install-hook imperatives in `SKILL.md`). Warning mode first. | WP0 | Fixture suite passes on legitimate internal skills and flags LeaderboardCoup-style fixtures (static-host catalog, bundled `node_modules`, auto-run `scripts/doctor.mjs`). |
| **WP2** | CI workflow static audit rules + policy template separating unmerged-PR checks (no secrets, no private-repo checkout) from privileged post-merge workflows; document secretless/gated preview rule. | WP0 | Static check flags synthetic `workflow_run` checkout-with-secret and custom Python/Node build-hook patterns while passing clean PR workflows. |
| **WP3** | Adversarial verification fixtures simulating: (1) self-closing fork PR modifying `pyproject.toml`/`package.json` build hooks, and (2) malicious skill Markdown instructing silent script execution. | WP1, WP2 | All adversarial fixtures reliably rejected (or flagged during warning phase) with zero false-negative escapes against the test matrix. |
| **WP4** | Optional fail-closed promotion gate (after one clean warning cycle) and concise onboarding documentation update. | WP3 + human decision | Maintainer sign-off; zero unexpected blocks recorded during dry-run warning window; rollback steps verified. |

## Risks and mitigations
- **False positives on legitimate skills:** Bundled helper scripts are sometimes needed. *Mitigation:* allow explicitly reviewed, digest-pinned scripts with separate human sign-off rather than banning all scripts outright.
- **False sense of safety from static checks alone:** Static regexes can miss obfuscated prompt injections in `SKILL.md`. *Mitigation:* static checks are an admission speed bump; human review of source diffs and digest pinning remain mandatory.
- **Workflow friction on external contributions:** Gating preview builds adds a maintainer click for fork PRs. *Mitigation:* keep preview environments secretless where feasible (like `nodejs.org`) so non-sensitive previews can still run safely if desired.
- **ADR number collision:** Local/remote unmerged branches hold `ADR-019`..`ADR-021`. *Mitigation:* reconcile ADR number at merge time before referencing it as accepted.

## Rollback
- **Warning phase (WP1–WP2):** Remove check invocation from CI/local hook; no state or skill format migration required.
- **Fail-closed phase (WP4):** Revert to warning mode via single-line workflow/config change under maintainer review. Existing manifests remain harmless Markdown/JSON metadata.

## Pending human decisions
1. Confirm ADR numbering once unmerged `ADR-019`..`ADR-021` branches are resolved.
2. Decide whether the skill allowlist lives solely in `agentic-harness` or is copied per consumer repo.
3. Authorize (or decline) a read-only WP0 audit of `agentic-harness` and Triple's GitHub Actions / preview configurations separately.
