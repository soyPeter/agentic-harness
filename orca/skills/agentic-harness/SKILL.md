---
name: agentic-harness
description: Drive a repository that has the agentic harness installed (scripts/harness/lib/harness.py) with Orca workers without breaking its gates. Use it before coordinating, dispatching or reviewing work in such a repository.
---

# Agentic harness in Orca

The agentic harness gates every change in a repository: a task needs a valid, grilled, approved spec before it
starts, and a judge pass on its current code before it is done. The gates run in the agents' own hooks, the git
hooks and CI, so they hold whichever agent works. Your job as a coordinator is to work **with** them.

## 1. Check that it applies

```text
test -f scripts/harness/lib/harness.py && python3 scripts/harness/lib/harness.py doctor
```

No file: check for a thin install (`"mode": "thin"` in `backbone/.harness-lock.json`), which has no `scripts/harness/`.
There, run every command below through a launcher instead of `scripts/harness/lib/harness.py`: the agentic-harness
plugin's `plugin/launcher.py`, or the pinned release's copy in `~/.agentic-harness/engines/<version>/plugin/`. Neither
a full install nor a thin pin: this skill doesn't apply. Doctor errors: report them to the user and stop.

## 2. Prefer the built-in coordinator, started by the user

The harness ships its own Orca coordinator, which follows every rule below. Agents may not start it: the hooks
refuse `harness.py orca` and `harness.py orca-nightly` from an agent, and only one runs per repository (a lock).
You may plan with it and read its results:

```text
python3 scripts/harness/lib/harness.py orca --dry-run    # what each ready task needs next (allowed)
python3 scripts/harness/lib/harness.py orca-digest       # the last finished run's summary (allowed)
```

Then ask the user to start it, in an Orca terminal of its own (a terminal coordinates one Run at a time):
`python3 scripts/harness/lib/harness.py orca --merge --trust`, or `harness.py orca-nightly`, which opens one. Under the
`triple` or `no-merge` profile, which refuse `--merge`, `--trust` and `orca-nightly`, it is `orca --pr`. Scheduled
runs come from `enroll.sh --orca --automation <schedule>`: Orca's precheck starts them, not an agent. The coordinator
needs `HARNESS_AUTONOMY="autonomous"` in `backbone/harness.conf`, which only the user sets.

## 3. Rules when coordinating by hand

1. **Ask the harness, every time.** Before each step run `python3 scripts/harness/lib/harness.py next <id> --json`
   and do what it says: `step`, `role`, `command`, `questions`, `brief`. Never decide the next step yourself.
2. **One worker per step, delegating to the role.** A worker's spec names the step and the role agent it must use
   (analyst, architect, griller, tester, implementer, judge, debugger, reviewer, scribe, deliverer). The worker orchestrates; the role
   agent edits, and the hooks hold it to its role.
3. **Command steps go through the harness.** When `next` returns a `command` (`harness.py approve <id>`,
   `start <id>`), run it yourself, and run `harness.py finish <id>` when it says `finish`. When it returns `needed`
   instead (in supervised mode, approval is the user's `Approved-by:` line), ask the user and wait; policy approval
   exists only in autonomous mode. Never edit `backbone/3-TASKS.md`, a spec's approval line, `backbone/.verdicts/` or
   `backbone/escalations.md` to move a task along.
4. **Workers don't finish tasks.** A worker never marks a task `[x]` and never commits it. After `finish` succeeds,
   commit the task's code, tests, spec, verdicts and backbone changes together.
5. **Questions get answers with a source.** When a worker asks you something, start an analyst worker (an architect
   worker for design questions) to answer from `backbone/` and the knowledge source and record it in the spec under
   Assumptions with its source. Reply with where the answer is. A chat answer alone doesn't count.
6. **Escalate only what a person must decide.** `python3 scripts/harness/lib/harness.py escalate <id> --kind <kind>
   --reason "..." --recommended "<the answer you would give>"` parks the task for the user when the kind is
   `credentials`, `spending`, `live-infrastructure`, `irreversible`, `product` or `approval`. Anything else the asker
   decides: with another kind, `escalate` records the recommended answer as the decision and parks nothing. Never
   clear a `BLOCKED` note or resolve an escalation yourself. When `next` returns `answers`, they are the user's
   replies to the task's escalations: put them in the worker's spec.
7. **Permission prompts belong to the user.** If a worker waits at a permission or trust prompt in its terminal,
   tell the user. Don't answer it for them.
8. **One worktree per task** when tasks run in parallel; each has its own `3-TASKS.md`. Merge finished tasks into
   the base branch before starting tasks that depend on them (`(after: 1.2)` on a task line).
9. **Pull requests that touch the same module are merged one at a time.** Each pull request's checks ran on its own
   branch, so two green ones can still break the base together. After the first is merged, update the other branch
   with the base and wait for its checks before it is merged. Tell the user so when you report the pull requests;
   under the `triple` and `no-merge` profiles only the user merges. Recommend that the project requires branches to
   be up to date before merging, or uses a merge queue; the harness changes no forge settings. With `--merge` the
   built-in coordinator runs this check itself before a task reaches a base that moved.

## 4. Read the results

```text
python3 scripts/harness/lib/harness.py state --json      # every task: state, verdicts, approval, escalations
python3 scripts/harness/lib/harness.py questions <id>    # the griller's open questions, routed
python3 scripts/harness/lib/harness.py escalations       # what waits for the user
python3 scripts/harness/lib/harness.py report            # tasks done, verdicts, escalations, blocks, cost
```

Report outcomes as the harness records them. If a gate refused something, say which and why; don't work around it.
