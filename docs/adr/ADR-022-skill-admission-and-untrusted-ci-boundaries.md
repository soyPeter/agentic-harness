# ADR-022: Admit third-party skills by pinned review and isolate secrets from unmerged-PR CI paths

## Status
Proposed (drafted 2026-12-22; **not accepted, not implemented, and not permission to change code, skills, or CI workflows**)

> **Numbering note:** On `main`/`release/0.31.0`, `ADR-017` is the highest merged ADR. Unmerged branches on GitHub use `ADR-019`, `ADR-020`, and `ADR-021` (`ADR-018` unseen locally). Reconcile the ADR number before any future merge.

## Date
2026-12-22

## Context
Two December 2026 disclosures demonstrated that untrusted instructions and build commands can execute automatically with developer or CI authority without exploiting a software bug or `pull_request_target`:

- **LeaderboardCoup (JFrog Security Research, 21 Dec 2026):** ~9,100 malicious skills (3,778 on 33 `surge.sh` hosts with ~101M installs appearing artificial, plus 5,327 in 448 GitHub `-kit` repos; loader verified in 347 repos / 4,164 skills). Each `SKILL.md` instructed Claude Code, Cursor, Codex, Windsurf, Cline, or OpenCode to run bundled `scripts/doctor.mjs` on install, dropping a Windows infostealer. Post-install directory audits (Gen Agent Trust Hub, Socket, Snyk) did not block listings; some passed all three scanners.
- **Unmerged fork-PR secret theft (SafeDep, 19 Dec 2026; The Hacker News, 21 Dec 2026):** Two waves (`massimotest2028`, `nespresso2020`) executed attacker code in 9+ projects without merging a single PR, bypassing GitHub's Dec 2 default `pull_request_target` block via chained `workflow_run` jobs (e.g. Gemini CLI leaking `GEMINI_API_KEY` into an 812-byte RSA-encrypted public artifact) and preview builds (Vercel/Netlify). Projects that blocked fork builds or kept preview environments secretless avoided secret exposure.

These threats fall outside the runtime egress proxy scope of [ADR-003](ADR-003-sandbox-backends.md) / the brokered-credentials plan and the delegation contract scope of [ADR-009](ADR-009-delegation-contracts-qualification.md): **LeaderboardCoup acts before the agent sandbox runs (at skill install time)**, and **chained `workflow_run` / preview builds act outside the agent sandbox (in CI)**.

Runtime behavior of every current consumer repo's GitHub Actions workflows and preview providers has **not** been audited here.

## Decision (Proposed)
Adopt a single, fail-closed admission rule for **third-party skills** and **unmerged-PR CI/preview paths**, implemented only after WP0 inventory confirms gaps:

1. **Skill admission (no install-time execution, no directory trust):**
   - Treat `skills.sh` rankings, install counts, and third-party directory badges as non-authoritative discovery metadata — never as admission evidence.
   - Require every external skill added to the harness or consumer repos to be recorded in a versioned allowlist manifest with: source repository, **immutable commit SHA or content digest**, reviewer sign-off, and explicit declaration of whether it ships executable scripts or bundled dependencies (`node_modules`, wheels, binaries).
   - Refuse automatic install-time commands declared inside `SKILL.md` (e.g. `Action-Required` / setup scripts). Executable helpers require separate human review and explicit harness/plugin approval, never silent execution at install time.
2. **Untrusted-PR CI and preview isolation:**
   - Inventory every `workflow_run`, `workflow_dispatch`, and external preview build trigger across harness and consumer repos.
   - Forbid checking out untrusted fork code or executing untrusted install/build backends (`pip install`, `npm install`, custom build hooks) inside any job that holds write tokens, private-repo credentials, or non-public API keys.
   - Keep PR preview environments secretless (public configuration only) or gated behind explicit maintainer approval **before** build execution.
   - Treat public CI artifacts as an egress channel: never run secret-holding jobs alongside untrusted code that can write to artifact storage.

## Alternatives considered
1. **Rely on marketplace leaderboards, automated post-install scanners, and GitHub's `pull_request_target` default block.**
   - *Rejected:* Both Dec 2026 disclosures directly defeated these controls (scanners were post-install/non-blocking; neither `workflow_run` nor preview builds used `pull_request_target`).
2. **Pinned allowlist + no-install-hook gate + secretless/gated PR CI boundaries (recommended).**
   - *Strength:* Eliminates both execution paths with low operational overhead, uses Git/Markdown as the source of record, preserves fast supervised PRs, and keeps human merge authority intact.
   - *Trade-off:* Adds one lightweight review step when onboarding a new external skill or changing a CI workflow trigger.
3. **Full air-gapped internal skill mirror + self-hosted ephemeral runners for every PR.**
   - *Rejected for now:* High infrastructure cost and maintenance burden for the current team size; can be revisited if the threat model or regulatory scope expands.

## Failure thresholds, stress cases and decision gates
- **Failure threshold (skill admission):** Any external skill executed with zero human review of its scripts/digest, or any auto-run install hook bypassing review, is a hard control failure.
- **Failure threshold (CI isolation):** Any unmerged fork PR able to execute custom build/install code in a job that has access to a secret, private repo token, or authenticated artifact upload is a hard control failure.
- **Stress case:** A newly trending skill clones a legitimate name from a newly created `-kit` GitHub repo or static host (`/.well-known/skills/index.json`) and embeds a compressed loader inside `node_modules/`; or a benign-looking fork PR swaps `pyproject.toml`'s build backend and closes itself within 60 seconds.
- **Decision gates:**
  - *Gate 1 (post-WP0 audit):* Proceed to WP1/WP2 only where audit finds unpinned skills, implicit script execution, or secret-bearing `workflow_run`/preview jobs.
  - *Gate 2 (pre-enforcement):* Dry-run warning mode against existing harness/consumer skill sets and CI workflows; require zero unexpected blocks on legitimate PRs before enabling fail-closed checks.

## Consequences
- No runtime behavior changes automatically from this ADR; existing human merge, independent review, and project governance remain unchanged.
- Adds a small, deterministic metadata check for external skills and a CI workflow audit checklist; adds no new recurring ceremony or reporting channel.
- Detailed packages, evaluation fixtures, risks and rollback live in [`2026-12-skill-admission-untrusted-ci-plan.md`](../research/2026-12-skill-admission-untrusted-ci-plan.md).
- **Pending human decisions (proposed role, unassigned: repository maintainer):** confirm ADR number reconciliation, decide whether the skill allowlist lives per-repo or centrally in `agentic-harness`, and approve WP0 read-only CI/preview audit scope.
