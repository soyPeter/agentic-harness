# 8. Workflow and Definition of Done

Harness-owned. Project-specific additions go in `7-CONVENTIONS.md` under "Definition of Done additions".

## Orchestration loop

The main session orchestrates; the role agents do the work. Give each agent a self-contained request (task id plus anything not already in `backbone/`), because each one starts with a fresh context. `harness.py next <id> --json` says what the task needs next. When its answer has `answers`, they are the user's replies to the task's escalations: pass them to the agent that does the step.

### Phase 1: Define

1. **Register:** add `- [ ] **Task <id>: <title>** (spec: backbone/specs/<id>.md)` to `3-TASKS.md`.
2. **Analyst:** "Write the spec for task `<id>`: `<the user's request>`." It produces requirements, Given/When/Then acceptance criteria, NFRs and open questions.
3. **Architect:** "Design task `<id>`." It writes the ADRs it needs and fills the spec's Architecture and Skills sections.
4. **Griller:** "Grill the spec for task `<id>`." Its verdict is recorded in `backbone/.verdicts/<id>.grill.json`.
5. **Grill the user:** relay the griller's **open** questions to the user verbatim — blockers and anything without a recommendation. A non-blocker the griller gave a recommendation for is marked `apply`: the analyst or architect applies it without asking the user. Have the analyst or architect apply the answers, then grill again. Repeat until the griller passes.
6. **Approval:** ask the user to review `backbone/specs/<id>.md` and add `Approved-by: <name> (<date>)` under `## Approval` themselves. In autonomous mode, run `python3 scripts/harness/lib/harness.py approve <id>` instead: it approves a low-risk spec or escalates the task (AGENTS.md section 7).

Check the state at any time with `python3 scripts/harness/lib/harness.py spec-check <id>`.

**Light lane.** When the user has switched on `HARNESS_LIGHT_LANE` and marked the task line `(light)`, a small, low-risk spec skips steps 3 to 5: the analyst writes it, the user approves it, and the build starts. `harness.py next <id>` says when this applies. Never add the mark yourself.

**Change-Class.** Every spec declares `Change-Class: docs|refactor|feature|schema` (default `feature` if omitted; any other value fails `spec-check`). Classes tighten who may approve and whether the light lane or policy approve apply; `feature` and `schema` always need a human `Approved-by` (`approve` escalates them), and `schema` never takes the light lane. A `docs` change that touches anything but documentation is a risk when the task finishes. So is a `refactor` change to a test that was already there. `harness.py risk <id>` and `next` show the class. Decision record: harness product ADR-002 (change-class ladder). PR merge stays with the user — the deliverer never merges.


### Phase 2: Build

7. **Start:** change the task line to `- [WIP]`. The start gate checks the spec, the grill pass and the approval.
8. **Tester** (when `HARNESS_TESTER="on"`): "Write the acceptance tests for task `<id>`." It writes at least one test per AC in files matching `HARNESS_ACCEPTANCE_PATHS`, before any code exists, and they should fail. The harness records and fingerprints them in `backbone/.verdicts/<id>.tests.json`. The implementer may not change them, and the judge gate refuses to finish the task if they changed afterwards.
9. **Implementer:** "Implement task `<id>`." It loads the routed and spec-listed skills (the skill gate enforces this), then writes the code and the tests that mention the AC ids. It runs `HARNESS_BUILD_CMD` and `HARNESS_TEST_CMD`.

### Phase 3: Judge

10. **Judge:** "Judge task `<id>`." Before starting the judge, stage the task's new files (`git add <path>`) and delete or ignore anything else untracked outside `backbone/`; the hooks refuse to start the judge or a reviewer, or to record their pass, while an untracked file is there. Give it an unsteered brief: the spec, the git range of the change, and how the product is used. Leave earlier findings and any request for approval out of it. Its verdict is recorded in `backbone/.verdicts/<id>.judge.json`. A short or unread review is a failed round, and the recorder refuses to record such a pass: one whose report gives a criterion no evidence line, or whose transcript shows no look at the change (a `git diff`, or a read of a changed file). When it says a pass was not recorded for that, run the judge again. If the named judge is out of usage, its round runs again on another model family: an installed one that `HARNESS_AGENT_FAMILIES` names, never the one that built the change. The Orca coordinator starts it there, or escalates the task when no family may run it; in a supervised session, `next` names the families that may. On a fail:
    - **Debugger** (`HARNESS_DEBUGGER`, default `on`): "Diagnose the judge's failure of task `<id>`." It reproduces the failure, finds the root causes and writes a fix brief (`backbone/.verdicts/<id>.debug.json`), without changing anything. Each cause names its owner: the implementer (code), the tester (an acceptance test contradicts the spec), the analyst (the spec) or the user.
    - Confirm each finding against the code before giving the brief to whoever owns each cause, usually the implementer, then judge again. Record disproved findings next to confirmed ones.
    - After `HARNESS_JUDGE_MAX_ROUNDS` fails, stop and take the findings and the brief to the user.
11. **Reviewers** (`HARNESS_REVIEW`, default `on`): after the judge passes, start one reviewer per lens that `next` lists (`correctness`, `structure`, `lean`), all at once: "Review task `<id>` through the `<lens>` lens." Each records its own verdict. Confirm a must-fix finding against the code before it goes to the implementer, then the judge and the lenses again; a lens that passed on the current code is not rerun. Record disproved findings next to confirmed ones. An unread review is a failed round, as for the judge: the recorder refuses a lens's pass whose transcript shows no look at the change, and that lens's review runs again. A lens whose reviewer is out of usage runs again on another model family in the same way.

### Phase 4: Record and finish

12. **Scribe:** "Record task `<id>`." It adds memory entries and ADRs for emergent decisions.
13. **Finish:** change the task line to `[x]`. The judge gate requires a judge pass and a pass from every review lens on the current code and spec, and the start gate's checks hold again: a spec that changed during the build was grilled and approved again. Then commit the code, tests, spec, ADRs, verdicts and backbone updates together.
14. **Report** to the user with the task's change receipt: `python3 scripts/harness/lib/harness.py receipt <id>`. The harness builds it from the spec, the verdicts and the diff, not from what the agents said: what changed, each AC with the tests that prove it, what is **not** verified (NFRs no AC covers, findings left open), the ADRs and assumptions, the risks, and what still needs the user's decision. Add anything skipped that it can't know.

### Phase 5: Deliver

15. **Deliverer** (`HARNESS_DELIVER`, default `on`): once the task is committed, `next` returns `deliver`. "Deliver this branch." It pushes the branch, opens or updates the PR with the receipts and the reviews' follow-ups, labels it with the receipts' suggested `risk:*` and `class:*` labels for triage, and watches CI. It never edits files and never merges; merging stays with the user, and a label never approves or merges. A judge pass still leaves deploy risk open. The person who merges reads the review notes and the receipt's "Not verified" list first.
    - `delivered`: the task is `done`; give the user the PR link.
    - `delivery-failed` (a red check, or a `hold`): each finding names its owner. Add a task for the fixes (the light lane suits small ones, when the user has it on) and run it through the pipeline; its delivery updates the same PR. Take `user` findings to the user. A finding marked `runner_fault` is the runner's, not the code's: never add a fix task for it and never rerun CI yourself; take its `recommended` action to the user, and in autonomous mode escalate it with that action (AGENTS.md section 7).

## Definition of Done

- [ ] The spec has requirements and Given/When/Then acceptance criteria, references its ADRs, passed the griller, and was approved by the user.
- [ ] The task line is `[x]` and no `[WIP]` is left.
- [ ] Every acceptance criterion is met and traced to a passing test that mentions its id, confirmed by a judge **pass** on the final code.
- [ ] Every review lens (correctness, structure, lean) passed on the final code.
- [ ] The branch is pushed, its PR is open and CI is green (the deliverer's `delivered`).
- [ ] The code follows the ADRs, the tech requirements, `4-KNOWLEDGE.md` (including NEVER DO) and `7-CONVENTIONS.md`.
- [ ] `HARNESS_BUILD_CMD` and `HARNESS_TEST_CMD` pass.
- [ ] Every new decision has an ADR, and `6-MEMORY.md` records any trap or lesson.
- [ ] Every item under "Definition of Done additions" in `7-CONVENTIONS.md` is met.
- [ ] One commit (or a series) holds the code, tests, spec, ADRs and `backbone/.verdicts/`, with a subject in `<type>(<scope>): <description>` form.

## Commits

- Types come from `HARNESS_COMMIT_TYPES` in `harness.conf`. Write the subject in the imperative mood, with no trailing period, within `HARNESS_SUBJECT_MAX` characters.
- **Scope:** the module or layer that changed (`feat(customer):`, `fix(api):`). Leave the scope out for cross-cutting changes. The commit-msg hook warns when a scope matches none of the staged paths.
- **Breaking changes:** mark them with `!` after the type or scope (`feat(api)!: remove v1 endpoints`), and add a `BREAKING CHANGE: <what breaks and how to migrate>` footer. An ADR should already cover the change.
- In the body, give what changed and why, and the task id. Reference issues (`Fixes #123`).
