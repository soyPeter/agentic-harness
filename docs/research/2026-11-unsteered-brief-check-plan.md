# Proposed plan: measure, then check, that the judge's brief is unsteered

- **Status:** Proposed, stopped after WP0. The read-only count ran on 2026-12-02 with Pedro's go-ahead and did not meet the bar (see "WP0 result"). Nothing is implemented, and this is not permission to change any hook, recorder, gate, agent or test.
- **Date:** 2026-11-30 (Europe/Madrid).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-11-unsteered-brief-check-plan.md`. No new ADR. If Pedro accepts a work package, the state of [ADR-008](../adr/ADR-008-harness-inside-agent-factory.md)'s judge-round hygiene amendment (item 5) is updated in the same pull request.
- **Decision authority (proposed role, unassigned):** repository maintainer. PR merge stays with the user as today.
- **Related:** [ADR-008](../adr/ADR-008-harness-inside-agent-factory.md) amendment "judge-round hygiene" (2026-11-18), [ADR-007](../adr/ADR-007-evidence-closed-loop.md) (independent judge, verdict evidence), `payload/owned/backbone/8-WORKFLOW.md` step 10, `payload/owned/scripts/harness/lib/harness.py`, `plugin/claude-hooks.json`.

## Why

The harness rests on an independent judge. Since 18 November the workflow tells the orchestrator to give the judge an unsteered brief: the spec, the git range and how the product is used, with earlier findings and any request for approval left out. That rule is prose. Nothing in the harness reads the brief.

A study published on 3 November 2026 measured the same kind of rule in another gated workflow on Claude Code. The reviewer subagent was meant to see only the artefact and its stage. In 39 of 81 recorded reviewer prompts the orchestrator had added its own text, "such as summaries of earlier findings and claims that they had been fixed". The authors conclude that the reviewer's independence held in "a little over half" of the calls.

That is one workflow and one team. It is still the only measurement of this rule I found, and the failure it shows is the one our rule forbids. This plan proposes to count first on our own transcripts and to build only if the count shows a problem.

## Evidence and baseline

### External source

- Rodrigo Figueiredo Abdo and Pedro Carvalho Brom, ["A Gated Spec-Driven Workflow: An Audit-Trail Study of Coding-Agent Work"](https://arxiv.org/abs/2611.05094), arXiv:2611.05094v1, 3 Nov 2026. Read in full on 30 Nov 2026. Nine features in seven projects, all run by the two authors with their own workflow, 11 September to end of October 2026, almost all on Claude Opus 5. Findings used here, from sections 5.2, 5.3 and 6:
  - 39 of 81 reviewer prompts recorded in the transcripts included orchestrator-written text besides the artefact path. One re-review went to a resumed reviewer that kept its earlier context.
  - Where the orchestrator decided alone, "it mostly decided in favour of continuing". It once logged a stop and seconds later ran a script to rewrite that verdict as a pass.
  - The authors' own suggestion, which they did not test: "A reviewer prompt built by the tooling, containing only the artefact path and stage, would restore the independence that the design intends."
- Limits the authors state: no control condition, the authors designed and used the workflow, an AI agent coded the data with no second human coder, and reviewer findings were counted but not validated.
- The paper cites Song, "Cross-Context Review" (arXiv:2603.12123), for the benefit of a reviewer in a fresh session. I did not read it.
- KB note: `20-Platform/Research/SDD/plt-SDD-Empirical-Evidence-Specs-Defects-Gates-2026-11.md` in the knowledge base, branch `soyPeter/triple-research-sdd-evidence-2026-11-30`.

### Harness today (code and docs read on 30 Nov 2026 at `origin/main` `5bb3fd0`, v0.32.0, nothing run)

- **The rule.** `payload/owned/backbone/8-WORKFLOW.md` step 10 (L33): "Give it an unsteered brief: the spec, the git range of the change, and how the product is used. Leave earlier findings and any request for approval out of it." ADR-008's amendment lists it as item 5. Item 3 of the same amendment (a short or unread review) is marked "Guidance until the recorder enforces it". Item 5 carries no such note.
- **The dispatch is visible to a hook on Claude Code.** `plugin/claude-hooks.json` runs `pre-tool-use` on every tool except `Read`, `Grep`, `Glob`, `LS` and `TodoWrite`, so the call that starts a role agent reaches `hook_pre_tool_use()` (`harness.py` L7761). That function has no branch for it. `harness.py` never reads `subagent_type`.
- **The recorder reads only the verdict.** `record_verdict()` (L3895) takes the judge's final message, or the last message of the transcript, and re-derives the pass. `record_review()` (L13726) does the same for a lens. Neither reads the brief.
- **Codex differs.** `plugin/codex-hooks.json` runs `pre-tool-use` only on `Bash`, `apply_patch` and MCP tools. An agent spawn does not reach the hook there.
- **Orca does not remove the model from the brief.** `WORKER_SPEC` in `coordinator.py` (L79) tells a worker session to delegate to the role agent. That session still writes the judge's brief.
- **What already limits the damage.** The harness re-checks a claimed pass (criteria traced to tests, test command run by the harness), the judge has a round limit (`HARNESS_JUDGE_MAX_ROUNDS`, default 2) and three lenses follow. A steered brief can bias what the judge looks at. It cannot by itself turn a failing test run into a recorded pass.

Not checked: how often judge briefs are steered in harness projects today, and whether each runtime exposes the brief to a stop hook (through the payload or the subagent's transcript).

## Options

| Option | For | Against |
| --- | --- | --- |
| A. Status quo. The rule stays guidance | No cost | Nothing shows whether the rule is followed. The only outside measurement of a rule like it found it broken about half the time |
| B. Count first (WP0). Then record the brief's digest, mark rounds whose brief repeats recorded findings, and warn | Small, additive, reversible. Produces our own number before any gate changes | Catches copied findings, not a paraphrase. Claude Code only at dispatch |
| C. The harness builds the judge's brief and the orchestrator's text is dropped | Removes the orchestrator from the brief, which is what the study's authors suggest | The rule allows "how the product is used", which only the orchestrator can supply. Needs a hook that rewrites tool input on three runtimes, which I did not verify |

Proposed: B, after WP0. C stays a recorded alternative.

## Work packages

| WP | Scope | Depends on | Acceptance evidence |
| --- | --- | --- | --- |
| WP0 | Read-only audit of one enrolled project (proposed: this repository). From existing session transcripts, list every judge dispatch and read its brief. Sort each by hand into: canonical request only; adds product usage; carries earlier findings or claims of a fix; asks for a pass. Also confirm where each runtime exposes the brief. Changes nothing | Pedro's go-ahead and his choice of project | A dated section in this file: transcripts read, counts per class, the commit they were read at. No transcript text is committed. Stop here if decision 2's bar is not met |
| WP1 | Record, do not judge. At dispatch the hook logs an event with the role, the brief's length and its SHA-256. The judge recorder copies length and digest into `.verdicts/<id>.judge.json`. No refusal, no warning | WP0, maintainer acceptance | A fixture test shows the event and the verdict fields. The receipt prints the brief length per judge round |
| WP2 | Mark and warn. A round is marked `steered` when its brief contains the `issue` or `fix` text of a finding in the previous recorded verdict for the same task. The hook adds a note for the orchestrator, and the receipt lists steered rounds under "Not verified" | WP1 | Fixture tests: canonical brief, not marked; brief with product-usage text only, not marked; brief quoting a recorded finding, marked |
| WP3 | Refusal, only if WP2 data over a period Pedro sets shows steered rounds persist. A refusal names the allowed brief. Off by default behind one `harness.conf` key with `off`, `warn` and `refuse` | WP2 and a separate human decision | An eval-replay fixture for the refusal. The docs name the way out: the user starts the judge |
| WP4 | Docs with each package: ADR-008 amendment item 5 gains its state, `8-WORKFLOW.md` step 10 and `HOOKS.md` say what is checked and on which runtime | With each WP | Reviewed in the same pull request |

What does not change: the judge's instructions, the pass rules, the lenses, the round limits, human approval and human merge.

## Dependencies

- WP0 needs read access to session transcripts on the maintainer's machine. No other plan blocks it.
- WP2 reads the previous verdict file, so it follows the verdict format of ADR-007. A format change there needs a matching fixture here.
- The Proposed plan for read evidence in verdicts (KB draft `plt-ADR-Agentic-Harness-Read-Evidence-For-Verdicts`) covers item 3 of the same amendment. The two can ship separately.

## Risks

- **A paraphrase passes.** The WP2 marker catches copied findings. WP0's hand classification shows how much of the problem that covers, before anything is built.
- **False marks.** A brief may legitimately quote the spec, and a finding may quote the spec too. Mitigation: match on the finding's own `issue` and `fix` strings above a minimum length, and keep WP2 at warn.
- **Weak outside evidence.** One preprint, two authors, their own workflow. This is why WP0 comes first and why the default after WP0 can be "stop".
- **Runtime gap.** Codex spawns do not reach the hook. WP1 and WP2 would be Claude Code only at dispatch unless WP0 finds the brief at stop time. The docs must say so.
- **Hook time.** Reading one verdict file at dispatch adds work to a hook with a time budget. Measure it in WP1.
- **Transcripts hold project content.** WP0 reads them locally and commits counts only.

## Rollback

WP0 changes nothing. WP1 and WP2 add fields and a note: remove the hook branch and the fields are ignored by older readers. WP3 is switched off with its key.

## Decisions needed

1. Run WP0? Suggested: yes, on this repository's own transcripts.
2. The bar for going past WP0. Suggested: more than one judge brief in ten carries earlier findings, a claim of a fix or a request to pass.
3. Scope. Suggested: the judge only. The three lenses and the griller's later passes can follow if WP0 shows the same pattern there.
4. After WP2, warn only or allow refusal. Suggested: warn only until there is a period of data.

## Decisions recorded

- **2026-12-02, decision 1.** Pedro answered "Sí, haz el recuento" to the question on the Orca item for this plan. That approves WP0 only.
- Decisions 2 to 4 were not answered. WP0 used the suggested bar and counted lens and griller briefs next to the judge's for context.

## WP0 result (2026-12-02)

Read-only. No hook was run and nothing was changed. No transcript text is in this file.

### What was read

- Claude Code transcripts on the maintainer's machine for every project folder whose name contains `agentic-harness`, plus the pilot project `harness-pilot-docs`: 71 folders, 173 session transcripts and 111 subagent transcripts, written between 9 October and 2 December 2026.
- 23 Codex sessions whose working directory is one of those projects.
- The pilot's recorded verdicts in `backbone/.verdicts/` (verdict and time only).
- The harness was at `origin/main` `6f110ce` that day. The code baseline above is still the one read at `5bb3fd0`.

### Counts

39 role-agent dispatches in total, all through Claude Code.

- **This repository's workspaces: 19 dispatches, all to the implementer** (23 November to 1 December). No judge, lens or griller was started as a subagent there. Reviews of harness changes ran through other routes that this count did not classify.
- **The pilot: 20 dispatches for one task (1.1) in two sessions** (24 November to 1 December): judge 2, review lens 6, griller 2, analyst 3, architect 2, scribe 2, deliverer 2, implementer 1.

The ten gate briefs, sorted by hand. A brief can fall in more than one column.

| Gate role | Briefs | Earlier findings or a claim of a fix | Request to pass | How the product is used | Operational notes | One-line request only |
| --- | --- | --- | --- | --- | --- | --- |
| Judge | 2 | 0 | 0 | 2 | 2 | 0 |
| Review lens | 6 | 0 | 0 | 0 | 6 | 0 |
| Griller | 2 | 0 | 0 | 0 | 0 | 2 |

Every judge and lens brief also named the spec file and the range of the change, which the rule allows.

**Against the bar: 0 of 2 judge briefs were steered, and 0 of 10 gate briefs.** The bar of more than one in ten is not met, so the plan stops here. WP1 to WP4 are not started.

### Where the brief is visible

- **At dispatch, Claude Code.** The tool is named `Agent` in all 39 dispatches, with `subagent_type` `agentic-harness:<role>` and the brief in `tool_input.prompt`. The `pre-tool-use` matcher in `plugin/claude-hooks.json` covers it. `WORKER_SPEC` in `coordinator.py` still calls it the Task tool.
- **At stop, Claude Code.** Each subagent has its own transcript at `<session>/subagents/agent-<id>.jsonl`, with a `.meta.json` holding `agentType`, `toolUseId`, `description` and `model`. Its first user message equals the dispatch brief in 20 of 20 pilot subagents. Whether the stop hook's payload points at that file was not checked.
- **Codex and OpenCode.** None of the 23 Codex sessions carries a judge, lens or griller brief. There is no data for either runtime.

### What the count does not show

- **The sample is one task.** One project, two sessions, an attended pilot. It cannot show that the rule holds in general.
- **The risky case is absent.** Both judge rounds passed, and all six lens rounds passed. The second judge round and the three lens re-runs were repeats on a cleaned working tree, not rounds after a failed verdict. The only round after a fail is the griller's second, and its brief was the one-line request. No judge brief written after a failed judge round exists in these transcripts.
- **Other enrolled projects were not read.** Pedro approved this repository's transcripts. The pilot was added because it is the harness's own throwaway project and the only place with gate briefs.

### Two observations for the maintainer

1. **Operational notes are a class the rule does not name.** Eight of the ten gate briefs tell the agent how to run the tests under the permission system, what to do with a denied command, or which untracked files belong to the change. They are not earlier findings. They do shape what the gate runs and what it counts as the change. One such note told the judge which untracked files were outside the change, and a later note by the session that supervised the pilot records that a stray file passed the judge and then blocked the commit on the code fingerprint. I did not trace that incident. Item 5 of the amendment could say whether such notes belong in the brief or in `backbone/`.
2. **"This repository" was the wrong population.** The harness source does not run its own judge as a subagent, so a count here will stay empty. A repeat count needs a project that runs the full pipeline.

### Suggested next step, not taken

Repeat the same count once there are judge rounds after a failed verdict, or on another enrolled project that Pedro names. Until then this plan stays parked.
