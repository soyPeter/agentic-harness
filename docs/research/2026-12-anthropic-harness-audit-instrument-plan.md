# Proposed plan: use Anthropic's harness and prompt audits as the model-change review instrument

- **Status:** Proposed. Not accepted, not implemented, and not permission to edit any agent, skill, hook or rule.
- **Date:** 2026-12-09 (Europe/Madrid).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-12-anthropic-harness-audit-instrument-plan.md`. The decision is recorded in [ADR-018](../adr/ADR-018-model-change-review-instrument.md).
- **Related:** [ADR-012](../adr/ADR-012-model-change-instruction-review.md) and its [plan](2026-11-model-change-instruction-review-plan.md); [ADR-009](../adr/ADR-009-delegation-contracts-qualification.md); KB notes `60-AI/Research/ai-Instruction-Carryover-Fable-5-2-Prompting-2026-11.md` and `60-AI/Research/ai-Unhobbling-Agent-Harnesses-Anthropic-2026-12.md`.

## Evidence and baseline

- **Primary, vendor:** Anthropic, [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) (Lance Martin, 8 December 2026). It lists nine anti-patterns: verification rituals, redundant review steps, reasoning scaffolds, fixed process guidance, narrow tools, mis-calibrated sub-agents, undersized token budgets, no sense of time and boosters.
- **Primary, vendor:** the `claude-api` skill in [anthropics/skills](https://github.com/anthropics/skills/tree/main/skills/claude-api) at commit `c82f95bc` (4 December 2026). `shared/harness-audit.md` (groups H1 to H4, a keep list, a report, a proposed diff and a verify step) and `shared/prompt-audit.md` (groups 1 to 4). Run as `/claude-api harness-audit` and `/claude-api prompt-audit`, or `/doctor prompt-audit` for Claude Code instruction files.
- **How much to trust the numbers:** the cost figures (+23% for a verification ritual, +89% for a reviewer on every tool call, +55% for mandatory delegation, +11% for a booster, a 6,000-token budget resolving 41% of late tickets against 100% at 40,000, and about 23% saved by the audits) come from Anthropic's toy support-desk benchmark. Anthropic says it planted the anti-patterns itself and calls the result illustrative. They motivate a test on this harness. They do not set a threshold.
- **The audits protect what this harness relies on.** Their keep list leaves permission gates, safety reviewers, deterministic checks, checks against written criteria and exact scripts for fragile operations in place, and `agent-design.md` keeps dedicated tools for security boundaries.
- **Not done:** I did not run either audit. They need a Claude session in the harness repository. The table below is a manual read of `origin/main` `705a678` against the same checklist.

## Audit of the harness against the checklist

Read at `origin/main` `705a678` (after PR #123). "By design" means the pattern is present and tied to a gate this harness documents.

| Anti-pattern | Status | Evidence |
|---|---|---|
| Verification rituals | Clean | No "double-check", "be careful" or "re-verify" lines in `payload/owned/.claude/agents/*.md`, `payload/owned/AGENTS.md` or `payload/owned/backbone/8-WORKFLOW.md`. The judge and griller check work against written criteria (REQ and AC ids), which the skill keeps. One framing line in `judge.md` ("A wrong pass ships a defect") is the only pressure text. |
| Redundant review steps | Partial | Review runs on finished work, not on each tool call: one judge round, then three reviewer lenses in parallel (`HOOKS.md`, "review"). All run on `model: inherit` at `effort: high`, the same tier as the implementer. The cost of the judge, three lenses, the debugger and the griller per task is not measured. The cost ledger `.git/harness/costs/task-<id>.jsonl` makes it measurable. |
| Reasoning scaffolds | Clean | No think tags, no think tool, no required todo tool in any role file, the workflow or AGENTS.md. |
| Fixed process guidance | Affected, by design | A five-phase pipeline (`AGENTS.md` section 3), a 13-step loop (`8-WORKFLOW.md`), `harness.py next` naming the step, and a skill gate that refuses edits until routed skills are loaded (`HARNESS_SKILL_GATE`, added 5 October 2026 in `d89dcf6`). The spec approval and judge gates match the skill's keep conditions (a person decides, an audited process). The skill gate forces precautionary reads and has no recorded failure in its commit. It is the best removal candidate to measure. |
| Narrow tools | Clean | The harness defines no tools. Role `tools:` lists and `backbone/tools.conf` contracts classify built-in and MCP tools as read, write, exec, network or agent. That is a permission boundary, which the skill keeps. A tool with no contract is refused in autonomous mode, which the skill might tag as a blanket approval rule. Flag it, do not remove it. |
| Mis-calibrated sub-agents | Affected, by design | Ten fixed role agents by kind of work. `HARNESS_ORCHESTRATOR_SCOPE` makes the main session unable to edit specs, ADRs or code, so delegation is mandatory (added 9 October 2026 in `c30667f`). Each agent starts with a fresh context and a self-contained request. Write scopes and an independent judge are permission and independence reasons the skill keeps. Analyst, architect, tester, scribe and deliverer are process splits with no stated permission reason. The skill's fix is a measured end-to-end comparison, one fold at a time. |
| Undersized token budgets | Clean | `HARNESS_RUN_MAX_COST` and `HARNESS_TASK_BUDGET_USD` default to empty (no cap). `HARNESS_RUN_TASK_TIMEOUT` is 3600 s. No countdown is shown to any model. `HARNESS_JUDGE_MAX_ROUNDS` is 2, and `AGENTS.md` section 4 states it. |
| Hidden run limits | Partial | The cost caps and the task timeout end a run without the model seeing them. The skill reports this as a measure item, with the share of runs that hit each cap. |
| No sense of time | Affected, low | No role is told the date or the elapsed time. Unattended runs (`run`, `orca`) have a 3600 s task timeout enforced in the container, and a judge hook timeout of 1200 s. No latency target is named in the repository, so the skill's trigger (a latency target, or long runs with sub-agents) holds only for Orca runs. |
| Boosters | Clean | No emphasis words in role files or skills. The 36 matches for MUST, NEVER, ALWAYS, CRITICAL and IMPORTANT in `payload` are the section name "NEVER DO" in `4-KNOWLEDGE.md`, referenced by the roles. |
| Report tool for unattended runs (skill extra) | Covered | `harness.py escalate` writes `backbone/escalations.md`, resolved by the user. |
| Denial wording (skill extra) | Partial, keep | Refusal text tells the agent to stop, not to rephrase, and to tell the user (`harness.py`, near line 7620). In autonomous runs nobody answers, but the harness escalates. The wording has a recorded reason: in a supervised pilot, agents retried refused commands in another spelling and named 10 of 14 permission denials in their final messages (CHANGELOG, Unreleased). Keep it. |
| Per-model settings | Measure | `effort: high` on 8 of 10 roles, `medium` on the deliverer, the scribe on `haiku` with no effort set. `model: inherit` elsewhere. No record of a sweep on the current model. ADR-012 WP1 covers this. |

Conflict check against existing ADRs:

- **ADR-002 (change-class ladder, human PR merge) and ADR-007 (evidence closed loop)** build on locked specs, independent judging and fixed gates. They match the audit's keep list, so no conflict arises, but they put the fixed-process and sub-agent findings out of reach of a quick rewrite.
- **Tool contracts against "general tools".** The blog says to give Claude general tools and avoid overlapping single-purpose tools, but also keeps narrow tools that enforce a boundary. `tools.conf` is a boundary list, so the two agree.
- **ADR-009 (add mechanisms only for demonstrated gaps)** agrees with the audit's "an audit that finds nothing should change nothing". It rules out acting on the table above without a measurement.
- **ADR-012 (Proposed)** is the closest. Its checklist covers prompt token budgets, thinking limits, delegation pushes and ownership claims. It does not cover hidden run limits, review-stage cost, a clock, the skill gate or mandatory delegation.

## Options

| Option | Benefit | Cost or risk |
|---|---|---|
| A. Keep ADR-012 WP3 as written | Vendor-neutral. Checks Claude and OpenCode drift | Two checks only. Misses the patterns in the table |
| B. Run Anthropic's audits read-only on a model change, and cut WP3 to the drift check | Much wider checklist from the model's own vendor. Nothing to maintain | Covers Claude routes only. Needs a Claude session. The vendor sets the checklist |
| C. B plus a pinned copy of the skill | Reproducible, offline | About 3 MB of vendor text that dates quickly. Weakens vendor neutrality |
| D. Act on the audit now | Fast | Changes gates with no measurement. Against ADR-009 and ADR-012 |

**Proposed: B.** A stays the fallback.

## Work packages

| WP | Scope | Depends on | Acceptance |
|---|---|---|---|
| WP1 Baseline | As ADR-012 WP1, plus: cost per task for judge, three reviewers and debugger, the share of runs that end on a cost or time cap, effort per role | none | A results table in `docs/research`. No code change |
| WP2 Checklist | As ADR-012 WP2, with four added items: hidden run limits, review-stage cost, forced delegation and the skill gate, and a clock for unattended runs | WP1 | Text only. Gates unchanged |
| WP3 Instrument | Under B or C, a runbook of three lines (which audit, which paths, where reports are kept). Keep only the Claude and OpenCode drift check from ADR-012 WP3 | WP2 | The runbook and a fixture test for the drift check. No payload change |
| WP4 Run on a real model change | Run both audits and the WP1 set on the old and new model. A person decides each edit | WP1 to WP3, a real model change | Reports, results table, and the decision per rule |

## Guardrails

- Never weaken human merge, spec approval, the judge gate, risk escalation, secrets rules or refusal handling through this plan.
- Audit reports are advice. They never block, edit or activate anything.
- Vendor numbers are context only. Decisions use WP1 and WP4.

## Risks and rollback

- **Risk:** the audits flag the pipeline itself (fixed process, fixed roles) and the report reads as a case for removal. Mitigation: the keep list and ADR-002 and ADR-007 apply, and each fold is a separate measured change.
- **Risk:** the eval set is too small to show a difference. Mitigation: report no signal and stop at WP2.
- **Rollback:** documents only. Revert the commits.

## Decisions needed (human)

1. Choose A, B, C or D for the instrument (ADR-018).
2. Whether the skill gate and forced delegation go into the WP1 measure list now, or wait for a failure.
3. Whether a clock for unattended Orca runs is worth testing before the next model change.
