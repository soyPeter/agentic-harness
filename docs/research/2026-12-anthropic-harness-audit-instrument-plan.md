# Proposed plan: use Anthropic's harness and prompt audits as the model-change review instrument

- **Status:** Proposed. Not accepted, not implemented, and not permission to edit any agent, skill, hook or rule.
- **Date:** 2026-12-09 (Europe/Madrid).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-12-anthropic-harness-audit-instrument-plan.md`. The decision is recorded in [ADR-018](../adr/ADR-018-model-change-review-instrument.md).
- **Related:** [ADR-012](../adr/ADR-012-model-change-instruction-review.md) and its [plan](2026-11-model-change-instruction-review-plan.md); [ADR-009](../adr/ADR-009-delegation-contracts-qualification.md); KB notes `60-AI/Research/ai-Instruction-Carryover-Fable-5-2-Prompting-2026-11.md` and `60-AI/Research/ai-Unhobbling-Agent-Harnesses-Anthropic-2026-12.md`, and the update in `20-Platform/Research/SDD/plt-SDD-Warp-Software-Factory-2026-11.md` (2026-12-09).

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
| WP1 Baseline | As ADR-012 WP1 (inputs first: see WP1a below), plus: cost per task for judge, three reviewers and debugger, the share of runs that end on a cost or time cap, effort per role | none | A results table in `docs/research`. No code change |
| WP1a Capture inputs | Tag run events with the model, the effort setting per role, the harness version and a fingerprint of the instruction files. Keep the run transcripts for the length of WP1 and WP4 | none | A task's events show what produced it. A fixture test covers the tag. No gate changes |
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

## Addendum 2026-12-09: what the harness records, and whether scorers fit WP1

- **Status:** Proposed amendment to this plan. It is not a new ADR, because it only affects WP1 and WP4 of work Pedro already accepted on 2026-11-10 (ADR-012, option C). Not permission to change code.
- **Trigger:** Zach Lloyd (Warp), "Using LLM-as-a-judge to score and improve your software factory", 8 December 2026, and Warp's docs and scorer rubrics. Warp sells the product, and its articles give no accuracy figure for its judges. The KB note says what I read and what I did not.

### What Warp proposes, in short

Keep full agent traces. Define scorers with one question each and a fixed set of labels. Sample runs, score them on a schedule and chart pass rates next to DORA numbers. Let an observer agent propose changes from repeated failures. Use the same scorers to compare model configurations.

### What the harness keeps today

Read at `origin/main` `705a678`.

| Question | Answer | Evidence |
|---|---|---|
| Is a full trace kept? | No. Events record metadata: edit paths without content, context reads, skills loaded, test runs, refusals, verdicts, run attempts. Each `run` session log is the CLI's final JSON result, with cost and turn count. The tool-call transcript stays with the agent CLI, and the harness reads at most its last 8 MiB for the denial sweep and copies none | `payload/owned/backbone/HOOKS.md` (events section); `harness.py` `session_usage` (line 10714), `TRANSCRIPT_TAIL` (line 7682) |
| How long do transcripts last? | Claude Code deletes them after `cleanupPeriodDays`, 30 days by default (vendor setting, checked in public guides citing its docs). `~/.claude/settings.json` on Estix sets no value. The oldest transcript on Estix is dated 9 October 2026, so they survive today, but no setting makes sure of it | Estix read-only check on 2026-12-09 |
| Are Codex and OpenCode transcripts kept or read? | The sweep skips them. Their `run` logs are JSON lines, read only for cost and turns | `HOOKS.md` (Codex and OpenCode paragraph); `session_usage` |
| Can events be split by model or by instruction version? | No. An event carries `at`, `kind`, `v` (the event contract version), the task, and in a hook the session and agent. There is no model, effort, harness version or instruction hash | `harness.py` `log_event` (line 7641) |
| Is there a scorer, a sample or a trend? | No scorer or sample. `report [--days N]` gives first-pass judge rate, claimed passes overturned, median start-to-finish time, cost and escalations per finished task, and refusals by gate and rule. The only comparison is by date window | `harness.py` `report_events` (line 11536), `report_command` (line 11730) |
| Is there an observer step? | A deterministic one. `report` lists "harness candidates": the same refusal in 3 or more tasks, the same judge failure in 2 or more, the same escalation kind in 2 or more. It points at a fix and changes nothing | `HOOKS.md` (report section) |
| Is `eval replay` run in CI? | No. ADR-002 lists CI replay, state-dependent replay and model-based replay as left for later. Replay covers the deterministic gates only. I could not find a "TRO-25" reference in the repository, so I did not check that finding | `docs/adr/ADR-002-change-class-ladder.md` ("Left for later"); `docs/adr/ADR-007-evidence-closed-loop.md` (replay and shadow marked as a gap) |

### The gap, with evidence

ADR-012 WP1 asks for per-role counts of early stops, unneeded approval asks, retries after a transient tool error, and tokens, on 5 to 10 fixture tasks. WP4 asks for the same on the old and new model. The log cannot give either:

1. None of those counts is an event, and the run log holds cost and turns only. They have to be read from transcripts.
2. Transcripts are not kept by the harness. Retention is the CLI's setting, and the Estix settings leave it at the default.
3. Nothing in the log says which model or instruction version produced a task. After a model change, WP4 could only compare by date.

This is a gap in the measurement ADR-012 already accepted. It is not a gap in any gate. ADR-009 asks for evidence before adding a mechanism, and this has it: items 1 to 3 above, read from code. The size of the fix is small: a few fields on `run-session` events and a retention decision.

### Does a scorer-based baseline fit WP1 better?

Partly. Warp's rubric design fits our questions. "Retries after a transient error" is close to its efficiency scorer's "flailing" and "retrying a failing approach unchanged". "Unneeded approval asks" is close to its procedure scorer, which judges only rules that came into scope. Its habits are worth copying: one question per scorer, a fixed set of labels, an "insufficient evidence" label, an explicit out-of-scope list, and a reason that names a fixable cause.

An LLM judge adds little to a baseline of 5 to 10 tasks. A person can read all of them, and a person's read is the check Warp's own docs ask you to run against a judge before trusting it. A scorer pays off when the volume is higher than anyone can read, for example across every `run` session after WP4. A judge also needs the evidence already named in this plan: transcripts, and a model tag to compare by.

| Option | What it means | Benefit | Cost or risk |
|---|---|---|---|
| E. Manual read only | WP1 as written. A person reads the transcripts that still exist | No new work | Transcripts may be gone. No model tag, so WP4 compares by date. The counts are not repeatable |
| F. E plus WP1a, with a written scoring sheet | Add the run tags and a retention decision. Write the WP1 counts as a small sheet in Warp's rubric format (labels, out-of-scope, insufficient evidence, reason). A person fills it in | The baseline can be repeated at WP4 and compared by model. Small change | One new tag set to maintain. Transcript retention has a disk and secrets cost |
| G. F plus report-only LLM scorers | Run judges over the transcripts and compare them with the manual sheet | Repeatable at scale, and gives trend lines | Judge cost. The judge must first agree with the manual read. Judges have style biases. A score must never reach a gate (ADR-007) |

**Proposed: F.** G stays a later step, taken only if F shows the manual read does not scale, and only once a judge agrees with the manual sheet on the WP1 tasks.

### Transcript retention (a decision for Pedro)

- **R1.** Set `cleanupPeriodDays` high on the machine that runs WP1 and WP4. It is a one-line settings change on Pedro's machine, and it helps every other use of those transcripts. It keeps more plaintext on disk.
- **R2.** Copy transcripts into `.git/harness/` at the end of each session. It works for any CLI, and it makes the harness own a second store of text that may hold secrets. It needs the same redaction care as events.
- **R3.** Keep the current behavior and accept that transcripts may be gone when WP4 comes.

Proposed: R1 for WP1 and WP4. Revisit R2 if G is ever taken.

### Guardrails for this addendum

- No score ever feeds a gate, a verdict or an approval. ADR-007 already says this.
- The tags are records. They change no behavior.
- A scorer, if built, is read-only and reports. Nothing in this addendum is implemented.

### Added decisions needed (human)

4. Choose E, F or G for the WP1 method. Proposed: F.
5. Choose R1, R2 or R3 for transcript retention. Proposed: R1.
