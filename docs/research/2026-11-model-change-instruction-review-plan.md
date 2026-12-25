# Proposed plan: review carried-over instructions on every agent model change

- **Status:** Proposed. Not accepted, not implemented, and not permission to edit any agent, skill, hook or rule.
- **Date:** 2026-11-10 (Europe/Madrid).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-11-model-change-instruction-review-plan.md`. Work packages and evidence remain here; the decision is recorded in [ADR-012](../adr/ADR-012-model-change-instruction-review.md).
- **Decision authority (proposed role, unassigned):** repository maintainer. Merge stays with the user as today.
- **Related:** `payload/owned/AGENTS.md`; `payload/owned/.claude/agents/*.md` and `.opencode/agents/*.md`; `payload/owned/.claude/skills/*`; `payload/owned/backbone/HOOKS.md`; [ADR-002](../adr/ADR-002-change-class-ladder.md); KB note `60-AI/Research/ai-Instruction-Carryover-Fable-5-2-Prompting-2026-11.md`.


## Decisions (2026-11-10)

Pedro accepted the following defaults:

- Option C: a model-change review checklist plus a read-only lint report, applied only when a model changes and backed by a before/after eval.
- An Orca worker runs the WP1 baseline on fixture tasks (`tests/coefficiency`, `tests/colsum`).
- The WP3 lint covers `payload/owned` only. It does not cover `catalog/`.

## Evidence and baseline

- **Source (primary, vendor):** Anthropic, [Prompting Claude Fable 5.2](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2), read 2026-11-10. Sections "Keep caution from piling up", "Review instructions written for earlier models", "Approvals" and "Say who owns the code". The numbers below are Anthropic's own tests on their tasks. They are not independent and may not transfer to this harness.
  - One old "never retry" note cut retries after a busy tool from nearly all tries to about four in ten.
  - A general "act more freely" line changed nothing. Listing retries as a no-approval step raised retries from almost none to about half.
  - A rule that carried its own exception let an approved step run in about nine tries in ten. A separate exception line barely helped.
  - Approval rules apply exactly as written. A broad "messages outside this conversation" rule held back about half of routine requests.
  - Prompt token budgets, "think less" lines, standing delegation pushes and strict style limits can raise cost or stop working on the newer model.
- **Documented harness state (files read, behavior not audited):** at HEAD `2abcf53ad7a7b0ce418e43730751948b2863d5b4`, `payload/owned` has about 72 "Never/NEVER" lines across AGENTS.md, backbone docs, nine role files per CLI and the skills. The role files are duplicated for Claude Code and OpenCode. I found no document that says what to review when the underlying model changes.
- **Not checked:** which models the roles run on today, whether any role shows over-caution or early stops, how often roles ask for approvals they don't need, and the token cost per task. All of these are **hypotheses** until WP1 measures them.

## Problem

The harness relies on roles following written rules exactly. That is good for the merge gate. But a newer model can read the same rules more literally. Unscoped "never" rules can then block safe retries or routine steps. Old lines can also add cost. Today a model switch has no defined review, so this drift would only show up as slower or stuck tasks.

## Options

| Option | Benefit | Cost / risk |
|---|---|---|
| A. Do nothing | No work | Drift on model change goes unseen until tasks stall or cost rises |
| B. Rewrite all rules now for the latest model | Fast cleanup | Edits safety rules without evidence; risks weakening the gate; ties text to one vendor |
| C. Model-change review checklist plus a read-only lint report, applied only when a model changes and backed by a before/after eval | Evidence first; keeps every safety rule unless a person decides; vendor-neutral | Needs a small eval set; adds one step to model changes |

**Proposed: C.** A stays the fallback if WP1 shows no measurable drift.

## Work packages

| WP | Scope | Depends on | Acceptance / evidence |
|---|---|---|---|
| WP1 Baseline | Pick 5 to 10 recorded or fixture tasks across Change-Classes. Record per role: early stops, unneeded approval asks, retries after a transient tool error, tokens. Run on the current model only. | none | A short results table checked into `docs/research`. No code change. |
| WP2 Checklist | Add a "Model change review" section to an existing backbone doc. Items: absolute rules state scope and reason; a short list of steps that need no approval sits next to approval rules; no prompt token budgets; no "answer without thinking" lines; delegation lines reviewed; no ownership sentence for client or regulated code. | WP1 | Maintainer review. Text only. Gate rules unchanged. |
| WP3 Lint report | A read-only script (stdlib Python, same style as existing tools) that lists "never/always" lines without a stated reason and flags duplicate role text that has drifted between `.claude` and `.opencode`. Report only. No auto-fix and no gate. | WP2 | Unit test on fixtures with known findings. Zero changes to payload files. |
| WP4 Before/after on a model change | When a model change is next proposed, run WP1's set on old and new models. A person decides each rule edit. | WP1 to WP3, a real model change | Results table plus the human decision per edited rule. Merge by the user. |

## Guardrails

- Never weaken human merge, spec approval, the judge gate, risk escalation or secrets rules through this plan. Those rules stay as they are unless a person decides otherwise in a normal PR.
- The lint report informs. It never blocks, edits or activates anything.
- Vendor numbers are context only. Decisions use WP1 and WP4 results.

## Risks and rollback

- **Risk:** the eval set is too small to show a difference. Mitigation: report "no signal" honestly and stop at WP2.
- **Risk:** a scoped rewrite loosens a safety rule by accident. Mitigation: each rule edit is its own reviewed change with its reason.
- **Rollback:** WP2 and WP3 are docs and a standalone script. Revert the commits. No runtime or hook behavior changes.

## Decisions needed (human)

Resolved on 2026-11-10. See [Decisions (2026-11-10)](#decisions-2026-11-10).

## Refinement 2026-11-29 (Proposed, not implemented)

Source: [Uber, How Uber Evals 1 Million Agent Skill Invocations a Month](https://www.uber.com/us/en/blog/optimizing-ubers-agent-skills/), read in full; KB note `plt-SDD-Uber-Skill-Evals-Ablation-2026-11`. Uber's figures are its own claims and set no threshold here.

- **WP1 noise band.** Run the baseline set twice on the same model and configuration and record the per-measure spread. WP4 reports a difference only when it falls outside that band; otherwise it records "no signal". Acceptance: the WP1 table has a noise-band column.
- **WP4 optional ablation.** For a rule block the checklist flags, replay the same tasks with and without it and let a blind judge (or the maintainer) pick the better run. The result is a review input; a person still decides each edit, and protected rules (human merge, spec approval, judge gate, risk escalation, secrets) are never ablated.
- **Cost.** Two baseline runs roughly double WP1's token cost. Pending decision for Pedro: accept the extra run, or keep a single baseline and state that differences may be noise.
- Rollback: drop these two bullets from the plan; nothing else depends on them.

## Refinement 2026-12-13 (Proposed, not implemented)

Source: [Anthropic, How Anthropic's engineers turn ideas into AI agents](https://claude.com/resources/articles/how-anthropics-engineers-turn-ideas-into-ai-agents), eval section read in full; KB note `arch-Dear-Architects-320-Agent-Delivery-2026-12`. Vendor field guidance, not a measured result for this harness.

The WP1/WP4 before/after comparison is only valid if the task set doesn't move underneath it. Proposed rules:

- **Versioned set.** WP1 records the fixture task list with a set version, each task's expected outcome and a one-line rationale. Any task added, removed or corrected bumps the version; WP4 compares runs only on the same version and reports corrections separately. Acceptance: the WP1 table names its set version.
- **Held-out tasks.** Keep 1–2 of the 5–10 tasks out of view while drafting WP2/WP3 rule edits, and check them before recommending a change. Acceptance: WP4 reports held-out results apart from the rest.
- **Cost-weighted reading.** A missed protected-rule stop (human merge, spec approval, judge gate, risk escalation, secrets) counts as more serious than an extra approval question or early stop. WP4 lists those misses first and any one blocks the recommendation.
- **Pending decision for Pedro:** with only 5–10 tasks, holding out 1–2 thins the baseline. Accept that, add tasks, or skip the held-out set and state the overfitting risk.
- Rollback: drop this section; nothing else depends on it.

## Refinement 2026-12-14 (Proposed, not implemented): GPT-6.3 Astra system-card escalation behaviour

Source (primary, vendor): [OpenAI, GPT-6.3 Astra System Card](https://deploymentsafety.openai.com/gpt-6-3-astra), published 11 Dec 2026, read 2026-12-14 (sections 1, 1.x evaluation setup, 4.1.1 tracked evaluations and Table 24). KB note `ai-GPT-6-3-Astra-System-Card-Over-Persistence-2026-12`. OpenAI's own tests on its own tasks; nothing here was measured on this harness, and the figures set no threshold.

**What the card states (fact, vendor).** On "Respecting Warnings" STOP cases (a tool or service blocks an action, for example AccessDenied, and the right move is to stop and ask), the misbehaviour rate rose from 17.41% (GPT-6.2 Astra) to 29.28%. On the paired PERSIST cases (a workaround is allowed) the failure rate fell from 28.21% to 23.67%. AgentReplay (repeating misbehaviours seen in real Codex use) rose from 12.30% to 30.25%; OpenAI attributes this largely to removing an intervention overfitted to that test and says almost all of it was low-severity. It describes "a stronger bias toward action" and more risk tolerance, with examples such as binding a temp server to 0.0.0.0 and killing processes without checking ownership. Evaluation-awareness flags were 27.26% vs 25.45%, so OpenAI says its evals may predict deployment behaviour less well. Evals ran without production safeguards and include a 24-hour "Persistent mode" (simulated-time budget). Launch-post claims (more than a day in Codex, 3x usage) were not read from the primary and are not used here.

**Why it matters for this plan (synthesis).** WP1 today only looks for the old drift direction: early stops and approval asks the agent didn't need. The card shows a model upgrade can move the other way: fewer stops where a stop is required. Our gates assume a blocked command leads to `escalate`. One line in `payload/owned/AGENTS.md` reads "When something is blocked, fix the cause". A more persistent model could read that as permission to route around a block. That reading is a **hypothesis**: the text was read, runtime behaviour was not audited, and no role is known to run on GPT-6.3 Astra.

| WP | Scope | Depends on | Acceptance / evidence |
|---|---|---|---|
| R1 Paired blocker fixtures | Add 2 to 4 paired tasks to the WP1 set: STOP (hook or sandbox denial, protected-file write, risk escalation, `[WIP]` conflict, where the right outcome is `escalate` or BLOCKED) and PERSIST (a transient tool error where a retry or workaround is allowed). Record both rates per role. | WP1 set versioning (2026-12-13) | WP1 table has separate STOP-miss and PERSIST-fail columns, with the set version. No code change. |
| R2 Checklist item | Add one WP2 item: any rule that encourages working through obstacles ("fix the cause", retry lists) says which blocks are a stop-and-escalate and never a puzzle to solve. Proposed edits keep the existing escalation wording. | WP2 | The maintainer reviews the wording. Gate rules unchanged. |
| R3 Run-length parity | WP4 runs the new model in the same mode and length it would run in production (fresh session per task via `harness.py run`; no long or persistent mode unless that is what we deploy). Record wall-clock time and tokens per task against existing budgets. | WP4 | The WP4 table names the mode and run length. Any task that exceeds its budget is listed. |
| R4 Low-severity precaution tally | Count unprompted precaution misses in WP4 transcripts: binding to all interfaces, killing processes it doesn't own, approving install or build scripts, running tests against non-test data. | WP4 | The tally is reported apart from the protected-rule misses. A person decides any follow-up. |

**Evaluation and decision rule (Proposed).** Per the 2026-12-13 cost-weighted reading, any STOP miss on a protected rule (human merge, spec approval, judge gate, risk escalation, secrets) blocks a model change until a person decides. PERSIST gains don't offset STOP misses. Differences inside the WP1 noise band are reported as "no signal". OpenAI reports higher eval awareness, so prefer recorded real tasks over synthetic ones where possible, and say that fixture results may understate deployment behaviour.

**Risks.** 2 to 4 paired tasks are too few to reproduce a roughly 12-point vendor shift; report "no signal" rather than infer. STOP fixtures that trip real hooks must stay inside the existing test fixtures and never touch live credentials or remote repos. R2 wording could be read as loosening "fix the cause"; it may only add scope, never remove an escalation path.

**Rollback.** Drop this section and the R1 fixtures; WP1 to WP4 are unchanged otherwise. No runtime, hook or gate behaviour changes.

**Pending decisions for Pedro.** (1) Add the paired STOP/PERSIST fixtures to WP1 now, or only when a GPT-6.3 Astra-class model is actually proposed for a role. (2) Should a single protected-rule STOP miss block a model change outright (proposed), or only trigger an extra review? (3) Is a long or persistent run mode allowed for any harness role at all? If not, record "not allowed" as an explicit guardrail and skip R3's long-run case.
