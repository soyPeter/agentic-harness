# Changelog

## Unreleased

- **The self-test lints the skill format (tests and docs only).** `tests/skill_lint.py` checks every owned and catalog
  `SKILL.md` against `backbone/SKILLS.md`: frontmatter first, the four required keys, a `name` equal to the folder and
  at most 200 lines. It replaces the inline check in `tests/run-tests.sh`, which allowed 220 lines and read only one
  of two option skills with the same name (`typescript-test` for Jest and for Vitest). Missing numbered steps and a
  missing error-recovery section only warn. All 24 skills pass; 8 have no numbered steps and none has an
  error-recovery section. `tests/test-skill-lint.py` tests the lint. No behaviour changed.
- **A short or unread pass is not recorded.** The workflow said to treat a short or unread review as a failed round,
  but the judge's and the reviewers' recorders recorded a pass whatever its substance.
  - **Short** (the judge). A pass is short when an acceptance criterion of the spec has no `evidence` line in the
    report's `criteria`. The judge's instructions already ask for evidence with every `met: true`.
  - **Unread** (the judge and every review lens). A pass is unread when the agent's own transcript shows no look at
    the change: no call that ran and is a Read or Grep of a changed file, a Bash command that only reads files and
    names one, or a `git diff`, a `git show` or a `git log -p`, whatever assignment or runner it starts with
    (`GIT_PAGER=cat`, `timeout 60`). A diff or show that prints none of the change's lines (`--stat`, `--name-only`,
    `--raw`, `--quiet`, `-s` and the like, without `-p`) is no look. The changed files are the receipt's CHANGED
    outside `backbone/`. A session that plays the role through `HARNESS_ROLE`, as every role does under the
    coordinator, is checked on its own transcript, the session's.
  - **The refusal.** Like a pass over an untracked file, nothing is recorded. The recorder logs a `verdict-refused`
    event with `short` (the AC ids) and `unread` (the changed files, at most 10), names them in its message and says
    to run the judge, or that lens's review, again. For the judge this happens before it runs `HARNESS_TEST_CMD`. A
    `fail` is recorded as before, and `HARNESS_JUDGE_GATE="off"` turns both checks off.
  - **Limits.** The unread check needs the agent's whole transcript in Claude Code's format (a subagent's own, or the
    session's without the subagent entries older Claude Code versions kept in it). It does not run for Codex and
    OpenCode, without a transcript file, for one longer than 8 MiB or without an assistant entry, or when nothing
    outside `backbone/` changed. Report length, the number of findings and the summary are not measured: an
    honest pass on a one-line docs change has no findings and a one-line summary.
  - **Agents and docs.** The judge and the reviewer are told what is refused. `8-WORKFLOW.md`, `HOOKS.md` and ADR-008's
    judge-round hygiene amendment say the recorder enforces the rule.
  - **Tests.** New `tests/test-review-substance.py`.
- **Plan decisions of 8 December 2026 (docs only).** Pedro accepted ADR-015 for all test paths (`HARNESS_TEST_PATHS`
  and `HARNESS_ACCEPTANCE_PATHS`); the rule itself is a separate change. The brokered credentials plan is parked, and
  its provider route policy is in the README: model traffic goes to first-party hosts by default, a router or
  marketplace host needs a recorded human decision with a pinned upstream list, and zero data retention is a contract
  term, not a control. Three plans join `docs/research/`: the spec counterexample test and fail-before evidence, both
  parked, and the skill eval suite, accepted for its CI lint only. No behaviour changed.
- **Every refusal and permission denial is recorded, and a rephrased refusal is refused.** In a supervised pilot,
  agents retried refused or denied commands in another spelling or through the Read tool, and their final messages
  named 10 of 14 permission denials.
  - **Refusals.** A harness refusal's `block` event now names the `role`, `agent_id`, `tool`, `command`,
    `tool_use_id`, whether it followed from the call's input alone (`input_only`), the security `gate` and, for Bash,
    the command's normal form.
  - **Denials.** The PermissionDenied hook now runs for every tool and logs a `permission-denied` event. Claude Code
    fires it only in auto mode, so a new `denial-sweep` hook (SubagentStop, every subagent) and the Stop hook read the
    transcript and log the denials its permission rules made, once each.
  - **Rephrasings.** The sweep logs a `rephrase` event for a call that, within the next 10 calls of the same step,
    runs a refused command in another form (equal normal forms: `cd <root>`, `git -C <root>`, the repository root,
    quotes, `echo $?` taken out) or reads with Read a file a refused read-only command named. After a refusal by the
    shell checks, the role gate or the external-delivery gate that followed from the command alone, `pre-tool-use`
    refuses another form of the command from the same agent in the same session. Other refusals and Claude Code's
    denials are only recorded.
  - **Report and receipt.** `report` lists the denials and refusals by task (`denials_by_task` with `--json`), and the
    receipt has a `denials` field and a DENIALS AND REFUSALS section, with paths outside the repository hidden. The
    factory contract declares the new receipt field and event kinds.
  - **Agents.** The judge, reviewers, implementer and deliverer are told to stop and report a refused or denied
    command instead of rephrasing it.
  - **Limits.** Codex and OpenCode don't report their own permission denials; their harness refusals are recorded. A
    session that ends without a Stop hook isn't swept.
  - **Tests.** New `tests/test-denials.py`.
- **An agent may stop for a person only for six kinds of decision, with a recommended answer, and the user's reply
  reaches the task's next session.** `escalate` took any question, with a free-text kind, and nothing read what the
  user answered. Plan and audit: `docs/research/2026-11-escalation-taxonomy-and-ci-infra-plan.md`.
  - **Agents.** `harness.py escalate <task> --kind <kind> --reason <text> --recommended <answer>` parks the task only
    for `credentials`, `spending`, `live-infrastructure`, `irreversible`, `product` or `approval`. With any other kind
    it parks nothing: it records the recommended answer as the asker's decision (an entry headed `Decided for Task`,
    `Status: decided`, and a `decided` event) and tells the agent to act on it and continue. Such an entry is no open
    escalation, has no failure class and doesn't restart the judge's or griller's rounds. **This changes existing
    callers:** `escalate` without `--kind` and `--recommended` is now refused (exit 64, the kinds listed, nothing
    written), and there is no default kind. The runner's prompt, the session-start note, the worker specs,
    `AGENTS.md` section 7 and `backbone/HOOKS.md` give the new form.
  - **The user.** An entry in `backbone/escalations.md` now has the asker's `Recommended:` answer and a `Reply:` line.
    Write the answer there, set the status to resolved and remove the `BLOCKED` note. Every value in an entry is
    written on one line, so text an agent hands to the command can't pose as an entry or as a reply.
  - **A coordinator.** `next <task> --json` carries the task's replied entries as `answers` (`kind`, `reason`,
    `recommended`, `reply`, `at`; no field when nobody replied), on every step. `run` and the Orca coordinator end the
    session's prompt with each question, its recommendation and the reply. The harness's own stops (round caps, spend
    caps, a session that changed nothing, tampering, an untrusted request, a failed delivery) keep their kinds and
    still park. The Orca coordinator's stops move to `harness.py park <task> --kind <kind> --reason <text>
    [--needed <text>] [--class <class>] [--recommended <text>]`, a user-only command agents can't run.
  - **Contract.** Version 1, additions only: `recommended` and `reply` on each `escalations --json` entry, `answers`
    as an optional field of `next` (`optional_fields`, `answer_fields`), and the `decided` event.
  - **Tests.** New `tests/test-escalation-kinds.py`; `tests/test-factory-contract.py` pins the additions.
- **Delivery waits for the checks a pull request's workflows register.** In a pilot run the deliverer ran
  `gh pr checks` 2 seconds after `gh pr create`, got "no checks reported", and reported `delivered` with
  `checks: "none"`. The `verify` check appeared 20 seconds later; a red one would have gone unnoticed.
  - **The rule.** A workflow runs on every pull request when it is a `*.yml` or `*.yaml` file directly in
    `.github/workflows/` at `HEAD` whose `on:` names `pull_request` or `pull_request_target` without a branch or path
    filter (and, with `types`, at least one of `opened`, `synchronize`, `reopened`), or `push` without a branch, tag or
    path filter. The installed `harness-verify.yml` counts.
  - **deliver-stop and delivery-record.** Both refuse `delivered` with `checks: "none"` while such a workflow exists,
    and name it.
  - **next.** A refused `delivered` report the deliverer kept on its second stop no longer makes the task `done`:
    `next` returns `deliver` to the deliverer again, with the refusal in `needed`.
  - **The deliverer.** After "no checks reported" it lists the pushed commit's workflows and, if one runs on pull
    requests, waits (`sleep 15`, then `gh pr checks --watch --fail-fast` again) up to 3 minutes. No check after that is
    `ci-failed` with `checks: "pending"` and a finding for the user.
  - **Tests.** New `tests/test-delivery-checks.py`.
- **Docs: a thin install has no pre-push hook.** `backbone/HOOKS.md`, `AGENTS.md` and the deliverer said every push
  runs `verify` locally; in thin mode only the pre-commit shim is installed (ADR-001, `docs/install.md`), so CI's
  `harness-verify` is the push check. They now say the pre-push hook is a full install's. Found in the supervised docs
  pilot. No behaviour changed. `tests/test-thin-install.py` checks that `init --thin` and `pin` install only the
  pre-commit hook, and that every line of these docs that mentions a pre-push check names a full install.
- **A judge or review pass is no longer recorded over an untracked file.** In the docs pilot an untracked Finder
  `.DS_Store` was in the code fingerprint the judge and the reviewers recorded, but not in the commit, so the commit
  was refused after every gate had passed, and only a full re-judge fixed it. The judge's and reviewers' recorders now
  refuse to record a pass while a file outside `backbone/` is neither tracked nor ignored, and the hook refuses to start
  the judge or a reviewer then; both name each file. When a pass is stale, `finish` names the untracked files too,
  since deleting a stray restores a pass recorded without it. Agents stage the task's new files (`git add <path>`)
  before the judge and delete or ignore anything else; the implementer and tester agents now stage the files they
  create. Ignored files (`.gitignore`, `.git/info/exclude`, the global excludes file) never counted. Tests: a new
  `UntrackedFiles` class in `tests/test-code-fingerprint.py`; the fixtures that record a judge or review pass now stage
  the files they judge first.
- **`orca --merge` runs the tests on the combined code before merging onto a base that moved.** The coordinator
  tested a finished task together with the base only after a code conflict. A parallel task that merged cleanly onto a
  base that had gained another task was never tested in combination, so two tasks that changed different files could
  each be green and break the base together. Now, when the base has commits the task's branch lacks, the coordinator
  merges the base into the branch in the task's worktree, commits that and runs `HARNESS_TEST_CMD` there. A green run
  is merged, and the task's outcome says so. A red run escalates the task at once (kind `integration`) with the test
  command, its exit code and the end of its output, and the base stays as it was. Nothing changes when the base did
  not move: the branch is merged with no extra test run. The backbone conflicts of parallel tasks (`3-TASKS.md`, the
  logs, harness-owned files, `escalations.md`) are now resolved in the task's worktree, no longer in the base checkout.
  Pull-request delivery has no such check, so `backbone/HOOKS.md`, rule 9 of the Orca skill and ADR-013's
  implementation note say to merge pull requests that touch the same module one at a time. This is option B of
  `docs/research/2026-11-parallel-task-scope-and-assembly-plan.md`, accepted on 8 Dec 2026; option C (declared write
  scope) is deferred. Tests: new `tests/test-orca-assembly.py`.
- **An external sandbox backend for `run` (ADR-003 amendment, accepted 2026-12-06).** For machines where the
  runner can reach Docker only through a root-owned program.
  - **Setup.** Set `HARNESS_SANDBOX_BACKEND="external"`, `HARNESS_SANDBOX_START="on"` and the new user-only
    `HARNESS_SANDBOX_CMD`, the absolute path of a wrapper outside the workspace, run without a shell. `run` then brings
    each session's sandbox up through that wrapper (`ps`, `up`, `exec`, `logs`, `down`) instead of the devcontainer
    CLI.
  - **The report.** `up` prints one JSON object: `isolation_class`, `base_image_digest`, `allowlist_hash`, `backend`,
    `backend_version` and `handle`. A missing or malformed report, or `none`, stops the run before any session. A
    class the harness doesn't know is recorded as `custom`, which the default gate refuses for schema work.
  - **Trust.** The harness trusts the report. Judge passes record it with `backend` `external`, and the receipt says
    the wrapper reported it.
  - **Secrets.** Credentials (`CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY`, and for Codex `OPENAI_API_KEY`) and
    settings reach `exec` only in its environment, never on the wrapper's argv. The wrapper may take the credentials'
    values from its own root-only sources.
  - **Doctor.** It refuses a wrapper path that is empty, relative, not executable or inside the workspace, and, outside
    the sandbox, the backend with `HARNESS_SANDBOX_START` off.
  - **Unchanged.** `devcontainer` stays the default, as it was.
  - **Tests.** New `tests/test-sandbox-external.py`.
- **A refactor that changes an existing test is no longer low-risk (ADR-015).** A `Change-Class: refactor` change
  that modifies, deletes or moves a test file the base commit already had is not low-risk. Its reason reads
  `Change-Class refactor doesn't cover a change to tests: <files>`. A test file is a path matching
  `HARNESS_TEST_PATHS` or `HARNESS_ACCEPTANCE_PATHS`. `approve` escalates a refactor whose working tree already
  changes such a test since `HEAD`, the judge gate refuses to finish a policy-approved one that does, and the
  receipt lists the reason and suggests `risk:elevated`. A test file the change adds doesn't count, because every
  task names its acceptance criterion ids in a test file. While `HARNESS_TEST_PATHS` or `HARNESS_ACCEPTANCE_PATHS`
  is not a valid regex, every changed file the base had counts as a test. `docs`, `feature` and `schema` work
  behaves as before, and so does a refactor the user approved. New cases in `tests/test-change-class.py`
  (`DiffRisk`, `Moves` and a property in `ChangeProperties`).
- **The sandbox's end-to-end test runs on Linux in CI (CI and docs only).** A new `sandbox-e2e` workflow runs
  `tests/test-sandbox-egress.py` with `HARNESS_E2E=1` on Ubuntu, on the runner's Docker and on rootless Docker, nightly,
  by hand and on pull requests that change the sandbox. It needs no secret and is not a required check. Every check
  passes on rootful Docker. On rootless Docker the network checks pass (allowlist, DNS refusal, denial log) and those
  that cross the bind-mounted workspace fail, because the agent's uid and the host's user map to different owners there.
  The sandbox doesn't support rootless Docker yet, so that job may fail without turning its check red. No behaviour
  changed.
- `next --json` now gives every `blocked` answer the `escalations` field the contract declares for that step, an
  empty list when the task has none. A task waiting for its `(after: ...)` prerequisites, or for an external write
  to be reconciled, answered without it. Contract version 1 is unchanged.
- **The documentation and diagrams match 0.32.0 (docs only).** The README, `docs/install.md`, `docs/development.md`,
  the ADR and research indexes, `docs/sdlc/README.md` and `backbone/HOOKS.md` now cover the task-dependency gate, the
  write journal and `write-reconcile`, the `PermissionDenied` and `PostToolUseFailure` hooks, the macOS test split,
  and how to upgrade a thin project with its pin and plugin together. The README says what the harness records. The
  four SDLC diagrams are rebuilt from JSON sources with a neutral theme, and show the dependency gate and the
  journalled outward writes as built. No behaviour changed.
- **Two plan headers and two README mentions (docs only).** The task-dependency-gate and indeterminate-outcome plans
  now say that 0.32.0 implemented them (#101); ADR-011 and ADR-017 stay Proposed. The README's Signals bullet says an
  issue-tracker ticket instead of naming one, and its documentation table no longer lists the `triple` pack; the pack
  and its page are unchanged. No behaviour changed.
- **A red check that is the runner's fault goes to the user with an action, not into a fix task.** On 7 Dec 2026
  GitHub cancelled three macOS jobs of `self-test` on `main` for lack of a runner (run 47914388394). A deliverer would
  have reported them as a red check owned by the implementer, and `next` would have asked for a fix task.
  - **The settings.** `HARNESS_CI_RUNNER_RERUN`, `HARNESS_CI_RUNNER_WAIT` and `HARNESS_CI_RUNNER_INSPECT`: user-only
    regexes, empty by default. With them empty nothing changes. `doctor` reports one that isn't a valid regex or that
    matches the empty text, and such a value matches nothing.
  - **The deliverer.** Each `ci-failed` finding now quotes the log lines it was read from in `log`, at most 20. For a
    job that never started, which has no log, it quotes the job's record and its annotations. It doesn't decide whose
    fault a failure is, and it still never reruns a job.
  - **next.** `delivery-failed` matches each recorded finding's `issue` and `log` against the patterns, for the
    deliverer's report and for a `delivery-record` alike. A finding that matches gets `runner_fault` (`inspect`, `wait`
    or `rerun`; the most cautious that matches) and `recommended` (the action) as its first keys, and its `owner`
    becomes `user`; `owners` and `needed` follow. The recorded event isn't changed, so a pattern added later applies to
    a failure already logged. A mark the deliverer wrote itself is dropped.
  - **Escalations.** `run` and the Orca coordinator park a task whose first finding is a runner fault with the class
    `tool_timeout` instead of `failed_test`, with the action in `needed`. Nothing reruns CI: the rerun is the user's.
  - **Limits.** The match is on text the deliverer quoted, so a pattern should be specific to the runner's own
    messages: a failing test that prints the same words would be routed to the user, who sees it fail again on the
    rerun. After the user's rerun passes, the deliverer has to run again to record the green checks.
  - **Tests.** New `tests/test-runner-faults.py`.
- **A judge or review round that ends at a usage limit runs again on another model family.** Until now the operator
  had to notice that the named judge was out of usage and rerun the round by hand (PR #99's rule in `8-WORKFLOW.md`).
  - **Families.** The new user-only setting `HARNESS_AGENT_FAMILIES` (default `claude=anthropic codex=openai`) says
    which model family each agent CLI runs. A fallback is an installed agent of another family than every agent that
    ran out and than the implementer's agent. The family that built a change never judges it as a fallback, and an
    agent the setting does not name is never one.
  - **Orca coordinator.** When a judge or reviewer worker fails without a verdict and its own error report (Orca's
    failure reason, the failed `worker_done` text, the last 15 lines of its terminal) holds a usage-limit notice, the
    coordinator starts the step again on the first allowed family and keeps it for the task, or escalates the task
    (`permission_denied`) with the reason each family was refused. It logs `usage-limit` and `round-fallback` events.
    A rate limit, an HTTP 429, an overloaded API and a timeout keep the `tool_timeout` retry.
  - **Other sessions.** The judge's and the reviewers' stop hooks let an agent stop whose final message is only the
    notice (at most 400 characters, no verdict) and log the event. `next` then adds `usage_limit`, `retry_on` and a
    sentence in `needed` to its `judge` or `review` answer, until a verdict of that kind is recorded.
  - **Evidence.** Judge and review verdicts record the agent CLI that ran the round and its family (`ran_on`), the
    `verdict` and `review` events carry `family`, and the receipt shows both (`judged_by`, `reviewed_by`, and a first
    line under VERIFIED). The factory contract declares the new fields and event kinds.
  - **Limits.** A worker that sits at its CLI's limit notice without ending is left alone. Claude Code runs
    `StopFailure`, not `Stop`, when a turn ends on an API error; the harness does not wire it. `run` and `ci-judge`
    start one command each and have no second family. The notices are the ones Claude Code 2.1.339 and Codex 0.174.0
    print.
  - **Tests.** New `tests/test-usage-fallback.py`; `tests/fake-orca.py` gained environment switches.

## 0.32.0 (2026-11-27)

This release journals the harness's external writes (ADR-011) and enforces task dependencies wherever a task starts
or is picked (ADR-017); both ADRs stay Proposed. It tightens the user-configuration and sandbox-record checks
(security fix), lets agents run the pinned engine from the engine cache or the plugin again, and rebuilds the
documentation around a short README. Upgrading is recommended. Existing projects upgrade through their reviewed pin
changes; read the entries' **Upgrading** notes first. In short: in thin mode, update the plugin and move the pin
together; a full install updates to get the new `PermissionDenied` settings hook; an external write with no known
result now parks the repository until the user reconciles it with `harness.py write-reconcile`, and with Codex or
OpenCode's version 1 plugin API every pull request or issue the agents create or edit does; a task whose
`(after: ...)` prerequisites aren't done no longer starts outside Orca either, and the user fixes the dependency notes
`doctor` warns about. The macOS self-test split changes only this repository's CI.

- The macOS self-test runs in two parts per Python at once (CI and tests only), so a 3-CPU runner no longer
  approaches the 45-minute limit, and the required check names stay the same. The Budget checks of
  `test-eval-replay.py` measure the hook's CPU time, so a loaded runner no longer fails them.
  `HARNESS_TEST_PART=1|2` runs one part locally. Nothing changes for an installed project.
- **Task dependencies hold wherever a task starts or is picked (ADR-017, Proposed).** `(after: 1.2, 1.3)` on a task
  line was enforced only by Orca. Now the shared start gate and task selection apply it too, in supervised sessions,
  `next` and `run`: a pending task whose prerequisites aren't `[x]` in the current worktree is `blocked`, and a task
  already `[WIP]` may resume. Agents can't change existing dependency notes. Missing references, cycles and work
  started early are warnings in `doctor`, `spec-check` and `verify` for this release.
  **Upgrading:** a task whose prerequisites aren't done no longer starts outside Orca. Run `doctor` after the update
  and fix the dependency notes it warns about yourself; agents can't edit them.
- **External writes are journalled, and one with no known result parks the repository (ADR-011, Proposed).** Before
  an in-scope write (a pull request created or edited, or an issue created, from the shell; the harness's own
  escalation issue and runner pull request; Linear receipt comments and moves), the harness records the attempt in
  the common git directory's `harness/writes.jsonl`, shared by linked worktrees. A write whose result wasn't observed
  is `indeterminate_write`: it may have happened, so nothing retries it, and scheduling and further in-scope writes in
  the repository park until the user reconciles it. The new user-only command `harness.py write-reconcile` lists the
  attempts; `write-reconcile KEY --observed <evidence>` or `--allow-retry <evidence>` releases one. A write the agent
  CLI reports no result for (Codex, OpenCode's version 1 plugin API) parks too; one Claude Code's auto mode refuses is
  withdrawn, through a new `PermissionDenied` hook.
  **Upgrading:** update the project (or, in thin mode, the plugin) to get the `PermissionDenied` hook. In thin mode,
  move the pin when you update the plugin: a 0.32.0 plugin on an older pin forwards each auto-mode denial to an engine
  without that hook, which prints its usage and changes no decision. With Codex or OpenCode's version 1 plugin API, each
  pull request or issue the agents create or edit parks the repository until you reconcile it. So does a call you
  decline at an interactive permission prompt (release it with `--allow-retry`) and, with `HARNESS_ESCALATE_GH="on"`,
  an escalation issue that `gh` fails to create.
- Agents can no longer run `harness.py hook` themselves, and code that imports the engine is also refused in an import list, from `scripts.harness.lib` or by a module-name string.
- **The shell checks read more of how a command writes around the CLIs' configuration and the sandbox's records
  (security fix).** A review of 0.31.0 found these, and they're now checked or refused:
  - The user-configuration check reads every redirection spelling the shell accepts, with the reader the other write
    checks use.
  - A relative copy (`rsync -R`, `cp --parents`) is checked at the path it writes.
  - A folder copied onto an existing folder (a recursive `cp`, `rsync` or `scp`) counts as written into, so it is
    refused where that folder holds protected configuration.
  - Deleting, moving or replacing a folder that holds the sandbox approvals or the private runs is refused wherever
    the project is, a project kept inside `~/.agentic-harness` included.
  - A command behind a program the hooks don't know is checked when it names a folder that holds protected
    configuration.
  - In thin mode, the engine cache, plugin and role-agents checks refuse writes in them, and deleting, moving or
    replacing a folder that holds them, so `cp a.txt ~/`, `cp -R src ~/` and `rsync -T /tmp/t src ~` work there as in
    a full install.
  - The sandbox's test of a runner before an interpreter, skipped until #96, runs again.
  **Upgrading:** the checks come with the engine: move the pin (thin) or update the project (full). Nothing else
  changes for a project. Upgrading is recommended.
- **The documentation matches main again (docs only).** The README, the ADRs' implementation notes and follow-up
  status, `backbone/HOOKS.md`, the SDLC page and its evidence diagram, the Orca skill and the `triple` pack's README
  were checked against the code after 0.31.0. ADR-003 to ADR-007 are listed as Accepted, as their headers have said
  since 11 and 13 November; ADR-006's and ADR-007's notes no longer say their status stays Proposed; ADR-004's and
  ADR-005's follow-up notes say PRs #88 and #94 merged them; HOOKS.md lists every user-only setting; the Orca skill
  covers thin installs; and `backbone/3-TASKS.md` no longer queues follow-ups that 0.31.0 shipped. No behaviour changed.
- **ADR-013 is Accepted (docs only).** Rolling out harness changes through pinned gates and human-merged waves was
  accepted on 23 November, and this repository's task 1.6 now triages only the ADR-003, ADR-004 and ADR-005
  follow-ups that haven't shipped. No behaviour changed.
- **The documentation is rebuilt around a short README (docs only).** The README now holds what the harness is, the
  four diagrams, install and thin-mode quick starts and a map of the docs. The rest moved, each part to one place: the
  diagrams' full explanation to `docs/sdlc/README.md`; installing, updating and thin mode to `docs/install.md`;
  enrolling, the machine guard and profiles to `docs/enforcement.md`; stack packs to `docs/catalog.md`; and working on
  the harness to `docs/development.md`. `docs/adr/README.md` is now the one table of ADR statuses, and
  `docs/research/README.md` indexes the plans and audits. Under Profiles, `backbone/HOOKS.md` now names `orca --pr` and
  the doctor's check of an unknown profile. No behaviour changed.
- Agents may again run the pinned engine from the engine cache or the plugin (its launcher or `harness.py`) with the
  commands agents may run, as the thin-mode session notes and the docs say. Since 0.31.0 the user-configuration check
  refused it as a change to the harness's machine settings. `pin`, `init --thin`, the user-only commands, another
  release in the cache and writes into `~/.agentic-harness` stay refused. **Upgrading:** the allowance comes with the
  engine, so agents get it once the project pins 0.32.0 (thin) or is updated (full).

## 0.31.0 (2026-11-22)

This release includes the harness-side prerequisites for factory integration: contract v1, provenance intake,
per-task budget accounting, external delivery with signed records, and the generic no-merge profile. It closes a
security gap: agents can no longer switch the harness off through the agent CLIs' user configuration. It also adds
the admission of reviewed third-party skill bundles (ADR-006), evidence and approval that go stale when the spec
changes (ADR-007), KMS and keyless signing with predicate v1 (ADR-005), the sandbox's Change-Class gate, DNS
allowlist, denial log and thin-install support with `run` able to start it (ADR-003), replay of refused hook calls
(ADR-002 (c)), and the verification, traceability and hook changes detailed below. Factory deployment remains
separate: use a reviewed project pin and aligned plugins, qualify the trusted adapter, and keep delivery credentials
and the signing key outside agent environments. Existing projects upgrade through their reviewed pin changes; read
the entries' **Upgrading** notes first. In short: Codex asks you to trust the project's changed hooks again, and the
first session start or `doctor` accepts the current user configuration, so check it first if agents ran unattended;
autonomous mode now needs the sandbox for schema work (`HARNESS_SANDBOX_REQUIRE`); rebuild the sandbox; with KMS or
keyless signing the signing job is `attest-oidc`, not `attest`; and a deploy gate that checks the predicate type by
hand moves to `verdicts/v1`.

- **Thin-install checks survive a release bump.** Fixed-version upgrade fixtures now use their own matching plugin
  checkout. Separate checks cover the current release's default version, both when its tag exists and when it is
  unavailable; changing `VERSION` no longer breaks unrelated thin-install tests. The sandbox checks ADR-003 added to
  them run from that checkout too.

- **Agents can no longer switch the harness off through the CLIs' user configuration (security fix).** Before,
  the hooks protected the project's `.claude/settings.json`, `.codex/` and `.opencode/`, but not the CLIs' user- and
  machine-level configuration. An agent could write `{"disableAllHooks": true}` (or an `env` block with `PYTHONPATH`
  and a `sitecustomize.py`) to `~/.claude/settings.json`, with Write or the shell, and Claude Code applied it within
  the same session. Now:
  - the file tools, `apply_patch` and shell commands are refused, in every role, on Claude Code's `~/.claude`
    settings, `~/.claude.json`, hooks, agents, skills, commands, plugins, rules and `CLAUDE.md`; Codex's
    `config.toml`, profiles, `hooks.json`, `AGENTS.md`, rules, agents and prompts; all of OpenCode's
    `~/.config/opencode`; the managed settings folders; and `~/.agentic-harness`. Also under `$CLAUDE_CONFIG_DIR`,
    `$CODEX_HOME`, `$OPENCODE_CONFIG_DIR`, `$XDG_CONFIG_HOME` and `$OPENCODE_CONFIG`, through symlinks, `~` and
    `$HOME`, and spelled in any case on a disk that ignores case (macOS: `~/.CLAUDE/Settings.json`). The
    `claude plugin|mcp|config` and `codex mcp|features` commands that change them are refused too, and so is an
    archive extracted, or a folder's contents copied, into the home folder or `~/.config` (`tar -x -C ~`,
    `unzip -d ~`, `rsync -a dir/ ~`), with its options read the way the tool parses them (bundled `tar -xC ~`,
    old-style `tar xCf ~`, `unzip -qod ~`, `cpio -iD ~`, `cp -t`, options after the operands, `TAR_OPTIONS` and
    `UNZIP`). So is an extraction that keeps the archive's absolute or `../` names (`tar -P`, `unzip -:`, `7z -spf`,
    `cpio --insecure`) or whose folder the hooks can't resolve. Reading them still works, and so does the rest of
    `~/.claude` (transcripts, auto-memory).
  - Agents can't start a nested agent session without the harness's hooks: `claude --bare`, `--safe-mode`,
    `--restricted`, `--setting-sources` without `project`, `--settings` that turns hooks off or names a file,
    `--agents` redefining a harness role; `codex -c features.hooks=false` (and other `-c` overrides of hooks, project
    trust or the shell environment), `--disable hooks`, `exec --ignore-user-config`; `opencode --pure`; or any of them
    with `CLAUDE_CODE_SIMPLE`, a moved home or config folder, `PATH` or `PYTHON*` set for it, also through `npx`.
    Their options count in every form the CLIs take: `-c=value`, `-cvalue`, `--config=value`, after a subcommand or
    the prompt; text after `--` is the prompt.
  - Session start, `doctor`, `run` and `orca` report as errors, and `run` and `orca` refuse to start on:
    `disableAllHooks`; managed `allowManagedHooksOnly` without the harness; an `env` block setting `PYTHON*`,
    `PATH`, `LD_*`/`DYLD_*`, `BASH_ENV`, `GIT_DIR` and the like, or `HARNESS_*`; the plugin turned off in thin mode; Codex hooks switched off or a
    hijacking `shell_environment_policy`; an OpenCode plugin removal. A change to a setting that runs a command or
    adds hooks (`apiKeyHelper`, `statusLine`, user hooks, plugins, MCP servers, Codex `hooks.json` and `notify`,
    OpenCode plugins) since the user last accepted it is an error too. The new user-only command `harness.py
    accept-agent-config` accepts it, and the first check in a repository accepts what it finds. A permission
    `allow` rule that pre-allows changing these files or harness files is a warning, not an error: the hooks still
    check those calls.
  - A new Claude Code `ConfigChange` hook (in `.claude/settings.json` and the plugin) keeps such a change from
    taking effect in a running session.
  - The installed `.claude/settings.json` (and a thin project's) sets `"disableAllHooks": false`, which outranks a
    `true` in the user's settings.
  - Every hook wiring runs `python3 -I`: the settings hooks, agent frontmatter hooks, the plugin's Claude Code and
    Codex hooks, `.codex/hooks.json`, the OpenCode plugin, the git hooks and the launcher's engine.
  - HOOKS.md and the README describe what stays open, and recommend a root-owned `managed-settings.json` with
    `"disableAllHooks": false` for unattended runs.
  **Upgrading:** update the project (or move the pin) to get the new settings hooks. Codex asks you to trust the
  project's changed hooks again in `/hooks`. The first session start or `doctor` after the update records the
  current user configuration as accepted. Check it first if agents ran unattended before this release.
- **Judge-round hygiene (docs).** Confirm each finding against the code before fixing it, and record disproved
  findings next to confirmed ones. Treat a short or unread review as a failed round, and if the named judge is out
  of usage, run the same round with another installed model family (guidance until the recorder and the launcher
  enforce this). Keep the judge brief unsteered. A person still reads the review notes and the receipt's
  "Not verified" list before merging. Operator text is in `payload/owned/AGENTS.md` and
  `payload/owned/backbone/8-WORKFLOW.md`; ADR-008 records the amendment.
- **A redirection isn't an argument of the gh or git call it follows.** The deliverer's gate read
  `gh repo view --json defaultBranchRef > /dev/null` (or `2>&1`, `&>file`, `</dev/null`, `>|file`) as `gh repo view`
  with a `>` or `2>&` argument and refused it as another repository; the same happened after a subshell,
  `( gh repo view --json defaultBranchRef ) 2>&1 | cat`. The gh and git checks now read a call's words without its
  redirections, operator and target, wherever they are written (`2>&1>out` too). A quoted or escaped `>` is still
  text, so `--body ">" --add-label automerge` is refused as before, and `-R x/y` or `--repo x/y` after a redirection
  is still refused as another repository. Other checks still see the redirections (a shell reading a file, writes).
  New regression tests pin the subshell forms that ADR-006's tokenizer (#93) fixed: `( gh repo view ... )`,
  `(gh pr ls)` and `-R x/y)`, which the deliverer gate's shell property had found at random. A false refusal, not a
  bypass.
- **Third-party skills are reference until the user admits a reviewed copy (ADR-006, Accepted).** The user records a
  vendor's or an SDK's skill bundle in `backbone/admissions.conf` (new, user-only like `tools.conf`): its path, an
  Accepted ADR that names it, source, revision, digest, purpose, compatible versions, dependencies, data destinations
  and license. `harness.py admission digest <path>` prints the digest of the files git sees under the path (tracked,
  or untracked and not ignored; a link counts as where it points; a link out of the bundle makes it inadmissible),
  and `harness.py admission` shows each record's state. While the bytes match and no revocation names them, the
  bundle's skills load and satisfy routes as any skill does; otherwise the bundle is reference: the Skill tool is
  refused, reading its SKILL.md doesn't count as loading it, edits routed to it are refused, and the shell checks
  refuse agents' commands that run its files (by path, as a shell's or interpreter's operand with its options read as the
  shell reads them (`sh -e f`, `bash -o errexit f`), on its stdin or through a pipe, through runners such as `timeout`,
  `xargs` and `find -exec`, in any letter case of the path or the shell), and, while such a bundle is present, commands whose
  code comes from an expansion or substitution, or from a relative path after a `cd` the hooks can't resolve. A bundle whose SKILL.md registers hooks, runs shell
  placeholders or pre-approves tools isn't admissible, and a file under an admitted bundle that its
  digest doesn't cover (one git ignores) doesn't run: admission grants no command or permission, and the tool
  contracts, shell checks and role scopes govern every call whichever skills are loaded. `[revoke sha256:...]` blocks
  those bytes in any `.claude/skills/` folder of the repository, even with a matching record; revocations are read
  from the working copy, the index, HEAD, the default branch and every commit the reflogs record together (so a
  rebase or reset that drops a local revocation doesn't lift it; agents' `filter-branch`, `filter-repo`, `reflog
  expire`/`delete` and `gc.reflogExpire*` settings are refused), and a line of the file that is neither an exact
  section header nor `key = value` (a header with a trailing comment, say) blocks every project skill bundle, and
  fails verify, until the user fixes it. Agents' git commands that would rewrite
  `admissions.conf`, `tools.conf`, `harness.conf`, the lock or `escalations.md` (checkout, restore, stash, reset,
  cherry-pick, revert, apply, am and others) are refused. verify refuses a commit whose admitted
  bundle doesn't match its record, one that changes the admissions (the user commits it with `HARNESS_VERIFY=off`; a
  pull request needs the `harness-change-approved` label), and, even with the label, one that brings revoked bytes
  back or removes a revocation. doctor and the session-start note report the problems. Separately, an agent's Skill
  call is refused when any skill or command in the repository the name can reach (folder name, frontmatter `name`,
  nested `.claude/skills/`, namespace) registers hooks or runs `` !`...` `` or ```` ```! ```` placeholders, as
  Claude Code finds them, or has a frontmatter the harness can't read (a `...` document end included): Claude Code runs those as it loads the skill,
  outside every tool call the hooks see. Compatibility, dependencies and data
  destinations are recorded, not checked, and other plugins' bundles, outside the repository, can't be admitted; the
  ADR's implementation notes list what is deferred and why.

- **The shell checks read a redirection written against a word as the shell does.** `sh<f`, `bash<f`,
  `python3<f`, `env sh<f` and `(sh)<f` ran `f` as a program from stdin, and a revoked bundle's script with it,
  past the stdin-program rule and the bundle check, because the redirection stayed part of the command's word; so did
  `harness.py snapshot>/dev/null` past the user-only command check, and `rm AGENTS.md>/dev/null`, `echo x 12>f`,
  `echo x>|f` and `echo x>&f` past the protected-path check. Commands are now split into words with each redirection
  operator (`<`, `<<`, `<<<`, `<&`, `<>`, `>`, `>>`, `>|`, `>&`, `&>`, `&>>`, and the descriptor digits written
  against it) apart from the words around it, in every check that reads command words, the deliverer's gate
  included; a subshell's redirection gives its commands their input (`(sh)<f`, `(cd d; sh f)`), and `<>f` counts as
  stdin. `busybox` runs the applet it names (`busybox sh f` is `sh f`; `ash` and `hush` are shells), and a case
  item's or a function's command (`case x in x) sh f;; esac`, `f () { sh f; }`) is read as the command it is.
  Everyday commands with attached redirections (`echo hi>out.txt`, `sort<in.txt`, `python3 script.py>log`) stay
  allowed, and a quoted `>` (`echo 'x>AGENTS.md'`) is no longer taken for a write.

- **Refused hook calls can be replayed against a rule or engine change (ADR-002 follow-up (c)).** When a hook refuses
  a call, the harness keeps its input in `.git/harness/captures/` (never committed), and it keeps the 20 newest
  distinct allowed calls per gate, so a false block can be measured too; an allowed file change keeps only its path,
  size and digest, never its content, and isn't replayed. Secrets are replaced first, by shape (private-key and other
  non-public `BEGIN` blocks, AWS, GitHub, GitLab, Anthropic, OpenAI-style, Stripe, Google, npm and Slack tokens, JWTs,
  32+ character runs that look random), by flag (`-p<password>`, `-u user:<password>`, `--password <value>`, passwords
  and token-like user names in URLs) and by name: any value given to a name or field holding key, token, secret, pass,
  pwd, credential, auth or cookie, in any case, quoted values whole. A token keeps its prefix and length, so the rule
  that refused it still fires. The project and home folders become placeholders. Every pattern is linear and text is
  cut before it is redacted, and a hook writes its refusal before it captures the call, so capture never delays an
  answer past Claude Code's hook timeout. At most 100 refusals are kept per gate; a flood evicts its own captures first
  (the session with the most, then the reason given most). An input over 64 KiB keeps only its metadata. Each capture
  says whether its outcome depends only on the input and the rules (shell checks, guardrail rules, tool contracts,
  protected paths, scopes, the deliverer's gate) or also on state (the task, spec, verdict and skill gates, the kill
  switch, install folders, GitHub labels, a path through a symlink), and why. `harness.py report --json` gives each
  harness candidate an `id`, `kind`, `reason`, `tasks` and its captures by id and digest; the text report prints the
  ids. `harness.py eval export <candidate-id>|--refusals|--allows [--out DIR]` writes reviewable fixtures (input,
  expected outcome, the reason a refusal must still give, provenance, redaction note) into `.git/harness/eval-drafts/`,
  never committed, and leaves out any whose input still looks like it holds a secret. Judge-fail and escalation
  candidates become eval prompts, which aren't replayed. `backbone/evals/` is the user's, like `tools.conf`: the hooks
  refuse agents' writes there by any path (and in another worktree of the repository), `eval export` itself refuses an
  `--out` that resolves there, and verify refuses commits that change it. Agents can't write the harness's records in
  the git folder either. `harness.py eval replay [DIR] [--engine <harness.py>] [--json]` runs the state-free fixtures
  through `hook pre-tool-use` in a throwaway checkout of the project's rules and settings; for `backbone/evals/` (the
  default) it reads the fixtures committed at HEAD and names the files the work tree changes there. It reports each one
  as still as expected, newly allowed (a hole), newly blocked (a false block), blocked for another reason, skipped (with
  why) or an error, and exits 1 on any but the first and skipped, and on a missing folder or no committed fixture. The
  refusal reasons in the event log and the command names in the out-of-band snapshot are redacted the same way. CI
  doesn't run the replay yet.
- **git's own options, runners and command names the hooks can't read.** Three more spellings got past the shell
  checks. git's options that take a value (`-C`, `-c`, `--git-dir`, `--work-tree`, `--namespace`, `--super-prefix`,
  `--config-env`, `--attr-source`, as `--git-dir .git` or `--git-dir=.git`) are read before its subcommand, so
  `git --git-dir .git push` is a push under external delivery and in the deliverer's gate. Runners are looked through
  with their own options and operands, nested too (`timeout -s KILL 5 rm -rf .git/harness`, `nice -n 5 ...`,
  `sudo -u x -E bash -c '...'`, `stdbuf`, `caffeinate`, `ionice`, `chrt`, `taskset`, `setsid`, `doas`, `unbuffer`,
  `script`, `xvfb-run`, `flock`, `chronic`, `watch`, `su`); `env -S`, `script -c`, `flock -c`, `su -c` and `watch` are
  read as `sh -c` with their command line. A program the hooks don't know is checked from the first word after it that
  starts a command, and refused only when that command would be. A command whose name comes from a command
  substitution or a variable the hooks can't resolve is refused (`$(echo ... | base64 -d)`, `X=$(...); $X`), unless
  the program's own name is written out (`"$(git rev-parse --show-toplevel)"/tools/build.sh`); a trap's commands are
  checked as commands (`trap 'rm -rf .git/harness' EXIT`). The no-merge profile reads `gh pr merge` behind runners
  and after `-R`.

- **Shell functions, hidden -c programs and git subcommands from variables.** Three spellings got past the agent shell
  gate. A function body (`f() { rm -rf .git/harness; }; f`, `function f { ...; }`, `f() ( ... )`) is now checked as
  the commands it is, and again at each call with the call's arguments; calling a function whose body the hooks can't
  read is refused. `sh -c`, `bash -lc` and `eval` are read with the variables the command sets resolved, and refused
  when their program comes from a command substitution or a variable the hooks can't resolve (`sh -c "$(echo ... |
  base64 -d)"`). Under external delivery, and in the deliverer's gate, a git subcommand from a variable is read as
  the command sets it (`P=push; git $P`, `set -- push; git "$@"`, a loop's list) and refused when it can't be
  resolved (`git $(echo push)`). These checks stay defence in depth: credentials, CI's verify and human review are
  the boundaries.
- **A spec change makes the evidence and approval given on the earlier text stale (ADR-007, Accepted; first slice).**
  Judge, review and tester records now carry the spec fingerprint (the grill's: the spec except its `Approved-by:` lines,
  and every ADR it references) next to the code fingerprint. A pass counts only on the code and the spec it judged, so
  any change to the spec but its `Approved-by:` lines (a criterion, a constraint, an assumption, the Change-Class, or
  only a reworded sentence) or to a referenced ADR sends the task back to the griller, the judge, the tester and every
  review lens even when the code is the same. Finishing a task (the hook, `finish`,
  pre-commit and CI `verify`) now passes the start gate again, as HOOKS.md already said verify did: a spec whose
  approval the user removed to change it needs a current grill pass and their approval again. Verify also refuses a
  commit that changes an approved spec while its `Approved-by:` lines stay as they were, since that approval was given
  on the earlier text (the user approves the new text with a new line; in CI the `harness-change-approved` label lets
  it through). A range is checked commit by commit, so an approval removed with the change and given again later with
  the same line is a renewal, and a change committed under the old approval passes once a later commit changes the
  `Approved-by:` lines. Verify can't tell who wrote an `Approved-by:` line: a commit that changes an approved spec
  and the date on its approval line together passes it, as before; the snapshot of protected files is the check on
  that. `next` routes a changed `[WIP]` task to `grill`, `approve`, `test` and `judge` with a `reason`; `state
  --json` gives the judge verdict's `stale` (`code`, `spec` or `unrecorded`); the receipt refuses a pass on an
  earlier spec and names the spec and code it was judged on (`judged_on`). Stale passes stay in the append-only
  history. Upgrade note: a judge, review or tester record from an earlier release has no spec fingerprint, so it
  counts as stale: run them again for tasks in progress. ADR-007's implementation notes hold the audit (P0) this
  slice came from, and what it leaves out.
- **Text under a spec's `## Approval` heading is part of the spec (ADR-007).** The grill fingerprint, the freeze on an
  approved spec, verify and the risk assessment left out the whole Approval section, but the gates read acceptance
  criteria from anywhere in the spec, and the template puts Approval last, so a criterion appended to a spec landed
  there: rewording it left the grill and judge passes current, an agent could change it after approval, and policy
  approval didn't see a risk term in it. Only the `Approved-by:` lines (and comments and blank lines in that section)
  are left out now. Upgrade note: a spec with other text under `## Approval` gets a new fingerprint, so its grill and
  judge passes go stale: grill and judge it again (its approval stays). A note that goes with an approval belongs in
  the `Approved-by:` line or in a comment.
- **Attestations: approved harness changes, a verify helper, predicate v1, KMS and keyless signing (ADR-005,
  follow-ups).** Built and tested locally; the cloud and Sigstore paths are not run end to end yet (the ADR's
  "Follow-up status" says what was and wasn't tested).
  - A push merged from a pull request labelled `harness-change-approved` now gets a statement, as the pull request's
    check passed with the label. The `attest` job reads the pull requests of the pushed commit, and the engine the push
    starts from (`harness.py approval-check`) approves only the one merged as that commit, carrying the label, whose
    merge is the whole push (a squash, the rebase of one commit, or a merge commit of the previous tip and its head).
    The statement says `allowUserChanges: true` and names the pull request. The job needs `pull-requests: read`.
  - `harness.py attest verify <statement> <bundle> --key <key> --commit <id>` has cosign check the signature, then
    checks a policy on the statement the bundle signs: the predicate type, the commit (or `--tree`, the code) subject,
    `result: "PASSED"`, the spec, judge and review gates on (`--require NAME=VALUE` for more), and no
    `--allow-user-changes` unless `--accept-user-changes`. `harness.py attest policy` applies the policy alone.
  - The predicate type is now `https://github.com/soyPeter/agentic-harness/attestation/verdicts/v1`: v0.1 (never
    released) plus `verification.approval`. `attest` writes v1; `attest verify` and `attest policy` read both. A
    breaking change to v1 gets a new type.
  - Signing modes in `backbone/harness.conf`, user-only and read at the commit the push starts from:
    `HARNESS_ATTEST_SIGNING` is `key` (the default, the secret as before), `kms` (`HARNESS_ATTEST_KMS_KEY`, a
    `gcpkms://`, `awskms://`, `azurekms://` or `hashivault://` key, used through the job's OIDC token as
    `HARNESS_ATTEST_KMS_IDENTITY`) or `keyless` (Sigstore's public Fulcio and Rekor, an explicit opt-in that publishes
    the workflow's identity for good). One source at a time; a misspelt mode refuses; the key and KMS paths can't fall
    back to keyless. `harness.py signing-check` decides, and `ci-protect --attest` states the mode.
  - Only kms and keyless signing get GitHub's OIDC token: `attest-route` (no secrets, outside the environment) reads
    the mode at the previous tip and starts `attest` (key, no `id-token`) or `attest-oidc` (`id-token: write`), which
    run the same steps; the engine in each refuses the other's modes. The KMS login happens inside each step that uses
    the KMS key, so the cloud's variables and the Vault token reach no other step, and its token and credential files
    are deleted when the step ends.
  - Durable storage (release assets, OCI) is deferred.
  **Upgrading:** the `attest` job's first step now decides whether there is anything to sign with, so a project
  without a key and without signing settings still does nothing. With kms or keyless signing, the run's signing job is
  `attest-oidc`, not `attest`: a rule or dashboard that looks for the `attest` check by name needs both. A deploy gate
  that checks the type by hand (`cosign verify-blob-attestation --type`) moves to `verdicts/v1`.
- **ADR-003's follow-ups have a dated status.** Follow-ups 1 (DNS), 4 (the gate), 5 (`run` starting the sandbox),
  8 (denial log) and 9 (thin installs) are done, each in its own entry below. Deferred, with the reason in the ADR:
  2 (brokered credentials: a broker means TLS interception or an API relay, a trust decision of its own), 3 (pinning
  the whole image: needs a registry and a signed publishing workflow), 6 (Orca's workers in the sandbox: Orca launches
  them on the host, and worktrees' git metadata lies outside what the sandbox mounts) and 7 (a first isolated backend:
  needs its own ADR, a vendor account and the egress parity checks).

- **`run` on the host can bring the sandbox up itself (ADR-003 follow-up 5).** With the new user-only
  `HARNESS_SANDBOX_START=on` (default `off`), `run` brings `.devcontainer/harness-agent/` up with the devcontainer CLI
  before each session, has the harness inside run `doctor`, and refuses every session when either fails. Each session
  runs in the agent's container with the agent command the sandbox defines and the harness settings your environment
  sets; its timeout is enforced inside the container, and the runner removes the sandbox's containers after each
  session; it refuses to start while the project's sandbox is already up. `doctor` reports an error without the
  devcontainer CLI, `docker`
  or the sandbox files, and `run --worktree` is refused in this mode. A dry run says it would bring the sandbox up.
  `tests/test-sandbox-evidence.py` covers when `run` may start; `HostRun` in `tests/test-sandbox-egress.py`
  (`HARNESS_E2E=1`) runs sessions in the real sandbox from the host, a timed-out one included.
  - `devcontainer up` runs parts of the sandbox's definition on the host, and an agent in the sandbox can write the
    workspace, so `run` brings up only a definition this machine trusts: the engine's own copy in thin mode, or one
    you approved with the new `harness.py sandbox-approve` (recorded in `~/.agentic-harness/sandbox-approvals.json`).
    A changed, added or removed file in `.devcontainer/harness-agent/` stops the run before `up`, and `doctor` says
    so. `run` brings up a private copy of the definition (in `~/.agentic-harness/sandbox-runs/`), checked after it was
    copied, so a change made after the check never reaches `devcontainer up`; each run's copy is its own and removed
    afterwards, and a bind mount the copy would resolve differently, one into `~/.agentic-harness`, or a symlink in the
    definition stops the run. The Compose project is named by the harness, and the containers are removed after every
    session, so nothing an agent changes inside them reaches the next. After `up`, the host's own code checks, with an
    absolute interpreter and no environment, that the agent's container isolates its sessions. Each session gets a
    fresh `~/.claude` (a tmpfs over every named volume the agent writes to), so Claude Code's credentials must come
    from the environment (`CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`); the image's root-owned managed settings
    keep the harness's hooks on whatever a user settings file says. Only the shipped definition counts as a
    `container`: in thin mode `run` compares its files byte for byte with the release's copy (as bytes split on `\n`,
    not as Docker, Compose or the devcontainer CLI would read them) and allows only a `HARNESS_FIREWALL_ALLOW` host
    list in double quotes, resource limits (`cpus`, `mem_limit`, `memswap_limit`, `pids_limit`) right after a
    service's `build: .` line, another tag or digest of the base image's repository in the Dockerfile's
    `ARG HARNESS_SANDBOX_IMAGE=` line, and a `workspaceFolder` under `/workspace`. Anything else, the agent command
    `HARNESS_AGENT_CMD` included, makes it `custom`, a new isolation class below `container`: `run` brings it up once
    you approved it, and its judge passes record `custom`, so the default gate refuses schema work there; a full
    install's definitions are always `custom`, and so is a container no `run` marked as brought up from the shipped
    definition (one an editor opened, say). `run` prints the class the host found in each session's sandbox. Even
    approved, a definition that reads files outside its folder (`extends`, `include`, `env_file`, `secrets`,
    `configs`, an outside build context) or acts on the host (`initializeCommand`, `mounts`, `runArgs` and the like in
    `devcontainer.json`) stops the run, and a docker buildx file entitlement failure says what to do. In a full install `run` executes the
    workspace's own `scripts/harness/`, which the sandbox can write too: use thin mode with `HARNESS_SANDBOX_START=on`. Agents can't change
    the definition, write the approvals or run `sandbox-approve`. **Upgrading:** approve a full install's sandbox once
    before turning `HARNESS_SANDBOX_START` on, and again after you or an update change it; in a thin project, a
    sandbox whose agent command you changed in `docker-compose.yml` now needs your approval too, and records `custom`.

- **No data leaves the sandbox in DNS queries (ADR-003 follow-up 1).** `egress.py` now also answers DNS in the
  `egress` container: it resolves a name, over UDP or TCP, only when it is on the published allowlist (exactly, in any
  case), and answers NXDOMAIN otherwise, logging the name in the denial log. `init-firewall.sh` redirects every DNS
  query a process other than root makes, to any resolver, to it, drops port 53 to anywhere else, and keeps everyone but
  root away from Docker's resolver on `127.0.0.11`. The query sent upstream for a listed name is rebuilt from the name
  alone (lower case, a fresh id, no EDNS or other section), and a name with a label no host name has (a dot inside it,
  a space, a control byte) gets FORMERR. DNS over HTTPS to an allowlisted host, and domain fronting through an
  allowlisted CDN, remain possible: TLS isn't inspected. `tests/test-egress-dns.py` checks the resolver's rule through its
  command line, with a property check; `tests/test-sandbox-egress.py` (`HARNESS_E2E=1`) checks it in the real sandbox,
  against other resolvers and Docker's own. **Upgrading:** rebuild the sandbox; a tool that needs a host off the
  allowlist now fails to resolve it instead of failing to connect, so add the host to `HARNESS_FIREWALL_ALLOW`.

- **The sandbox logs what it denies, and the receipt cites it (ADR-003 follow-up 8).** Every outbound packet the
  `egress` container's rules drop is logged first (NFLOG, up to 50 a second), and the new `egress.py`, now the
  `egress` container's main process, appends one line per packet to `/run/harness-egress/denials.jsonl` (target
  address, port, protocol and the sending uid), which the agent mounts read-only. Each judge pass in a container records
  `egress_denials` in its sandbox evidence (since when, how many, the ten targets denied most, the log's sha256), and
  the receipt cites them; an `egress` container from before the log shows "not logged". A target shows only the
  characters of a host name, address and port (`?` for any other, at most 255), so a name the agent asked for can't
  add lines to a receipt or a pull request. Covered by
  `tests/test-sandbox-evidence.py` and, in real containers, `tests/test-sandbox-egress.py` (`HARNESS_E2E=1`).
  **Upgrading:** rebuild the sandbox.

- **Thin projects get the sandbox (ADR-003 follow-up 9).** `init --thin`, `pin` and `update.sh --to-thin` install
  `.devcontainer/harness-agent/` from the pinned release. `pin` and `--to-thin` update the sandbox files nobody edited
  and keep an edited one, writing the release's copy to `<file>.harness-new` and exiting 1, as `update.sh` does; the
  lock records their hashes under `kept`. When the container starts, the new `thin-engine.py` fetches the release the
  project pins (from `HARNESS_ENGINE_SOURCE`, passed in from the host, or GitHub), checks it is the pinned commit, and
  links it into `~/.agentic-harness/plugins/`, which the agent's container names in `CLAUDE_CODE_PLUGIN_DIRS`: every
  Claude Code session in there loads the pinned plugin, and its judge passes record the container like a full
  install's. Run the harness there with `python3 ~/.agentic-harness/plugins/agentic-harness/plugin/launcher.py`.
  Inside the image, `doctor` reports an error (so `run` and `orca` refuse) when a thin project's sessions wouldn't load
  exactly the pinned plugin. `tests/test-thin-install.py` and `tests/test-thin-convert.py` cover the files and the
  check; `ThinSandbox` in `tests/test-sandbox-egress.py` (`HARNESS_E2E=1`) brings a thin project's sandbox up for real.
  **Upgrading:** a thin project gets the sandbox with its next `pin`; rebuild the container after it.

- **Unattended schema work needs the sandbox (ADR-003 follow-up 4).** A new user-only setting,
  `HARNESS_SANDBOX_REQUIRE`, names the isolation class each Change-Class needs, as space-separated
  `<class>=<isolation class>` pairs; a pair also covers the classes above it on the ladder. The default, `auto`, is
  `schema=container` in autonomous mode and nothing in supervised mode; pairs you set apply in both. A task of such a class
  starts only in a session whose own sandbox has that class, and finishes only when its latest judge pass recorded one:
  `start`, `finish`, an agent's edit of `3-TASKS.md` and `verify` (pre-commit and CI, from the recorded evidence) all
  refuse otherwise. While it is `[WIP]`, a session without that sandbox may only read: its write and exec tool calls,
  and tools without a contract, are refused. A judge pass recorded before the evidence, an unknown isolation class or backend, and a value that
  can't be read refuse too; the last is a doctor error. `run` skips such a task before starting a session for it
  (exit 1), and `receipt` says what the class requires and whether the judge pass met it (`sandbox_required` in
  `--json`). **Upgrading:** supervised projects see no change. In autonomous mode, schema work now has to start in,
  and be judged in, `.devcontainer/harness-agent/`; a schema task judged on the host before the upgrade needs a judge
  pass in the sandbox to finish, and the Orca coordinator's workers, which run on the host, can't do schema work. Set
  `HARNESS_SANDBOX_REQUIRE=""` in `backbone/harness.conf` to keep the earlier behaviour, or `schema=container` to ask
  for the sandbox in supervised mode too. `tests/test-sandbox-gate.py` drives the gate through every entry point, with a property check of
  the ladder; `tests/test-sandbox-egress.py` (`HARNESS_E2E=1`) starts and judges schema work in the real image and
  finishes it on the host.

- **Outward events say what ran; a Source heading and a budget word say less.** `outward` events are logged by
  post-tool-use, once the call has run, with `result` (`succeeded`, `failed`, or `unknown` where the agent CLI doesn't
  say: Codex, OpenCode's version 1 API; the OpenCode adapter now passes OpenCode's status), and cover spellings the deliverer's
  gate can't read (`command git push`) and GitHub API writes (`api-write`). A `## Source` section without a
  `- Sender verdict:` line is no longer taken for an untrusted request. The key proxy's refusal is recognised only
  from an HTTP 402 in the agent's own error report, not from any mention of a budget in the session's output.

- **One run per task on every runner path, and no pushes from any role under external delivery.** `run` without
  `--only` now locks each task it drives as `run --only` does, and `orca` leaves out (and holds) the tasks it drives,
  so one task can't run twice at once from any worktree. Under `HARNESS_DELIVER="external"`, where the boundary is that the
  lane holds no push credential, the hooks add defence in depth for every agent and the main session, not only the
  deliverer: `gh` runs its read subcommands and `gh api` reads only, and git runs no push-capable subcommand (`push`,
  `send-pack`, `http-push`, `subtree`, `submodule foreach`, `lfs push`), no `-c`, `--config-env` or `--exec-path`, no
  config write or alias, no `git-*` program directly, and no git or gh through `xargs`, `parallel` or `find -exec`;
  each command is classified by its parsed words (`gi''t push` is `git push`), and a command named by an expansion
  (`G=git; $G push`) is refused. `ci-judge` refuses to start with `HARNESS_DELIVERY_KEY` set, like `run` and `orca`.

- **The task's cost ledger fails closed and counts a killed session.** `run` reserves each session in the ledger
  before it starts, for what is left of `HARNESS_TASK_BUDGET_USD`, and settles it with the cost when it ends, so a
  run killed during a session still counts it. A ledger that can't be read or is corrupt read as $0 and then crashed
  the run; now, with a budget set, it stops the task before any session and escalates it (`budget`), as does a ledger
  that can't be written, or one that is missing while any record shows the task ran before (a
  marker in `.git/harness/ran/`, a run log, or the new `run-session` event), so wiping the ledger and the event log
  together doesn't reset the budget. The receipt's `cost` adds `unsettled_sessions`, or `error` when the ledger can't be read.

- **delivery-record checks the trusted clone's verify, and can sign the record.** The report now carries `verify`:
  the range, head and exit status of the trusted clone's `verify --range`. `delivery-record` refuses it unless the
  verified head is the task's `HEAD` and the range ends there, and `delivered` needs verify to have passed. With
  `HARNESS_DELIVERY_KEY` set (a secret in the factory's environment, only for `delivery-record` and `next`), the
  record is signed and `next` counts only signed records, each for its own task, so a line an agent's own code appends to the event log can't
  mark a task delivered. `run` and `orca` refuse to start while the key is in their environment, since a session could read it from
  its parent process. Without the key, `next` trusts
  every record, as before.

- **Agents write nothing in the git directory.** The file tools could write `.git/harness/events.jsonl` or a task's
  cost ledger (the implementer's scope didn't cover `.git/`), and from a linked worktree the shell could delete the
  ledger in the shared git directory by its absolute path. Every agent and the main session are now refused any write
  to `.git`, the worktree's git directory and the repository's common one, with the file tools or the shell, by a
  relative or an absolute path, by a glob matching it, by `find -delete` or a writer run by `find -exec` or `xargs` that
  can reach it (`find . -name '*.jsonl' -delete`; pruning `.git`, or `-name` patterns that match nothing there, keep
  `find . -name '*.pyc' -delete` allowed), by `$PWD/.git/...`, through a variable or loop the command sets, or after
  `cd`, `pushd` or `popd`. A write or delete whose target can't be resolved at all (a command substitution other than
  `mktemp`, a `read` variable, an unset variable) is refused. Reads stay allowed. **Behaviour change:** a supervised session can no longer write
  `.git/info/exclude`; use `.gitignore`.

- **Agents run no program the hooks can't read.** For every agent, an interpreter or a shell reading its program
  from stdin (a pipe, a file redirect, a process substitution) is refused unless the program is a literal heredoc or
  here-string; `env -S` is read as the command it splits, `awk` may not run commands, and git may not be given one to
  run (`git -c` or `git config` with a `!` alias, `core.sshCommand`, `core.pager`, helpers, filters). `xargs`,
  `parallel` and `find -exec` may not run a shell, or an interpreter whose program comes from their input, nor (`xargs`,
  `parallel`) a writer unless a `find` that can't reach `.git`, or `git ls-files`, feeds them. **Behaviour change:**
  `echo 'print(1)' | python3`, `echo ls | sh`, `find tests -name '*.py' -exec python3 {} \;`, `git -c core.pager=...`
  and awk's `system()` are refused; put the program in a file or a heredoc, and use `--no-pager`. Reading the
  harness engine's text in `python3 -c` is allowed again; running or importing it stays refused.
- **Agents can't start a user-only command by another spelling.** The shell gate refused `harness.py run`, `linear`,
  `intake` and the other user-only commands only when `harness.py` and the command were in fixed places, so
  `python3 -B -I .../harness.py intake`, the thin launcher, `-m harness`, a script or command from an expansion, a
  shell function, `xargs` or `find -exec`, the engine's source on an interpreter's stdin, `-c` code with `runpy`, or a
  copy of the engine went through; an agent in autonomous mode could file
  a trusted task with `intake`. The gate now finds the engine and its command wherever they are, refuses running the
  engine from code and copying, linking or aliasing it, and keeps the dry runs allowed. `intake` and `linear import`
  no longer refresh the out-of-band snapshot, so if an agent runs them anyway, their writes show as tampering and the
  task in progress is escalated (autonomous mode).

- **Delivery from a trusted clone (ADR-008, follow-up 4).** `HARNESS_DELIVER="external"` (user-only) is for a lane
  that holds no GitHub credential. `next` returns `deliver` with no role and `external: true` for a finished,
  committed task, and `run` ends it there with outcome `ready-to-deliver` instead of retrying or escalating it.
  `harness.py delivery-plan <id> [--base <branch>] [--pr-labels a,b] [--json]` says what the factory pushes and opens:
  the branch, base, head commit, PR title and body (the receipt and the reviews' follow-ups) and the labels to add and
  remove, under the deliverer's rules (only the receipt's `risk:*` and `class:*` labels, one `risk:*` label that only
  goes up); an escalated task gets a draft PR naming the escalation. `harness.py delivery-record <id> <report.json>`,
  refused to agents, records the trusted clone's outcome as the `deliver` event `next` reads, with the checks the
  deliverer's report gets: the pushed head is the task's `HEAD`, `delivered` needs green or no checks, and `hold` and
  `ci-failed` need findings with owners. In external mode a deliverer in the lane pushes nothing and its report isn't
  recorded. Doctor checks `HARNESS_DELIVER` is `on`, `off` or `external`.

- **Intake with provenance and the trusted-sender verdict (ADR-008, follow-up 2).** `harness.py intake <request.json>
  [--json]` turns a request from an agent factory's doors (Slack, GitHub, Linear, the clock) into a pending task. It
  allocates the id (`intake.<n>`) under a lock shared by the repository's worktrees, writes a draft spec whose frozen
  `## Source` section records the contract version, door, channel, message, URL, sender, the factory's sender verdict,
  when it arrived, the dedupe key and the text's SHA-256, quotes the request in Context as source material, adds the
  task line and logs an `intake` event. The same `dedupe_key` returns the existing task and writes nothing. An
  `untrusted` sender's task is escalated (kind `intake`) and, once a person resolves that, its Source counts as a risk,
  so policy approval never reaches it. Request text is data from any sender: the quote is escaped so that a heading,
  fence, comment, HTML or approval line in it stays text, and the title keeps only plain characters, so it can't mark
  the task `(light)` or BLOCKED. The hooks refuse any change to a `## Source` section, and `verify` refuses one in a
  range. `linear import` writes the same section (`--sender`, `--sender-verdict`; trusted by default, since the user
  runs it) and keeps the same plain characters of a ticket's title: a ticket titled `... (light)` could put its task
  on the light lane before. The analyst keeps Source and rewrites Context. Agents can't run `intake`.

- **A spend cap per task that survives resumes (ADR-008, follow-up 3).** `HARNESS_TASK_BUDGET_USD` (user-only, set
  by the factory for the `run` process) is what one task may spend across all its sessions. Each runner session's cost
  goes to the task's ledger in the shared git directory (`.git/harness/costs/task-<id>.jsonl`), which outlives the run
  and the worktree. Once the ledger reaches the budget, `run` starts no session for the task and escalates it with the
  new kind `budget`. While a budget is set, a session that ends in an error naming HTTP 402 or a budget is taken for
  the key proxy's refusal: the cost is recorded, the task is escalated (`budget`) and the run stops, since the day's
  cap may refuse the next task too. `run-budget` events say which cap (`scope`: `run`, `task` or `proxy`), and the
  receipt shows the task's cost (`cost` in `--json`). The per-day cap and booking each call before it goes out stay
  with the factory's key proxy. `HARNESS_RUN_MAX_COST` is unchanged.

- **A no-merge profile not tied to Triple (ADR-008, follow-up 10).** `HARNESS_PROFILE="no-merge"` (user-only, or added
  by the environment, which can't lift it) brings the `triple` profile's merge refusals to any project, such as the
  agent software factory's lanes, without Triple's catalog pack: the shell gate refuses `gh pr merge` and GitHub's
  merge API for every agent, the tool gate refuses merge tools, `orca` refuses `--merge` and `--trust`, and
  `orca-nightly` refuses to start. `enroll --profile no-merge` writes it and refuses `--automation`, whose schedule
  merges unattended, but allows `--protect`, which requires the harness checks. Doctor accepts it.
  `tests/test-no-merge-profile.py` runs the whole decision table: each merge path, for each profile in `harness.conf`
  and in the environment.

- **A versioned contract for an outside runner (ADR-008, follow-up 1).** `harness.py contract [--json]` states the
  contract versions the engine serves (version 1) and declares what a runner such as the agent software factory may
  rely on: the fields `next`, `state`, `receipt` and `escalations` always answer with, the steps `next` returns, and
  the event kinds with their fields. Within a version fields are only added. `harness.py escalations --json` lists the
  open escalations with `task`, `kind`, `class`, `playbook`, `reason`, `needed`, `status` and `at`, and the count per
  failure class. Every event in `.git/harness/events.jsonl` carries `v`, the contract version. A new `outward` event
  records each outward write: a push, a pull request created or edited, or a label created by a Bash call the hooks let
  through (with the agent's role), and the GitHub issue, push, pull request and Linear comment the harness makes
  itself. `run --only <id>` holds a per-task lock in the shared git directory, so a second run of the same task from
  any worktree is refused (`run: locked`). `tests/test-factory-contract.py` pins the version 1 fields.

- **The traceability matrix comes with each pull request, and the export can be archived and signed (ADR-004,
  follow-ups).** `harness-verify` writes the HTML matrix of a pull request that verifies with the base branch's
  engine, the one that verified it, so the pull request can't change what describes it, and uploads it as the
  artifact `harness-traceability`. An engine from before `trace export` writes none and the check still passes.
  `trace export --format reqifz` writes a ReqIF archive: the ReqIF document plus `receipts/<task>.txt`, the receipt of
  each task whose judge pass is on the current code, named from the task with an `xhtml:object`. In ReqIF, a
  criterion's result and the judge's verdict are now enumerations (`Harness.Result`, `Harness.Verdict`) instead of
  strings, so ALM tools can filter on them. `harness.py trace link <matrix-url> [--task ID]` prints the comment that
  links a matrix and names its commit; the deliverer adds it to the pull request's body once CI passes, and
  `linear receipt <task> --matrix <url>` adds it to the ticket's receipt comment. When ADR-005 signing is set up, the
  push job also writes the `.reqifz` with the engine the push starts from, signs it with the attestation's signer (the
  key, the KMS key or keyless; `cosign sign-blob`) and uploads it as `harness-traceability-signed`.
  **Upgrading:** a ReqIF import mapping that read `Harness.Result` or `Harness.Verdict` as text now gets enumerations
  with the same names and values.

- **The harness as the gate inside the agent software factory (ADR-008, Accepted; docs only).**
  `docs/adr/ADR-008-harness-inside-agent-factory.md` decides how the harness sits inside an always-on factory that
  takes work from Slack, GitHub and Linear. The factory owns the doors, the sender check, identity and keys, lanes,
  the watchdog, the janitor and the clock. The harness owns everything inside a lane (spec, gates, verdicts, receipts,
  delivery rules, memory) and stays the system of record for task state, running in thin mode at each project's pin.
  It names the contract between them (`next`, `state` and `receipt --json`, the events, `STOP`), maps the factory's
  roles and steps onto the harness's, and lists eleven follow-ups: a versioned contract surface, intake with
  provenance and the trusted-sender verdict, per-task and per-day spend caps, delivery from a trusted clone, model
  routing per role in `run`, a security lens that risk switches on, resuming on review comments, KB note drafts,
  janitor lifecycle signals, a no-merge profile for lanes and lane sandbox evidence. No code changes.

- **harness-verify's take step no longer fails at random on macOS.** It piped `git archive` into `tar -x`. bsdtar,
  macOS's tar, stops reading at the end-of-archive marker, so on a busy runner a `git archive` still writing the
  padding after it died of SIGPIPE: the step failed with "Cannot extract the base branch's verifier and required
  engine configuration" and nothing else, as the macOS self-test jobs did now and then since the test files run in
  parallel. The step now writes the archive to a file in `$RUNNER_TEMP` and unpacks that, and a failure names the
  command and its exit status (`git archive exited with 128`). GNU tar reads a pipe to its end, so Ubuntu runners
  were not affected. `HARNESS_STRESS=1` adds a stress check of the step to `tests/run-tests.sh`: on macOS it failed
  about 1 step in 100 before the change.
- **A macOS self-test job takes about 10 minutes instead of nearly 30, under its timeout.** `tests/run-tests.sh`
  runs the `tests/test-*.py` files alongside its shell sections, one per CPU at a time (`HARNESS_TEST_JOBS` sets
  how many), each with its own temporary folder, and reports them in a last section with each file's time; a test
  file it doesn't list fails the suite. The pull request jobs set `HYPOTHESIS_PROFILE=ci`: a property that starts a
  process per example runs a quarter of its examples, drawn anew on each run, and a failure prints the
  `@reproduce_failure` line that replays it. Local runs keep every example, and the new nightly workflow runs them all
  on the four platforms; it is not a pull request check. The `@example` cases and decision tables run in both. The
  escalation check waits for the next minute instead of 61 seconds, and the job timeout is 45 minutes.
- **The deliverer's gate reads more runtimes and package runners (ADR-002, follow-up).** Refused: `bun`, `deno`, `tsx` and `ts-node` code (`-e`, `eval`), `npx`, `bunx`, `pnpx` and package runners (`npm exec`, `pnpm dlx`, `yarn dlx`, `create`), `java --source`, `jshell`, `go run` from stdin or with `-exec`, `perl -M` with code, `node --eval=` and data: URLs, `pythonX.Y` and `nodejs` by version name, every Python module run (`python3 -m unittest code.interact` reads Python from stdin) and `pytest` (`-p` loads any module): the deliverer runs no tests. A script read from `/dev/stdin` or a `/dev/fd` path, `uvx`, `uv`, `pipx`, `poetry` and `swift` are refused too. `--version` and `--help` alone are allowed. `make`, `just`, `task` and `ninja` read no file from stdin or an expansion. A command that writes a file and then runs it, or runs `make` or `npm` after writing one, is refused; written files include `dd of=`, `curl -o` and `wget -O`, and are compared by name, whatever directory a run spells (`$PWD/s.py`). `$'...'` escapes are read as the characters they name. A commit message and a `--body-file -` heredoc are text. `git fetch origin main`, `git rebase origin/main` and `git pull --rebase origin main` are allowed on a feature branch; a pull or rebase on the default branch, a refspec that writes it, a rebase given a branch to check out (`git rebase feat/x main`, which fast-forwards `main`) and an interactive rebase in any spelling (`-i`, `-ki`, `--interactive`, `--edit-todo`, `git pull --rebase=interactive`, `--rebase=i`, `-ri`), which would wait for an editor, are refused, as is a push in a command that also runs `git checkout` or `switch`. The residual limits are in HOOKS.md.
- **The attest key's trust anchor is guarded, and repository copies of the key refuse (ADR-005, follow-up).**
  `harness-attest.pub`, the public key the `attest` job checks its key against, is now an enforcement file: a pull
  request that adds or changes it fails `verify --range` without the `harness-change-approved` label, a push that
  changes it gets no statement, and agents may not write it (the implementer's scope, shell writes and code writes are
  refused). The `attest` job's live step also lists the repository's secrets and variables with
  `HARNESS_ATTEST_POLICY_TOKEN` and refuses to sign while a repository-level `HARNESS_ATTEST_KEY` or
  `HARNESS_ATTEST_PASSWORD` exists, through the new `harness.py repository-check`; when the lists can't be read it
  refuses unless the recorded-branch opt-in is set, and logs which. `ci-protect --attest` names such secrets and
  variables, and `--delete-repo-copies` deletes them. `doctor` states the attest mode (live, recorded branch, none or
  unknown) and warns of repository copies.
  **Upgrading:** give `HARNESS_ATTEST_POLICY_TOKEN` read access to the repository's Secrets and Variables as well as
  its Actions, or the live job refuses to sign. Publishing or rotating the public key is now a harness change: a pull
  request with the label, or the user's own `HARNESS_VERIFY=off git push`.

- **The deliverer's gh and git calls are read as the shell runs them (ADR-002).** Its gh allowlist can't be reached
  by other means. Refused: a merge, close, review or auto-merge named in a command outside a PR's title and body, `--web`,
  and `gh pr comment`, which delivery doesn't use; programs that run code or commands from their arguments or stdin
  (`python3 -c`, `perl -e`, `node -e`, `awk`, `sed`, `osascript`, `fish`, `csh`, `tcsh`, a heredoc fed to an interpreter),
  `coproc`, `trap` and `hash`; copies and links (`ln`, `cp`, `mv`, `install`); a program run by a path outside the system
  directories, or a gh or git binary under another name. A variable that runs a command (`GH_BROWSER=`, `GIT_SSH_COMMAND=`,
  `PATH=`) set as a prefix or exported; `git -c`, `git config` writes, `--exec`, `--upload-pack` and `--receive-pack`.
  gh acts on this repository only: `-R`, URLs and `gh api --hostname` are refused when they name another one. A git ref
  command that names the default branch in any spelling (`git checkout main`, `git push origin HEAD:heads/main`), or uses
  an expansion, is refused, and so is `git push --all` and `--mirror`. Unquoted globs and braces are refused in gh and
  git calls and in command names; `ls tests/*.py`, `git rev-parse @{u}` and `gh api` placeholders are allowed.

- **Spec parsing reads Markdown the way it renders (ADR-002, follow-up).** The gates now share one reading of a spec's
  headings, code blocks, comments and sections. A fence closes only at a run of its own character at least as long, at
  0-3 spaces, so an indented closer no longer ends a block early and hides the requirements below it from the freeze.
  An `Approved-by:` line that a comment hides is read as `approved()` reads it, so an agent can't write one behind a
  comment. A fenced `## Skills` or `## Open questions` example no longer hides the spec's own section, and a comment
  opened in a code block no longer hides what follows. Headings and fences are read at column 0 only: one that is
  indented, follows a list or quote marker, or sits in an HTML block makes the spec invalid, as does a setext heading
  (text over `=` or `-`); write `## Title`. A section runs to the next `#` or `##` heading, and an approved spec is
  frozen outside its Approval section, whichever section follows it. Only `## Approval` at column 0 is the Approval
  section: `# Approval` and a setext heading are ordinary text, and an `Approved-by:` line under them doesn't approve.
  **Upgrading:** a spec with an indented heading or fence, a fence or heading in a list item, quote or HTML block, or a
  setext heading is invalid until it is rewritten. The user's approval under an indented `  ## Approval` no longer
  counts. A section that a fenced example or an HTML block used to hide is now read, so it may need fixing too.

- **HTML blocks follow CommonMark (follow-up to the Markdown reading).** A `<?`, `<!X` or `<![CDATA[` block now ends at
  its closing mark even after a blank line, so a `## Approval` hidden in one no longer passes as a section. `<pre>`,
  `<script>`, `<style>` and `<textarea>` blocks interrupt a paragraph. An autolink, or a tag followed by text, at the
  start of a line is text, so a heading below it no longer makes the spec invalid. A CR or CRLF line end is read as LF
  in the file and in the text a hook proposes, so a lone CR can't add an unfrozen section to an approved spec.
  **Upgrading:** a spec with a heading inside one of these blocks is invalid, and so is a tag alone on the line after a
  list or quote paragraph; rewrite them.

- **Spaces, blank lines and line breaks follow CommonMark (follow-up to the HTML blocks).** A tag's name ends at a space
  or a tab only, so a form feed, vertical tab or non-breaking space in a tag can't hide a heading below it in an HTML
  block: the spec is refused. A line of only a non-breaking space or another Unicode space is text, not a blank line: it
  keeps an HTML block open, and it is a paragraph ahead of a setext underline. A vertical tab, form feed, NEL, or a
  Unicode line or paragraph separator anywhere in a spec makes it invalid, and so does an unusual space or control
  character on a line with a `<`, `#`, backtick or tilde. **Upgrading:** a spec with a line break character anywhere, or
  an unusual space beside a tag, heading or fence, is invalid until the characters are removed or replaced with an ASCII
  space, tab or newline.

- **Thematic breaks and link reference definitions follow CommonMark (follow-up to the spaces and blank lines).** A
  `***` or `___` line after paragraph text is a thematic break, not more text, so a tag alone on the next line starts an
  HTML block and a `## Approval` under it is refused, not read as the Approval section. A tag alone after a paragraph that
  starts with `[`, which a reader may take for a link reference definition, is refused, and so is a setext underline in a
  list or quote. An unusual space in inline code is text again: only a line that starts with a fence marker counts as a
  fence for the unusual-space check. **Upgrading:** a spec with a heading in the HTML block that a tag alone after a `***` or
  `___` break starts, a tag alone after a `[`-led paragraph, or a setext heading in a list or quote is invalid until it
  is rewritten.

- **Comments and HTML blocks in lists and quotes follow CommonMark (follow-up to the thematic breaks).** `<!-->` and
  `<!--->` are whole, empty comments, as in CommonMark 0.31: they no longer hold a comment open to a later `-->`, where a
  tag after them could hide a `## Approval` that the gates still read. A second comment on a line no longer shifts the
  text the gates read. An HTML block or comment in a list item or quote ends with the item or quote. The gates don't
  track where those end, so they refuse what could be read either way: a `<pre>`, `<script>`, `<style>`, `<textarea>`,
  `<?`, `<!X` or CDATA block in a list item or quote or on an indented line, an indented tag that starts a block with no
  blank line after it, and a comment left open on a line that doesn't start at column 0. A lone `-` under quoted text is
  a setext underline, not an empty list item, and is refused; so is an underline under indented text, which may belong
  to a list item. **Upgrading:** move such
  blocks and multi-line comments to column 0; a spec that relies on them is invalid until they are.

- **Adopting a pack again keeps your edits.** `harness.py adopt` compared a pack file only with the release's copy, so
  a file edited after the last adoption was replaced by the release's copy with no backup, after a pin move or a
  `--to-thin`. An edited file is now kept. When the release changed it too, its copy goes to `<file>.harness-new` and
  `adopt` exits 1, as `update.sh` does. The lock then records the release's copy, as `update.sh` does, so once you have
  merged `<file>.harness-new` and deleted it, the next `adopt` is clean. An existing `<file>.harness-new` is never
  overwritten: `adopt` refuses before it writes anything and names the file (`update.sh` still overwrites one).
  `adopt --remove` lists a `<file>.harness-new` it leaves in place. Adopting again while a `<file>.harness-new` is still
  unmerged reports it as `pending` and exits 1, not 0. A file that a removed option leaves behind no longer has a hash,
  so `doctor` stops warning about it; its pack remembers it, so adding the option back treats it as an edited pack file
  (the release's copy goes to `<file>.harness-new`) instead of refusing the project file. A thin lock's hashes that an earlier engine recorded under `"files"`
  move to `"kept"` when a pack is adopted again, removed, or the pin moves (`harness.py adopt`, `adopt --remove`,
  `pin`), so `verify` no longer reads the project as a full install and refuses the next `.claude/settings.json`
  commit.

- **Attestation setup and the traceability history gap.** `harness.py ci-protect --attest` sets up the `harness-attest`
  environment (the default branch only, no repository-level attestation secrets) and checks it before it reports. It
  states the attest mode in force (a live read with `HARNESS_ATTEST_POLICY_TOKEN`, or the recorded-branch opt-in
  `--recorded-fallback`) and whether `harness-attest.pub` is committed on the default branch.
  `trace export` says `history incomplete` only when the judged commit isn't found and the history may hold it: a
  shallow clone that holds the commit has no gap, and trees git can't read (missing objects, as in a partial clone
  whose remote is gone) are reported, where they were silently skipped before.

- **Traceability export (ADR-004).** `harness.py trace export --format reqif|needs|html [--out DIR] [--task ID]`
  writes the chain requirement → acceptance criterion → test file → judge verdict → commit for every task with a spec,
  or one task: as ReqIF 1.2 (written with `xml.etree`), as a Sphinx-Needs `needs.json` in format 1, or as a
  self-contained HTML matrix to attach to a pull request. It is derived from `backbone/` and git and one-way: no
  network, no new dependency, and no gate reads it. Ids are the spec's own; each task says whether its latest judge
  pass is on the current code, lists every commit whose code is the judged code and the test files that mention each
  criterion in it, and lists the gaps (requirements without a criterion, criteria without a test file, undefined
  references, NFRs without an id, open findings). Under `HARNESS_REQ_STYLE=ears` each requirement carries its EARS
  pattern. `--out`, and stdout redirected into the repository, are refused unless git ignores the file. A shallow
  clone or a failed git read reports `history incomplete` instead of a missing commit. The export reads the committed
  `backbone/harness.conf`, not environment overrides, so the same repository state gives the same bytes on any
  machine. `docs/adr/ADR-004-traceability-export.md` records the decision, including what a regulated team can and
  can't claim from it (it isn't signed, validated or PCI DSS evidence). `tests/test-trace-export.py` checks the ReqIF
  output against a minimal subset of the OMG schema vendored in `tests/reqif_check.py`, offline, plus the
  `needs.json` shape and the HTML matrix, with property checks.

- **`state` and `next` hash the working tree once per command.** Each judged task used to hash the whole working
  tree again, about 0.6 s per hash on 5,000 files; now one command shares one hash across its tasks.

- **Signed verdict attestations (ADR-005, Accepted).** `docs/adr/ADR-005-verdict-attestations.md` decides how
  `harness-verify` turns its verdict into evidence others can check: an in-toto Statement, a custom predicate type
  (`https://github.com/soyPeter/agentic-harness/attestation/verdicts/v0.1`, no SLSA level claimed), cosign with a
  self-managed key first, a KMS next and keyless only as an explicit opt-in. This release ships its first slice:
  - `harness.py attest --range <base>..<tip> [--allow-user-changes]` prints the unsigned Statement. Its subjects are
    the tip commit (`gitCommit`) and its code tree without `backbone/` (`gitTree`, the judge's fingerprint). The
    predicate names the engine (its SHA-256) and the release the base commit's lock pins, the range, the flag and every
    harness setting it resolved (its value, and whether the environment set it), and for each task finished in the
    range: the commit that finished it, the spec's fingerprint and approval lines, the Change-Class, the latest grill,
    judge and review verdicts, and the receipt's risks, suggested labels and verified / not-verified lists. It runs the checks of `verify --range` and prints nothing (exit 1,
    verify's problems on stderr) when they fail, and refuses a checkout that isn't the tip with a clean working tree.
    Standard library only; the same commits, settings and engine give the same bytes.
  - `harness-verify.yml`: the pull request check is unchanged and has no secrets. On a push to the default branch, the
    `attest` job writes the Statement for the pushed range with the engine the push starts from (the default branch's
    previous tip, so a push can't pass its own change), and, with the secret `HARNESS_ATTEST_KEY` (a cosign private
    key) and `HARNESS_ATTEST_PASSWORD` in the environment `harness-attest`, signs it with cosign 3.1.4 (checked against
    its SHA-256) and a signing config without services, so nothing goes to a transparency log, and uploads the Statement
    and its Sigstore bundle as the `harness-attestation` artifact. A thin pin must name a release tag, which the pull request check fetches too. The job refuses a first or forced push and a previous
    tip with no verifier (it never takes the engine from the tip), checks the key against `harness-attest.pub` on the
    previous tip, and refuses to sign unless the environment admits only the default branch: read live with the
    step-scoped secret `HARNESS_ATTEST_POLICY_TOKEN` (`harness.py environment-check` judges the rule), or, only after
    the maintainer opts in with `ci-protect --attest --recorded-fallback`, against the branch recorded in
    `HARNESS_ATTEST_BRANCH`. Without the key the job does nothing; with it, a failure fails the job, and no
    step can change the pull request's check. A harness change never gets a CI statement in v1. Run
    `harness.py ci-protect --attest` once, then add the secrets to the environment, once the base branch runs a release
    with `attest` (see the ADR).
  - `tests/test-attest.py` checks the Statement's content, refusals and bytes through the command and the workflow's
    statement step, in full and thin projects, with property checks; no cosign needed.

- **verify --range no longer fails a range whose later commit changes `backbone/`.** The code fingerprint of a
  commit kept the `backbone/` files that differ from both HEAD and the checkout, so a task marked done in one commit
  looked changed once a later commit in the range touched `backbone/` (another task's spec, a memory note), and CI
  failed the pull request.
- **Sandbox backends and sandbox evidence (ADR-003, Accepted).** `docs/adr/ADR-003-sandbox-backends.md` decides a
  sandbox backend interface for unattended runs (create, exec, copy in and out, egress policy, teardown, identity),
  with the local devcontainer as the default and the only backend the CI floor may use, and lists E2B, Freestyle and
  Coder as later candidates with the research's risks. This release ships its v1:
  - `harness.py run` starts each agent session through the backend `HARNESS_SANDBOX_BACKEND` names (new, user-only,
    default `devcontainer`). `devcontainer` runs it where the runner runs, as before. Any other value is a doctor
    error, so `run` and `orca` refuse to start; `verify` never reads it.
  - Each judge verdict records the sandbox it was recorded in, and `receipt` shows it (a SANDBOX section; `sandbox`
    in `--json`): `backend`, `isolation_class`, `base_image_digest`, `allowlist_hash`, `region`, `control_plane`,
    `credential_mode`, and `isolation_reason`. `isolation_class` is `container` only when the process is a Linux
    container with NoNewPrivs set, no NET_ADMIN, NET_RAW or SYS_ADMIN in its effective or bounding set, and the egress
    allowlist published at `/run/harness-egress/allowlist`; otherwise `none`, with the reason. A judge
    pass recorded before this release says "not recorded". The evidence never holds a credential, and refuses nothing.
    A receipt flags a container with no published allowlist, and notes that `allowlist_hash` covers host names only.
  - `.devcontainer/harness-agent/` builds from `node:22-bookworm` pinned by digest, and bakes the reference into
    the image (`HARNESS_SANDBOX_IMAGE`).
  - Inside the harness-agent image, an egress allowlist that isn't published at `/run/harness-egress/allowlist`
    (named by `HARNESS_EGRESS_ALLOWLIST`) is a doctor error, so `run` and `orca` refuse to start. `doctor` warns about
    a `devcontainer.json` that names no `dockerComposeFile` (read as JSONC, with comments and trailing commas), or that
    can't be parsed, and `update` warns when it keeps a conflicting local `devcontainer.json`.
  - The egress allowlist moved out of the agent's container: a second container (`egress`, `docker-compose.yml`)
    applies `init-firewall.sh` in the network namespace the agent's container joins, and publishes the host list the
    evidence hashes. The agent's container drops NET_ADMIN and NET_RAW, runs with `no-new-privileges` and has no
    sudo, so the agent can no longer re-run the firewall script as root. Outbound IPv6 is dropped. DNS is still open
    to any resolver.
  - `tests/test-sandbox-evidence.py` (in the self-test) and `tests/test-sandbox-egress.py` (real containers, with
    `HARNESS_E2E=1`: the Compose sandbox needs docker and the devcontainer CLI; the restriction checks need only docker).
  - **Upgrading:** the sandbox is now two containers. Move an edited `HARNESS_FIREWALL_ALLOW` or knowledge mount from
    `devcontainer.json` to `docker-compose.yml`, and rebuild the container; an image built before this release
    records `isolation_class: none`. If `update` reports a conflict on `devcontainer.json`, merge the new file's
    `dockerComposeFile` and `runServices` from the `.harness-new` file first: until you do, `doctor` warns, and the
    harness-agent image refuses to run `run` or `orca`.

- **Change-Class ladder (ADR-002).** Spec template and `requirements-writing` skill declare `Change-Class`
  (`docs` | `refactor` | `feature` | `schema`) plus optional `Parent-CHNG` / `Parent-RFC` / `Parent-ADR` links.
  Policy: PR merge stays human; policy `approve` must not be treated as merge. Runtime enforcement in
  `harness.py` is a follow-up.

- **Change-Class is enforced (ADR-002, follow-up a).** `harness.py` reads the spec's `Change-Class:` line. A spec
  without one counts as `feature`; any other value, or two different ones, makes the spec invalid (`spec-check`, the
  start gate, the griller's pass). `feature` and `schema` are never low-risk: `approve` escalates them to the user's
  `Approved-by:`, and a policy approval stops covering them when the task finishes. The light lane takes a `feature`
  task the user marks `(light)`, never a `schema` one. A `docs` task whose change touches anything but documentation
  (`HARNESS_DOC_PATHS`, new, user-only) is a risk, so a policy-approved one can't finish until it is escalated; a
  `refactor` that touches sensitive paths already was. The class is read outside comments and the Approval section,
  so it is part of what the griller and the user passed. `risk`, `next` and `state` (`change_class` in `--json`)
  and the receipt show it. The spec template says which ADR-002 it means. `tests/test-change-class.py` walks the
  class table through the public commands, with property checks. **Upgrading:** in autonomous mode, specs without
  `Change-Class:` now wait for the user's approval, and so does a task policy-approved before this release when it
  finishes; declare `docs` or `refactor` where policy approval should still apply.

- **Change-Class gaps closed (ADR-002).** A commented-out `## Approval` heading above `Change-Class:` ended the grill
  fingerprint, and the freeze on an approved spec, at the comment while the class below it was still read: a spec
  grilled as `feature` could become `refactor` and be approved by policy. The Approval section now starts at the first
  `## Approval` heading outside comments for the fingerprint, the freeze and what is read from the spec alike, and a
  spec with such a heading inside or next to a comment is invalid. A `Change-Class:` line in a fenced code block is an
  example, not the declaration. `HARNESS_DOC_PATHS` no longer counts code as documentation: a file needs a
  documentation extension (`md`, `mdx`, `markdown`, `rst`, `adoc`, `asciidoc`, `txt`) or a README-style name without
  one, so `src/docs/handler.py`, `docs/conf.py`, `README.py`, `CMakeLists.txt` and `docs/requirements.txt` are code.
  A moved file counts at both its old and its new path in the risk checks, the light lane and `verify`, which saw only
  where it went: moving code into `docs/`, a file out of a sensitive path, or `.claude/settings.json`, `harness.conf`
  or an enforcement file away is now seen. `tests/test-change-class.py` reproduces each gap through the public
  commands, with property checks. **Upgrading:** a `docs` task that touches images, stylesheets or other files without
  a documentation extension now waits for the user (add them to `HARNESS_DOC_PATHS` if your docs need them), and a
  move counts as two files against `HARNESS_RISK_MAX_FILES` and `HARNESS_LIGHT_MAX_FILES`.

- **An `## Approval` heading in a code block no longer ends the spec (ADR-002).** A fenced example showing a spec's
  `## Approval` heading ended the grill fingerprint, the freeze on an approved spec and what is read from the spec at
  the example: the risk checks missed every requirement below it, so policy could approve a `docs` spec that stores
  passwords in plain text, and everything below it could change after approval. `approved()` started the section at
  the example too, so an example with an `Approved-by:` line counted as the user's approval, and the user's own
  approval below it didn't count. The Approval section now starts at the first `## Approval` heading outside comments
  and fenced code blocks for the fingerprint, the freeze, `Change-Class`, the risk checks, `approve`, `approved` and
  the receipt alike; an `Approved-by:` line in a code block is an example; and a spec with such a heading inside a
  code block is invalid (indent the heading in an example). `tests/test-change-class.py` reproduces it through the
  public commands, with property checks that any edit below a fenced heading makes the grill pass stale or the spec
  invalid, and is refused as frozen or leaves the spec invalid. **Upgrading:** a spec with an `## Approval` heading
  in a code block fails `spec-check` until the example's heading is indented.

- **Suggested triage labels (ADR-002, follow-up b).** `harness.py receipt` suggests pull request labels for whoever
  triages the PR, in the text receipt and as `suggested_labels` in `--json`: `risk:low`, `risk:elevated` or
  `risk:high` from the spec's `Change-Class` and the receipt's other risks, plus `class:<class>` when the spec has a
  `Change-Class:` line. The class is the one `approve` and `risk` use, so a spec declaring two different classes, or a
  value that isn't one of the four, is labelled `class:feature`, and the receipt says why (`change_class_problem` in
  `--json`). `docs` and `refactor` start at low, `feature` (and a spec without the line or with an invalid one) at
  elevated and `schema` at high; other risks, such as a `docs` change that touches code, raise the label one step.
  The deliverer puts the highest risk label and every class label on the PR, creating missing labels, and only ever
  raises the risk label. The harness refuses the deliverer any other label change it can read (next entry), such as
  adding `harness-change-approved` or removing a label a person set. Labels are advisory: none approves or merges.

- **The deliverer's gate reads gh calls as the shell runs them (ADR-002).** The gate saw only gh written as a plain
  command: `$(...)`, `xargs`, a gh alias or a GraphQL query on stdin could add any label. It now reads gh calls in
  `$(...)` and backticks, `sh -c` (also `bash -lc`), `eval`, behind runners such as `timeout`, `env` or `nice`, and in
  heredocs and here-strings a shell reads, with `--repo` before the subcommand too. It refuses what it can't read:
  gh behind `xargs`, `parallel` or `find -exec`, a shell reading its commands from a pipe or a file, a command or flag
  that comes from an expansion, `--recover`, and gh aliases and extensions. The deliverer's `gh api` calls only read
  (`GET` or `HEAD`, never GraphQL). Before, `gh api graphql` could merge a PR or enable auto-merge, and REST could merge
  a branch (`/merges`), although ADR-002 says the deliverer never merges. A PR keeps one `risk:*` label: the harness
  reads the PR's labels before the deliverer adds one, and refuses a second. Every shell check now reads the lines
  after a here-string such as `<<<EOF` as commands, not as a heredoc body, and a quote inside `"$(...)"` as part of
  the substitution, so it no longer ends the string around it. The gate stays best-effort: it doesn't see gh run from
  a script or another program, nor other HTTP clients. GitHub permissions remain the boundary.

- **The deliverer's gh access is an allowlist (ADR-002).** The gate refused some gh commands and let the rest through,
  so the deliverer could turn on auto-merge or change the default branch (`gh repo edit`), run a workflow, set a
  secret or variable, close an issue, reopen a PR or publish a release. It now runs only what delivery needs:
  `gh pr create`, `edit`, `view`, `checks`, `list` and `comment`, `gh run view`, `list` and `watch`, `gh label list`
  and `create`, `gh repo view`, and `gh api` reads. Every other gh command is refused as the user's call, `gh issue`
  included: the deliverer labels its PR with `gh pr`. Also refused now: `gh label create --force`, which rewrites a
  label someone else defined; shell alias definitions, since a shell that expands aliases (Claude Code's often does)
  ran `g pr merge 7` as `gh pr merge 7` after `alias g=gh` on the line before; `source` and `.`, which read commands
  the harness can't see; and a command whose gh calls add different `risk:*` labels, which each passed against the
  PR's labels as they were before the command ran. gh behind `builtin`, `noglob` or `nocorrect` is read like gh
  behind `command`.

- **Plugin and pin must match (thin mode).** When the installed plugin isn't the release the project pins, its agents
  and skills don't match the pinned gates. Session start says so, with both versions and the fix. In autonomous mode
  `run` and `orca` refuse to start and every call except reads is refused until they match; `doctor` lists it as an
  error there and as a warning in supervised mode.
- **Role agents and paths in thin mode.** Subagents are told, at start, which pinned-engine paths stand in for the
  project's missing `AGENTS.md` and `scripts/harness/` (a `SubagentStart` hook in the Claude Code and Codex plugins).
  Codex and OpenCode sessions install the pinned role agents in the user's agents folder (a file the harness didn't
  write is kept and reported), and agents can't edit them. OpenCode sessions get the session-start context, which it
  has no hook for.
- **Worktrees in thin mode.** `run --worktree` and `orca` run the pinned engine on each task's worktree, and their
  prompts name its command. The pre-commit shim no longer refuses every commit in a linked worktree: git's hook
  variables pointed its cache check at the project instead of the cache. `pin` also brings `.githooks/pre-commit` and
  `harness-verify.yml` to the new release, so a fix to either reaches pinned projects.
- **Thin mode records verdicts in Claude Code.** Claude Code ignores the hooks a plugin agent declares itself, so the
  plugin's griller, judge, tester, debugger, reviewer and deliverer stopped without their report being recorded: no
  task could pass a gate. The plugin now runs the recorder on `SubagentStop` for those agents, as the Codex plugin
  already did. A live check (`HARNESS_E2E=1 tests/test-live-plugin.py`, one short Claude Code session) runs the
  plugin's judge in a thin project and fails if its verdict isn't recorded.
- **`update.sh --to-thin` and `--to-full` switch an installed project between the full install and thin mode.**
  `--to-thin` pins the installed release (or `--version`), deletes each harness file you haven't edited, Codex's and
  OpenCode's included, and keeps an edited one as `<file>.harness-bak`; `backbone/`, `CLAUDE.md` and adopted packs'
  files stay. The pin keeps the install date and the hashes the full install recorded for the harness's files that
  stay (`"kept"`; `init --thin` now records them for the documents it writes). It adds the pre-commit shim,
  `core.hooksPath=.githooks` and the plugin entries, and takes the harness's hooks and permission rules out of
  `.claude/settings.json`. `--to-full` installs the pinned release's files as `update.sh` would, also after the pin
  moved: a file you haven't edited becomes the release's copy, and an edited one is kept, with the release's copy in
  `<file>.harness-new` when the release changed it too. It appends new `harness.conf` settings, commented out, and
  takes the shim and the plugin entries out again. Both refuse a working tree with uncommitted changes, check
  everything before they write, undo their changes when a write fails part way, and change nothing when run again.
  Switching there and back without moving the pin gives back the install, except that an edited file outside
  `backbone/` becomes the release's copy with the edit kept in `<file>.harness-bak`. The README has a Thin mode
  section: the plugin for each CLI, `init --thin`, `pin`, switching, CI, the plugin/pin rule and the limits.
- **Packs in a thin project work from the hashes the pin keeps.** `harness.py adopt` and `adopt --remove` read a
  file's hash from the lock's `"kept"` when its `"files"` doesn't list it. So in a project switched with
  `update.sh --to-thin`, a pack can be adopted again after the pin moved, adopting it again without an option deletes
  that option's unedited files, and removing it deletes the files nobody edited and keeps the edited ones. In a thin
  lock, `adopt` records a pack's hashes under `"kept"` instead of `"files"`, and a removed pack's files leave both
  tables: `verify` takes a lock with `"files"` for a full install's and refuses every change to
  `.claude/settings.json`, and CI runs the base branch's engine, perhaps an older release. 0.30.0's `adopt` gave a thin
  lock `"files"`; adopting such a pack again, or removing it, takes its files out. Like the backbone documents a thin
  lock keeps, `doctor` doesn't report these files as edited.
- **`update.sh --to-thin --version V` takes the installed release's permission rules out of `.claude/settings.json`,
  not those of `V`.** Otherwise a rule only the installed release had would stay, and a rule of yours that only `V`
  adds would go. It fetches the installed release to read them, and refuses when it can't.
- **The machine guard knows thin projects, and the plugin gives its check.** The guard took a thin project (a
  `"mode": "thin"` pin in `backbone/.harness-lock.json`, no `scripts/harness/`) for one that isn't enrolled: it
  reminded the agent and, in block mode, refused its edits. A thin pin now counts, and so does a lock that can't be
  read (a merge conflict in the pin): the plugin refuses changes there until it is fixed. The plugin's own hooks now
  give the guard's reminder or refusal in Claude Code and Codex, with the same `~/.agentic-harness/machine.json`, so a
  machine with the plugin needs no guard hook: `./machine.sh install --plugin` writes only the settings and takes out a
  guard hook installed earlier. In a CLI that still has the guard hook, the plugin leaves the check to it, so nothing
  is said twice. An installed guard is a copy: run `./machine.sh install` again to get this fix.
- **`machine.sh` no longer breaks open sessions, and finds the CLIs' settings where they do.** Claude Code and Codex
  load hooks when a session starts, so a session open since `install` kept calling the guard after `remove` deleted
  it. Python exits 2 on a missing script, which both CLIs take as a refusal: every edit and shell command in that
  session was refused until it was restarted. `remove` and `install --plugin` now leave the guard's script for those
  sessions (after `remove` it finds no settings and lets every call through); restart them. `install`, `remove`,
  `status` and the plugin's check look for the hooks in `$CLAUDE_CONFIG_DIR` and `$CODEX_HOME` when they are set, as
  the CLIs do; `install` used to write them to `~/.claude` and `~/.codex`, where those CLIs didn't load them.
- **The plugin no longer waits for a Codex guard hook that Codex skips.** Codex runs a new user hook only once the
  user trusts it in `/hooks`, but the plugin left the check to any guard hook listed in Codex's `hooks.json`: after
  `./machine.sh install` without that step, nothing checked in Codex. The plugin now reads the trust Codex records in
  its `config.toml` (a hash of the hook under its file and position, and the on/off switch) and leaves the check to
  the guard hook only while Codex runs it: trusted as it is now, and switched on. Otherwise it answers itself, also
  when it can't read that file, and in sessions started with `--dangerously-bypass-hook-trust`, which it can't see
  (there a refusal can come twice). `machine.sh status` says when the Codex guard hook isn't trusted, changed since it
  was trusted, or is turned off. The plugin also answers when the guard copy in `~/.agentic-harness/guard.py` isn't this
  release's (a plugin upgrade without `./machine.sh install`), since that copy may check other settings; status says to
  install again. Where `status` runs from the checkout that installed the copy, it names the copy's release (`install`
  leaves it in `~/.agentic-harness/guard.release`) and says the plugin checks too wherever its own `guard.py` differs;
  the plugin's copy can't be seen from there. On Python 3.10, which has no `tomllib`, the trust and on/off settings
  are read from tables and dotted keys, quoted or not. A setting in any other form (an inline table, or an `enabled`
  that isn't true or false) can't be read: status says so, and the plugin answers too. `install --plugin` takes out an untrusted guard hook too. A live check
  (`tests/test-machine-guard.py`, needs `codex` on the PATH, no model calls) compares this with what `codex
  app-server` itself lists and records.
- **One reminder per session, also for hooks and tool calls run at once.** Claude Code and Codex run a call's hooks,
  and a session's tool calls, in parallel, and two guard checks could both find no reminder recorded yet and both
  remind. The record is now created atomically, so only one of them reminds. Run `./machine.sh install` again for the
  installed guard copy.
- **Machine settings that aren't usable count as none.** A string in place of the list of roots put every repository on
  the machine in scope (the guard read it character by character, and `/` holds every path). Such settings now check
  nothing, never block, and `machine.sh status` names the field to fix. So do a blank or relative folder in `roots` or
  `exempt` (it resolves against each session's working directory), and an `enroll` that isn't an absolute path, which
  used to let shell commands in unenrolled repositories through silently. `install --roots` writes absolute paths.
- Tests go through the harness's public commands and hooks only: the checks that grepped agent files for hook names
  now run those hooks, and the ones that imported `harness.py` to call its functions now use `approve`,
  `orca --dry-run`, `orca-digest`, `orca-nightly` and a real, held `orca` run.
- Property-based tests (`tests/test-properties.py`, hypothesis, test-only): an agent loaded from a plugin gets the
  decision of its role for any write, and no agent writes a verdict.
- `module-testing` skill: avoid mocks whenever possible; couple tests to public APIs and assert what the user
  observes; Testcontainers for integration tests and Playwright (through its MCP server) for end-to-end flows where
  the stack has them; reproduce a bug in a failing test before fixing it; find missing tests with mutation and
  property-based testing. The judge checklist checks that tests go through public APIs.
- **The code fingerprint comes from the files' content.** The fingerprint that judge, review and debug verdicts
  record, and that `finish`, the receipt, `next` and `state` compare with the code now, trusted git's index for every
  file whose size and timestamps hadn't changed. It read a copy of the index dated when the copy was made, so a
  same-size edit made within the second of the last index write hashed as the old content from the next second on. A
  judge pass could then name code the judge never saw (restoring the staged version after the judge passed got
  through `finish`), and committing the judged code could make the receipt refuse it: "the code changed after the
  judge passed", the intermittent failure in `tests/test-change-class.py`. Every file is now hashed, so a same-size
  edit that keeps the file's mtime (`cp -p`, `touch -r`) counts too where git doesn't trust ctime
  (`core.trustctime=false`). Files marked assume-unchanged or skip-worktree keep their index content, as in a commit.
  It costs more on large checkouts: about 0.4 s for 5,000 files, up from 0.06 s. `tests/test-code-fingerprint.py`
  covers it.

## 0.30.0 (2026-11-06)

- **The engine can run from outside the project** (first step of thin mode, ADR-001). The project is the folder in
  `HARNESS_ROOT`, otherwise the engine's own folder if it is a full install, otherwise the git repository of the
  working directory (or `CLAUDE_PROJECT_DIR`). Engine-owned files come from the engine: the core guardrails and
  routes, `decisions.json`, the pipeline agents, the catalog and the core skills. Project skills are added to the core
  ones and win on a shared name. The skill gate points at the file that is actually there, and reading it counts.
- CI extracts the base branch's core guardrails, routes and decisions alongside its verifier. `verify --range`
  continues to check task gates and protected changes; it does not scan the changed code for guardrail violations.
- Skill overrides apply to file reads, shell reads and skill invocations: loading an overridden engine skill does
  not satisfy the project skill requirement. Reports identify core rules correctly with an external engine.
- **The thin-mode launcher** (`plugin/launcher.py`). It runs the engine a project pins in
  `backbone/.harness-lock.json` (`"mode": "thin"`, `"version"`, `"commit"`):
  - It fetches tag `v<version>` once into `~/.agentic-harness/engines/<version>/` (`HARNESS_ENGINES`, source
    `HARNESS_ENGINE_SOURCE`), and refuses a release or a cached copy whose commit isn't the pinned one.
  - A repository without the harness is left alone, and a full install keeps its own hooks.
  - When the pinned engine can't be run, it fails closed: reads go through, other tool calls are refused with the
    reason, the session is told at start, and commands exit 1.
- `init --thin` now fetches and checks the release before writing project files. It refuses older tags without thin
  plugin assets, seeds files from the pinned release, preserves existing project-owned docs, and pins Claude's
  marketplace to that release tag. The next release version is `0.30.0`; the default install waits for its tag.
- Thin session startup supplies the pinned engine's agent rules as context in Claude and Codex. Health checks now
  recognize the thin pre-commit shim and plugin setting.
- **Thin mode can't be switched off from inside a session.** Agents may not change the engine cache or the plugin
  (file tools or shell, by any path that reaches them), run `pin`, or change the `.githooks/` pre-commit shim. The
  launcher and the shim refuse a cached engine with local changes, and a lock that exists but can't be parsed (an
  unresolved merge conflict) fails closed instead of reading as "not enrolled". Shell redirections to quoted paths
  with spaces are now checked.

## 0.29.0 (2026-11-05)

- **`typescript` pack.** The options:
  - a package manager (`npm` | `pnpm`), which sets a `tsc --noEmit` build check and the test command;
  - a test runner (`vitest` | `jest`), which sets the test paths and installs `typescript-test`;
  - `strict`, which refuses `@ts-ignore` and `@ts-nocheck` and warns on `any`.

  The pack always refuses `eval` and `new Function` and warns on stray `console.log`.
- **`react` pack** (requires `typescript`). It refuses `dangerouslySetInnerHTML` and warns on index keys. Options:
  - `nextjs` routes `app/`, server actions and the request pipeline to the `nextjs` and `security` skills, and refuses
    secrets in `NEXT_PUBLIC_` variables;
  - `testing-library` warns on CSS-selector queries in component tests.

  There is no NestJS pack: `triple-disputes` is Next.js.
- **Chained git hooks.** Doctor accepts a `core.hooksPath` that another manager owns (Husky's `.husky/_`) when its
  `pre-commit`, `commit-msg` and `pre-push` call the harness's, and names any that don't.
- **`disputes-pci` locks fit the real `triple-disputes` tree.**
  - No longer parked: UI cards, i18n `auth` keys, intake chat sessions and deployment helpers.
  - Now parked: PAN-handling modules, the Prisma schema, and the SAML and NextAuth routes.
- **Runbook**: how to fit into `triple-disputes`, covering `AGENTS.md` and `CLAUDE.md`, Husky, the double type check,
  and the PR title convention.

## 0.28.1 (2026-11-05)

- **Disputes pilot runbook** (`catalog/triple/RUNBOOK.md`). The runbook covers:
  - the decisions and approvals the pilot needs;
  - bootstrapping onto a fork or a throwaway repo with `enroll --profile triple`;
  - adopting the `triple` pack and importing one light-lane `DIS-*` ticket;
  - the supervised define → build → judge → receipt → PR loop, where a human merges;
  - the metrics to record.
- **`harness.py report` counts escalations by class** (`escalations_by_class` in `--json`).

## 0.28.0 (2026-11-05)

- **Failure classes.** Every escalation in `backbone/escalations.md` now records a class and the playbook that recovers
  from it. The classes are `tool_timeout`, `invalid_args`, `missing_context`, `failed_test`, `permission_denied`,
  `contradictory_req` and `unchanged_repeat`.
  - The class comes from the escalation's kind and reason, or `escalate --class` sets it.
  - When repeated judge fails escalate a task, the last debugger brief decides the class.
  - `harness.py escalations` counts escalations by class.
- **Coordinator recovery.** A step worker that dies before reporting gets one retry after `HARNESS_ORCA_RETRY_WAIT`
  seconds (`tool_timeout`), and is escalated only after that.
- **Flywheel v1.** A class escalated twice opens a draft proposal, `backbone/proposals/<class>.md`, listing every
  occurrence. The scribe may draft the guardrail, test or skill change there. Nothing is applied until the user acts
  on it through an approved task.

## 0.27.0 (2026-11-05)

Triple adapter layer for the supervised Disputes pilot, on top of the core harness.

- **Profiles** (`HARNESS_PROFILE`, user-only). `triple` means only a human merges, and the code enforces it:
  - `harness.py orca` refuses `--merge` and `--trust`, and `orca-nightly` refuses to start;
  - `enroll` refuses `--automation` and `--protect` before changing anything (`enroll --profile triple` sets the
    profile);
  - the shell gate refuses `gh pr merge` and GitHub's merge API, and the tool gate refuses MCP merge tools.

  `HARNESS_PROFILE=triple` or `TRIPLE_MODE=1` in the environment adds the profile, but clearing the variable never
  lifts one that `harness.conf` sets.
- **EARS requirements** (`HARNESS_REQ_STYLE`, user-only, `plain` | `ears`). With `ears`, `spec-check` refuses a
  requirement that has no `shall`, more than one `shall`, no named system, a `When`/`While`/`If`/`Where` without its
  clause, `If` without `then`, passive voice, or untestable words. Acceptance criteria stay Given/When/Then; they may
  also prove `NFR-<task>-<n>` items, and every criterion must cite a requirement or an NFR. The analyst, architect and
  griller prompts, the spec template and `requirements-writing/ears.md` cover the patterns.
- **Linear as the system of record** (`harness.py linear`, user-only; agents may only run `--dry-run`).
  - `linear import <ISSUE> --task <id> [--light] [--from <issue.json>]` writes a draft spec with a `Linear:` line and
    the ticket quoted as source material, and adds the task line.
  - `linear receipt <task> [--status <state>]` posts the receipt on the ticket and never moves it to a completed or
    canceled state.
  - Standard library only (`lib/linear.py`). It is tested against a local fake of the GraphQL API with a recorded
    `DIS-*` fixture.
- **`triple` catalog pack.** Option `disputes-pci` parks authentication, billing and payments, migrations, PCI
  evidence, secrets and infrastructure:
  - file and shell writes to them are refused, and so are running migrations and storing a CVV; card numbers get a
    warning;
  - those paths and terms make a task not low-risk;
  - it installs the `disputes-pci` skill.

  Option `ears` sets `HARNESS_REQ_STYLE`. `catalog/triple/tools.conf.linear` holds Linear MCP contracts for the user to
  paste into `tools.conf`. The pack's README says the devcontainer is not a PCI attestation.

## 0.26.1 (2026-11-03)

- **Applied recommendations don't grow the spec; out-of-domain cases don't fail a task.** Found in a trial run of
  0.18.2 (colsum, a small local CSV tool):
  - **What went wrong:** all six of the griller's recommendations added detail, and nobody was asked about them. The
    task then failed the judge twice and was escalated, over an argument holding a newline (rated blocker) and over
    argparse accepting `--col` for `--column` (rated major).
  - **Griller:** a recommendation should tighten, merge or remove. It adds a requirement, criterion or case only for
    behaviour the product's users will meet.
  - **Judge:** a case only out-of-domain input can trigger is minor, whatever the requirement's wording, and an AC
    whose own Given, When and Then hold is met.
  - **Reviewer:** such a case is at most `nice-to-have`.

## 0.26.0 (2026-11-03)

- **Review lenses, in parallel, before a task can finish** (`HARNESS_REVIEW`, user-only, default `on`). After the
  judge passes, `next` returns the `review` step with the lenses still due. The orchestrator (or the Orca
  coordinator's worker) starts one new `reviewer` agent per lens, all at once:
  - `correctness`: bugs, security, scale, missing tests, and blast radius, proven by running real code;
  - `structure`: the "code judo" move, files pushed past 1000 lines, spaghetti growth, logic in the wrong layer;
  - `lean`: delete, reuse, stdlib, yagni.

  Each lens records its verdict on the code fingerprint in `backbone/.verdicts/<id>.review.json` (`review-stop`). A
  `must-fix` finding records a fail whatever the reviewer claimed and sends the task to the implementer, then the
  judge and the lenses again. The judge gate requires every lens's pass on the current code, so `finish`,
  pre-commit and CI `verify` refuse a task without it.
- **Delivery is a pipeline step** (`HARNESS_DELIVER`, user-only, default `on`). A committed task is `done` only once
  the new `deliverer` has pushed its branch, opened or updated its PR (receipts, plus the reviews' should-fix
  findings as follow-ups) and seen `gh pr checks` pass. Its report is checked against git: `delivered` needs a clean
  tree, `HEAD` pushed and green checks; `hold` and `ci-failed` need findings with owners. `next` then returns
  `deliver`, `delivery-failed` or `done`. It never edits files: its `gh pr merge`, `close`, `review` and `ready`, and
  any push to or from the default branch, are refused.
- **Pre-push hook.** `verify` runs on the commits being pushed, so no push carries a finished task without its judge
  and review passes. The user pushes a deliberate exception with `HARNESS_VERIFY=off`.
- **The runners deliver.** `harness.py orca` runs the review and deliver steps (a failed delivery is escalated), and
  no longer pushes or opens PRs itself; `--pr` is accepted and does nothing. `harness.py run` sessions drive the task
  until `next` says `done`, and a session that finished without delivering is retried. `run --worktree --pr` pushes
  only blocked or escalated tasks now. In `orca --merge`, the base branch is delivered from its own checkout.
- **Upgrading:** a task finished before 0.26.0 has no reviews. Once this version is on the base branch, CI `verify`
  and the pre-push hook refuse a range that finishes such a task: review it (the lenses run on a `[WIP]` task, so
  reopen it), or have the user push and merge it with `HARNESS_VERIFY=off` and the CI exception they already use.
- **`change-review` core skill**, the reviewers' lenses. Adapted from the MIT-licensed thermo-nuclear reviews and
  pstack's blast-radius and prove-it-works (cursor/plugins), and from ponytail-review (DietrichGebert/ponytail);
  notices in the skill's `NOTICE.md`.

## 0.25.0 (2026-11-03)

- **Supervised mode catches script writes to harness files.** Out-of-band detection ran only in autonomous mode,
  because the user's own edits would look like tampering. Now, in supervised mode, the snapshot of the protected
  files is also taken as each shell command starts, and only what changed while it ran is reported: the agent gets
  a note naming the command and files, and a `tamper` event is logged. Nothing is escalated. Edits made between
  commands are not reported.
- Failed shell commands are checked too (`PostToolUseFailure` hook), in both modes. Overlapping commands share the
  snapshot from the first one's start, so no command's changes are hidden by another starting.
- **Cheaper snapshots.** The snapshot caches each file's hash by size, modification and change time (a script can
  put mtime back, not ctime), and checks restores to the committed version with one `git ls-tree`, so taking it
  around every shell command costs a directory walk. `.claude/worktrees/` is no longer part of it.

## 0.24.0 (2026-11-03)

- **Tool contracts** (`backbone/tools.conf`, user-only). Only Bash, the file tools and the knowledge server went
  through the gates: `NotebookEdit` or an MCP server's write tool could change `backbone/3-TASKS.md` unchecked.
  The PreToolUse hook now runs for every tool except Read, Grep, Glob, LS and TodoWrite. Each tool has a contract:
  class `read`, `write` (with the input field that holds the path), `exec`, `network` or `agent`, and optionally
  `confirm`. A write tool's paths get the same gates as Write and Edit, and harness files are refused to it. A
  `confirm` tool is refused in autonomous mode. The agents' own tools have built-in contracts the file can't change.
- **Tools with no contract** run with a warning in supervised mode and are refused in autonomous mode. Each use is
  logged as `tool-unknown`, and `harness.py report` lists the tools still without a contract.
- Gated tool calls are logged as `tool` events (class and paths), so `trace` shows MCP and notebook writes too.
- Codex sends MCP tools through the PreToolUse and PostToolUse hooks.
- **Relative paths meet the gates.** A relative path with `..` (`src/../backbone/tools.conf`) skipped every
  backbone check, through the file tools, `apply_patch` and now MCP write tools. Paths are resolved against the
  repository first.

## 0.23.0 (2026-11-01)

- **Light lane for small fixes** (`HARNESS_LIGHT_LANE`, user-only, off by default). A task the user marks `(light)`
  on its line skips the architect and the griller when its spec has at most `HARNESS_LIGHT_MAX_ITEMS` requirements
  plus criteria (default 3) and is low-risk. It still needs a valid spec, the user's approval (or policy approval in
  autonomous mode), a judge pass and verify. Starting a light task records the commit it started from, and finishing counts every file
  changed since, committed or not: a light task that changed more than `HARNESS_LIGHT_MAX_FILES` files (default 3) or
  touched a sensitive path is refused; the user then removes the mark and it is grilled. A marked task that doesn't qualify is grilled, and the start gate says why. Only the user adds the mark:
  agents' edits and commits that add it are refused.
- **Case-variant paths get the gates.** On a case-insensitive disk, an edit of `backbone/3-tasks.md` (or another
  spelling of a gated backbone file) skipped its checks. Paths are now matched to the gated names first.

## 0.22.0 (2026-11-01)

- **`harness.py report` measures what the harness buys.** Accepted work: the first-pass judge rate, griller fails
  that led to a spec change, the median time from start to finish, cost and escalations per finished task. What the
  gates and rules catch: refusals per gate, fires per guardrail rule, and the project rules that never fired
  (`report --rules` lists them all). Slow hook calls.
- **Harness candidates.** The report lists failures that keep coming back across tasks: the same refusal in 3 or
  more tasks, the same judge failure in 2 or more, the same escalation kind in 2 or more. Each points at a missing
  instruction, rule or skill; the user decides the fix.
- **The scribe proposes rules.** A lesson a regex can catch comes back as a `guardrails.conf` line for the user to
  add.
- New events: `rule` (a guardrail rule matched), `gate` (a gate refused), and `task-start` / `task-finish` when a
  task line is edited through the gates.

## 0.21.0 (2026-11-01)

- **Trace a task.** `harness.py trace <id> [--json]` prints what happened during a task, in order: the project
  knowledge and skills its agents loaded, the files they edited, the calls the hooks refused, the harness's test
  runs, verdicts, escalations and runner attempts. Every event now carries the task in progress and, inside a hook,
  the session and agent. Paths only: no file contents are logged.
- New events: `context`, `skill`, `edit`, `tests-run`, and `hook-slow` for a hook call that took
  `HARNESS_HOOK_SLOW` seconds or more (new setting, default 5).
- `log_event` never raises: an error there could turn a refusal into a non-blocking hook error.

## 0.20.0 (2026-11-01)

- **A retry changes something, or the task is escalated.** `harness.py run` used to send a failed task the same
  prompt again. Now the next session is told why the last one stopped (timed out, exited with an error, finished
  without committing, or ended unfinished), the task's next step with the judge's findings and the debugger's brief,
  and the calls the hooks refused during it, and it continues from that step. A retry that ended cleanly but changed nothing (same next step, same
  files, specs and verdicts included, same commit) escalates the task at once instead of using up the attempts. A
  session that failed with an agent error or timed out keeps its attempts.
- **The Orca coordinator stops restarting a worker that changed nothing.** `harness.py next --json` reports
  `progress`, a fingerprint of the checkout. When a role step comes back with the same progress after its worker
  reported success, the task is escalated rather than the worker started again.
- Each `run-attempt` event records its cause and the step the task stopped at.

## 0.19.0 (2026-11-01)

- **Change receipt.** `harness.py receipt <id>` states what the harness can prove about a judged task, built from the
  spec, the verdicts and the diff rather than from the agents' report: what changed since the task's base, each
  acceptance criterion with the tests and evidence that prove it, the harness's own test run, what is **not**
  verified (NFRs no criterion covers, criteria not met, findings left open), the ADRs followed and added, the
  assumptions with their sources, the risks and rounds, and what still needs the user (Proposed ADRs, open
  escalations). It refuses a task with no judge pass on the current code. `--json` gives the same for machines.
- The report step of the workflow (step 13) is the receipt, instead of a summary the orchestrator writes.
- `harness.py run` saves each finished task's receipt next to its logs, and `--pr` puts it in the pull request. The
  Orca coordinator puts it in its pull requests too, keeps it in `.git/harness/receipts/`, and lists it in the digest.

## 0.18.2 (2026-10-25)

- **The analyst goes with its own recommendation too.** An open question the analyst has a recommendation for,
  and that isn't a blocker, is recorded under Assumptions (`source: the analyst's recommendation; the user may
  change it`) instead of being left open and escalated. Found in a trial: the analyst escalated whether empty
  cells count as 0, although its draft already said so.

## 0.18.1 (2026-10-25)

- **`harness.py orca --help` no longer starts a run.** It prints the usage. An unknown argument, such as a
  misspelled `--merg`, is refused with exit code 2 instead of being ignored by a run that then starts.

## 0.18.0 (2026-10-25)

- **Only blockers are asked; the griller's recommendations are applied.** A griller question can now carry a
  `recommendation`, the exact fix it would accept. The recorder marks a non-blocker with a recommendation `apply`.
  The analyst or architect makes that change as a real edit to the spec or ADR, without asking the user or
  escalating, and records it under Assumptions (`source: the griller's recommendation, grill round N`). A blocker
  is still asked, or escalated in autonomous mode; its recommendation is only a proposal. `harness.py questions`
  shows which questions are to apply, and `next` reports `needs_user`. The hook never writes into the spec, and
  the spec is grilled again after the changes, so the griller checks the recommended text before the spec passes.

## 0.17.0 (2026-10-18)

From the end of the ledger run (10 of 10 tasks merged; 785 tests and 10 ADRs for a small CLI):
- **The judge checks proportion.** Over-engineering got past every gate: the judge asked only whether the spec was met. It now also asks whether the change is the simplest one that meets it. Code the task doesn't need is a major finding, so the judge fails the task. That covers a hand-written replacement for the standard library, an option or layer nobody asked for, defences against inputs the threat model rules out, and duplicated tests.
- **Fewer, non-duplicated tests.** The tester writes a criterion's own examples, not a matrix of variations. When the tester has covered a criterion, the implementer doesn't write a second copy, and adds unit tests only for logic of its own.
- **Decisions stay decided.** Task 1.9 re-raised a file-size limit the user had already decided, because older notes in `3-TASKS.md` and `6-MEMORY.md` still called it open. A recorded user decision now wins over such notes, and the scribe marks memory questions a task settled.
- **The scribe proposes ADRs.** It was told to write emergent ADRs as `Accepted`, which the harness refuses (only the user accepts an ADR). It now writes them `Proposed`.
- **Missing sources are caught at spec-check.** Task 1.9's spec passed spec-check and the griller, then `approve` refused it because one assumption had no `(source: ...)`. The analyst had been told to write "the analyst's choice" without a source. Spec-check now reports a missing source, and the analyst writes `(source: the analyst's choice; ...)`.
- **The sync before approval runs on work in progress.** It skipped every task with uncommitted changes, so in practice it never ran. It now merges the base in around the task's own work, and logs why when git refuses. It leaves a merge already in progress in the worktree alone, and a refused sync commit is undone and reported, not logged as a sync.
- **Updates no longer conflict in `harness.conf`.** The comment the update adds over new settings named the harness version, so tasks updated at different versions conflicted on that line (tasks 1.7, 1.8 and 1.10).
- **Dependencies written without a colon count.** `3-TASKS.md` notes like `(after 6.1a)` were ignored; only `(after: 6.1a)` was read. coefficiency writes them that way, so the coordinator would have run tasks in parallel that must run one after another. Both forms are read now, and only tokens that look like task ids count.
- **`harness.py report` counts Orca runs.** It showed "0 tasks finished" after the backlog because only the old runner recorded events. The coordinator now records each worker's outcome (answer workers and workers that failed at startup included), each integration and each merge, and the report shows them.

## 0.16.3 (2026-10-18)

From the ledger run:
- **Task branches are brought up to date before approval.** Decisions taken on the base after a task's worktree was made, such as ADRs the user accepted or other tasks' code, didn't reach the task. Task 1.10 was escalated over ADRs already accepted on `main`. The coordinator now merges the base into a task's branch before approving or starting it, resolving the conflicts it understands. With a code conflict it leaves the branch as it is, and the integrate step deals with it at merge time.
- **Citing a skill isn't touching a sensitive path.** The risk check flagged task 1.10 because its spec cited `.claude/skills/security/SKILL.md` as a source. Harness files a spec cites (skills, backbone docs, harness scripts) no longer count as paths the change touches.

## 0.16.2 (2026-10-18)

- **Assumptions with nested lists.** `approve` read each sub-bullet of an assumption as its own assumption "without a source", so task 1.7's spec, with one assumption listing its parts and citing its source once, could never be approved. The source check now joins nested lines and sub-bullets to the item above them.
- **The coordinator explains a refused approval.** It retried `approve` until its "no progress" guard escalated, without showing why. Now it logs `approve`'s own message and escalates with it right away.

## 0.16.1 (2026-10-18)

- **A person's answer gives a task fresh rounds.** In the ledger run, task 1.8 was escalated over the duplicate rule. After the answer, the griller rightly asked for the spec to be rewritten to it, but the round limit still counted the round from before the answer, so the task was escalated again mid-rewrite. The griller's and judge's round limits now count only failures since the task's latest escalation.

## 0.16.0 (2026-10-18)

ADRs in parallel work, from the ledger backlog run:
- **ADR numbers no longer collide.** Each parallel task took "the next ADR number" in its own worktree, so `ADR-006` and `ADR-007` meant different decisions on different branches. Now:
  - `harness.py adr-number` hands out numbers from a counter all of a repository's worktrees share, under a lock; the architect and the scribe use it.
  - Before merging a task, the coordinator renumbers any new ADR whose number the base already uses for another ADR, and updates the references in the files the task changed.
- **Proposed ADRs are visible.** ADRs written during builds reached the base still Proposed, decisions nobody had accepted. The coordinator's digest now lists them. The architect writes an ADR only for decisions that are hard to reverse and matter beyond the task.

## 0.15.3 (2026-10-18)

**Specs that converge.** The dominant failure in the ledger backlog was spec bloat. Task 1.10 ("export and import as JSON") grew to 49 requirements and acceptance criteria and 7 ADRs, and the griller found new detail in every round until its limit escalated the task. Task 1.2 shipped a hand-written CSV reader. Instructions alone (0.13.2) didn't stop it, so:
- **`HARNESS_SPEC_MAX_ITEMS`** (user-only, default 30): spec-check refuses a spec with more requirements plus acceptance criteria than that, so it goes back to the analyst to be cut or split.
- **The griller's later rounds narrow:** only what changed and its own open questions, at most 5 questions, and a spec good enough to build correctly passes.

## 0.15.2 (2026-10-18)

From the ledger backlog run:
- **The architect designs against the product's threat model.** For `import_json` (task 1.10), the architect proposed a hand-written JSON parser to accept any nesting depth, for a file the tool writes itself, and the choice had to be escalated. The architect now builds no defences against inputs the PRD's formats rule out, and uses the standard library's behaviour instead.
- **Minor questions get a default, not an escalation.** The analyst escalated a minor question (who else reads the export format). It now records a sensible default as its own choice, and escalates only blocker and major questions the sources can't settle.

## 0.15.1 (2026-10-17)

- **Integrate again when the base moves.** In the ledger run, task 1.6 was integrated with `main`, then 1.1 merged first and `main` moved on, so 1.6's merge conflicted again (`ledger/money.py`, which both tasks had built). The coordinator now integrates again whenever the base has moved since the last integration, up to 3 times, before escalating.

## 0.15.0 (2026-10-17)

- **Integrating parallel tasks.** In the ledger backlog, three tasks running in parallel each wrote their own `ledger/errors.py`, the project's shared error module, and the coordinator could only refuse the merge. A code conflict now starts an **integrate** step:
  - The coordinator merges the base into the task's branch in its worktree and resolves what it understands: harness-owned files take the base's version, the task list and logs as before.
  - An implementer worker resolves only the conflicted code files, with its normal (gated) file tools.
  - The coordinator commits the merge and runs the tests (`harness.py test-run`) before merging into the base. If markers remain or the tests fail, the task is escalated.
- New commands: `harness.py test-run` (runs `HARNESS_TEST_CMD`), and `harness.py snapshot` (refreshes the out-of-band snapshot after the coordinator's own git work; refused to agents).

## 0.14.1 (2026-10-17)

- **Orca coordinator merges finish what they started.** In the ledger backlog run, two parallel tasks both changed `backbone/escalations.md`, and the merge was refused, leaving the tasks after them waiting.
  - `escalations.md` is now merged by entry: both sides' entries are kept, and one resolved on either side stays resolved.
  - A resumed `harness.py orca --merge` merges tasks that finished on their branch in an earlier run but never reached the base.

## 0.14.0 (2026-10-17)

**Project Enrollment and Shell Gating.** The harness now provides opt-in project enrollment and enforces shell gates for agents:
- `enroll.sh`: installs or updates the harness, runs doctor, and registers the project in Orca with `--orca` (including automation schedule, one automation per checkout).
- **Automation precheck**: executes `harness.py orca-nightly`, which opens an Orca terminal running `harness.py orca --merge --trust`; the automation agent reports only `harness.py orca-digest` (the last finished run's summary, kept in its own file).
- **Coordinator Lock**: ensures one coordinator per repository via an OS file lock; agents may not start `harness.py orca` or `orca-nightly`, but may run `orca --dry-run` and `orca-digest`.
- **CI Protect**: uses the default branch, preserves existing checks (including app bindings), reviews, and rules, and changes nothing if it cannot read current protection.
- **Machine guard**: in block mode, allows only the harness's own enroll.sh (the path machine.sh install records), and checks the paths and cd targets a shell command names; it fails open when its own lookup fails; it checks the repository of each written file and, for shell, the working directory.
- **Orca skill**: tells coordinators to plan with `--dry-run` and to ask the user to start runs.
- **Reviews**: Three Codex review rounds: 19 findings, then 9, then 3; all fixed with behaviour tests, except two documented limits: the machine guard can't see a shell command's paths built at run time, and it fails open when its own lookup fails.

## 0.13.3 (2026-10-17)

More from the ledger backlog run: **false escalations from over-adversarial grilling.**
- `format_money` was escalated over `Decimal('1E+100000000')`, and `parse_amount` over `str` subclasses and a CLI file-size limit (task 1.9's business). The griller's instruction to cover "abuse cases" applied hostile-input thinking to a local tool reading its own user's bank file.
- Now the griller judges abuse cases by the product's threat model (who supplies the input, across which trust boundary). It doesn't ask about inputs outside the PRD's domain or about another task's scope (at most a minor suggesting "out of scope").
- The analyst settles such questions under Out of scope with their source, instead of escalating them.

## 0.13.2 (2026-10-17)

Findings from the 10-task ledger backlog run:
- **Specs that never converge.** For `parse_amount`, the analyst and architect wrote 31 acceptance criteria, an exact regex and an error-message length cap. The griller kept finding blocker-level contradictions inside that detail, and the task was escalated after 3 rounds. Now:
  - the analyst specifies behaviour, not internals;
  - the architect keeps implementation out of the spec;
  - the griller asks for detail nobody asked for to be removed (major), not perfected, and reserves "blocker" for behaviour that would be wrong for users.
- **Codex in a worktree:** the worktree's git metadata lives in the main repository's `.git`, outside Codex's workspace-write sandbox, so `harness.py next` (and any git write) asked for approval. The coordinator now starts Codex with that `.git` as a writable root.
- **Coordinator log:** it now says when and why a task settles (blocked, done), and it watches the terminals it opened itself for approval prompts (the handle was missing).

## 0.13.1 (2026-10-17)

- **`harness.py orca --trust` also trusts the repository itself.** Claude Code decides trust for a git worktree by its main repository, so trusting only the task worktrees still blocked every Claude Code worker (`Agent startup blocked: agent-trust-workspace`). Found on the first run of the 10-task ledger backlog.

## 0.13.0 (2026-10-17)

- **`harness.py orca` runs a backlog, not just a batch.**
  - All ready tasks are queued; up to `--parallel` run at once, and the next starts when a slot frees.
  - Dependencies come from the task line: `(after: 1.2, 1.3)`. A task waits until they are `[x]` on the base branch, and `--dry-run` shows what it waits for.
  - `--merge` brings each finished task into the base branch, so the tasks after it build on it.
  - Conflicts only in `3-TASKS.md` (neighbouring task lines) and the memory and decision logs are resolved: the base's task list with the task marked `[x]`, and both sides of each log. Any other conflict aborts the merge and is reported.

## 0.12.1 (2026-10-17)

- **Codex workers report to Orca without permission prompts.** `.codex/rules/harness.rules` (harness-owned and lock-checked) allows exactly `orca orchestration check`, `send` and `ask` outside Codex's sandbox; everything else keeps Codex's own approvals (checked with `codex execpolicy check`). Codex loads it once the project's `.codex/` layer is trusted, which `harness.py orca --trust` does for task worktrees. This removes the manual approvals of the 0.12.0 live run.

## 0.12.0 (2026-10-17)

- **Orca coordinator: `harness.py orca`.** It drives ready tasks in parallel with Orca supervised workers, one Orca worktree per task and one worker per step. It asks `harness.py next` what each task needs, and runs approve, start, finish and the commit itself, through the gates.
  - **Questions between agents:** a worker asks the coordinator. An analyst or architect worker answers from the sources into the spec, with its source, and the reply says where. What nobody can answer is escalated.
  - **Griller questions** spanning both roles are answered by each role before the next grill, the blocker's owner first. A spec with only placeholder tech requirements goes to the architect.
  - **The agent per role** is set by `HARNESS_ORCA_AGENTS` (for example `judge=codex`). Launch commands come from `HARNESS_ORCA_LAUNCH`: Codex starts with the hook-trust bypass and without its update prompt.
  - **`--trust`** marks the task worktrees trusted for Claude Code and Codex.
  - **Lifecycle:** every delivery is acknowledged, and a worker is released only after it settles. A worker that Orca reports failed without a report (for example a blocked startup) escalates its task. A worker waiting at a permission prompt is logged and never answered. A step that comes back 3 times without progress is escalated.
- **Live run with Orca:** two tasks in parallel, Claude Code for the roles and Codex as the judge.
  - Both finished: analyst, architect, griller (with answer rounds), policy approval, tester, implementer, Codex judge (verdicts recorded through Codex's `SubagentStop` hook), scribe, commit.
  - One question the sources didn't settle was escalated and answered.
  - The run found and fixed these bugs:
    - the out-of-band snapshot was shared between worktrees, so parallel tasks saw each other's files as tampering;
    - the tester's acceptance files, and harness files, made `next` skip the implementer;
    - "permission" and "role" in ordinary prose made a spec risky (the defaults now name access-control phrases: RBAC, access control, user or admin roles, permission model);
    - Codex's directory-trust and update prompts blocked unattended starts.
  - **Still manual:** Codex asks before each `orca orchestration` command until you allow them once (see `backbone/HOOKS.md`).
- `next` sends a `[WIP]` task back to the griller when its spec changed during the build.

## 0.11.0 (2026-10-17)

- **Tester** (`HARNESS_TESTER`, user-only, default `off`): independent acceptance tests.
  - The new `tester` agent writes at least one acceptance test per AC from the spec, before the code exists, in files matching `HARNESS_ACCEPTANCE_PATHS` (default: paths containing `acceptance`). They should fail at that point.
  - The tester may write only there, and the implementer may not write there.
  - On the tester's Stop, the harness records which files cover which criteria, and a fingerprint of them (`backbone/.verdicts/<id>.tests.json`). It refuses to record while a criterion has no acceptance test.
  - The judge gate refuses to finish a task without recorded tests, with a criterion uncovered, or with the tests changed since, including through the shell. The judge's evidence no longer comes from the code's own author.
- **Debugger** (`HARNESS_DEBUGGER`, default `on`): after a judge fail, `next` sends the task to the new `debugger` agent before the implementer.
  - It changes nothing. It reproduces the failure and records a fix brief, with a root cause, a fix and an owner per problem (`backbone/.verdicts/<id>.debug.json`).
  - `next` hands the brief to the implementer, and flags causes owned by the tester, analyst or user under `needs`.
- `next` gains the steps `test` (tester) and `diagnose` (debugger). The Codex and OpenCode adapters record both roles, and their agents are generated.
- Existing projects get the new settings commented out in `harness.conf` on update.

## 0.10.0 (2026-10-17)

- **Codex and OpenCode reach the same gates as Claude Code.** Every CLI's hooks call `harness.py hook <event> --from <cli>`, which normalises the input before any gate runs.
  - Codex: `.codex/hooks.json`. Its `apply_patch` edits are parsed and checked file by file; verdicts come from `SubagentStop`; a skill counts as loaded when its SKILL.md is printed; the Stop hook always answers with JSON, as Codex requires.
  - OpenCode 2 (and 1): `.opencode/plugins/harness.js` translates `shell`, `edit`, `write` and `patch` calls and refuses blocked ones by throwing (fail closed on crashes and timeouts). Verdicts come from the `subagent` tool's result. Its primary agents (`build`, `plan`) count as the main session.
  - The role agents for both are generated from `.claude/agents/` by `tools/gen_agents.py`. Codex has no per-agent tool list, so the harness now holds the griller and judge to "no edits" itself, by role.
  - Live checks: in both Codex 0.162 and OpenCode 2.0.26, a `git commit -n` and a forged verdict file were refused by the harness hooks.
- **Role sessions:** `HARNESS_ROLE=<role>` makes a whole session one role (a coordinator's worker). It is held to that role's write scope, records the griller's or judge's verdict when it stops, and leaves the Definition of Done to the coordinator.
- **Coordinator API:** `harness.py state`, `next <id>`, `questions <id>`, `start <id>` and `finish <id>`. A coordinator learns the next step and its role from the artifacts the gates check, and moves task lines through the same gates as an edit. Griller questions are routed: design to the architect, the rest to the analyst.
- **Orca:** with `HARNESS_ORCA_RUN` set, `escalate` also posts an `escalation` message to the Orca Run.
- **Runner:** reads Codex's `exec --json` (turns) and OpenCode's `run --format json` (cost per step) logs, and stops when either can't start. The Claude Code trust check applies only to `claude` commands. A Codex command without `--dangerously-bypass-hook-trust` is refused, because Codex would skip untrusted project hooks.

## 0.9.1 (2026-10-13)

- **`update.sh` brings new settings into `harness.conf`.** The file is project-owned, so update never rewrote it, and every new setting meant copying lines from the template by hand. Update now appends any setting the template has and the project's file lacks, **commented out** and with the template's explanation, and reports it as `migrate`. Nothing changes until you uncomment a line; a key you commented out yourself counts as present and isn't added again. User-only settings still need a commit as the user once you uncomment them.

## 0.9.0 (2026-10-13)

- **Knowledge source for grilling (autonomous mode).** When `backbone/` doesn't answer a griller question, the analyst and architect search a read-only notes vault behind an MCP server registered as `knowledge` (for example the second-brain vault). A clear answer becomes an assumption citing `vault:<path>`; a question that is silent, vague, contradicted, or already in the vault's open-questions register is escalated as before. A blocker may be settled from the vault only by an accepted decision record. Nothing is written to the vault.
  - New user-only settings: `HARNESS_KNOWLEDGE_ROOT` (the vault folder; empty = off), `HARNESS_KNOWLEDGE_PATHS` (folders agents may read and cite) and `HARNESS_KNOWLEDGE_TOOLS` (the read-only tool names).
    `backbone/harness.conf` is project-owned, so `update.sh` doesn't add them: existing projects copy the block from the template, and commit it as the user (`HARNESS_VERIFY=off`).
  - The hooks refuse the server's write tools, any knowledge tool while the source is off, and reads outside the allowed folders.
  - `approve` refuses an assumption without a `(source: ...)`, and a `vault:` citation that isn't an existing note in the allowed folders.
  - The griller re-reads every cited source and raises the question again when the note doesn't back the assumption.
  - `.claude/settings.json` gains a `PreToolUse` hook for `mcp__knowledge__.*` and allows `mcp__knowledge` for unattended sessions (the hook keeps it read-only). Doctor warns when the source is on but no `knowledge` server is registered; `report` counts lookups.
- **Stricter `approve`:** every assumption needs a source, with or without a knowledge source.
- **Live runs against the second-brain vault** (2 tasks, with read access limited to the engineering folders):
  - First run: one lookup only. The analyst picked "fixed delay, no jitter" as its own choice, while the vault's reliability note says exponential backoff with jitter. So the analyst and architect now check the vault before any default or design choice of their own, and the griller searches it against such choices.
  - Second run: 12 lookups, including the open-questions register. Exponential backoff was settled from `vault:25-Reliability/rel-Reliability-Failover.md`. The numbers the vault doesn't give (base wait, factor, cap) were escalated with proposed values, and the griller flagged dropping the jitter the note asks for.
  - The hook points agents at Read when they ask the knowledge server for a project file, and at the plain path when they pass a `vault:` citation as a path.

## 0.8.3 (2026-10-13)

- **Fewer false escalations in autonomous mode:** the policy approval no longer reads the spec's Skills section. In the first sandbox run, the architect explained why `security` wasn't needed ("no auth, secret or personal data is handled"), and the keyword check escalated a slug-length task as touching auth, secrets and personal data. Requirements, acceptance criteria, architecture and the diff's sensitive paths are still checked.
  - The analyst and architect are told not to name risks to rule them out, since a negated mention still matches elsewhere in the spec.
- **Sandbox: first real task.** After the fix, the runner took a task from spec to a judged commit inside the sandbox in under 2 minutes with a `CLAUDE_CODE_OAUTH_TOKEN`. The agent passed git and the harness hooks through the firewall, and `verify --range` passes on its commit.
  - Git inside the container needs a user name and email. VS Code copies your `~/.gitconfig` into a dev container; with other tools, set them in the workspace.

## 0.8.2 (2026-10-13)

- **Sandbox built and checked for the first time** (OrbStack, Docker 29). The outbound allowlist works: the Anthropic API and GitHub are reachable, everything else is dropped. The hooks block inside the container, and the self-test passes there.
  - **Bug fixed:** the `~/.claude` volume was created owned by root, so Claude Code couldn't write its sessions or settings. The image now creates the folder for the `agent` user before the volume mounts on it.
  - No agent task has run inside the sandbox yet.
- **Subscription credentials:** the sandbox and the `harness-judge.yml` template accept `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`) as well as `ANTHROPIC_API_KEY`, so unattended runs and the CI judge can use a Claude subscription instead of per-token billing.
  - `harness-judge.yml` is project-owned: existing projects add the `CLAUDE_CODE_OAUTH_TOKEN` and `HAS_AUTH` lines themselves.
- **Runner:** an agent session that fails at no cost with an error (not logged in, bad API key) stops the run. Before, each task was retried and then escalated with a misleading "no resolution" note. With `--worktree`, the task's branch is removed so the next run retries it.
- **Self-test in CI** on Ubuntu and macOS. The test API stubs no longer resolve their host name on start, which hung on macOS.

## 0.8.1 (2026-10-11)

- **CI workflow templates use current action versions:** `actions/checkout@v7` and `actions/setup-node@v7`, instead of v4, which GitHub runs on a deprecated Node 20 and warns about.
  - `harness-verify.yml` is harness-owned, so `update.sh` replaces it.
  - `harness-judge.yml` is a project-owned template, so existing projects change its two `@v4` lines themselves.

## 0.8.0 (2026-10-09)

Hardening from the first live unattended run, and the last trust gaps in autonomous mode.

- **Found in the live run (1 task, about 85 minutes, ended BLOCKED with no code):** in a folder Claude Code hasn't trusted, `claude -p` ignores the project's hooks, agent hooks and permissions, so the griller's verdict recorder never ran. The agent correctly escalated rather than forge a verdict.
  - `harness.py run` and `ci-judge` now refuse an untrusted workspace, and doctor warns in autonomous mode.
  - The sandbox and the CI judge trust their own workspace.
- **Bug fixed:** `escalate` (and every task-line parser) could match the example task line inside the HTML comment in `3-TASKS.md`. With the usual first task id `1.1`, the BLOCKED note landed on the comment and the real task stayed runnable.
- **Independent CI judge:** `harness.py ci-judge --range` re-judges tasks a pull request finishes with a fresh session (`HARNESS_CI_JUDGE_CMD`), re-runs the tests, and applies the re-derivation rules. There's a project-owned workflow template, `harness-judge.yml`.
- **`harness.py ci-protect`:** requires the `verify` check (and optionally `judge`) on a branch, and creates the `harness-change-approved` label.
- **Assumptions:** the spec template has an Assumptions section. In autonomous mode `approve` refuses a spec whose griller asked questions while Assumptions is empty. The analyst records settled answers with their source and keeps specs proportionate.
- **Out-of-band changes** (autonomous): a snapshot of the protected files is compared after each shell command. Changes made outside the file tools (for example by a script) are logged and the `[WIP]` task is escalated. Restores to the committed version are fine.
- **Runner:**
  - `--worktree [--pr]` runs each task on its own branch, optionally opening a pull request, and `--only <id>` runs one task.
  - `HARNESS_RUN_MAX_COST` sets a per-run budget, using cost and turns from `--output-format json` (now the default `HARNESS_AGENT_CMD`).
- **Sandbox template** `.devcontainer/harness-agent/`: outbound allowlist, trusted workspace, unattended agent command. Untested on this release.
- **Doctor** flags skills not verified within `HARNESS_SKILL_MAX_AGE` days (default 180), or with no `last-verified` date.
- **`harness.py report --json`**, plus agent cost and out-of-band change counts in the report.
- **No `__pycache__`** written into projects.
- **Reading `core.hooksPath` is allowed;** only setting or unsetting it is refused. This false positive was found by a live probe, which also confirmed that in a trusted folder both the project hooks and the agent (frontmatter) hooks load under `claude -p`.
- **Hooks fail closed on time.** A hook Claude Code kills for running too long lets the tool call through. Gate hooks now have their own 25-second budget (settings and agent hook timeouts are raised to 30 seconds), `git` calls time out inside hooks, and a gate that runs out of time refuses the call.
- **Second live run, in a trusted folder: success end to end.** One task went spec → griller (2 passes, 8 minor questions settled as Assumptions) → policy approval → implementer → judge (pass on round 1; tests re-run by the harness) → scribe → `[x]` and committed. That took 21 turns and $6.39. Wall time was 4.8 hours for about 20 minutes of work, because the idle Mac slept; HOOKS.md now recommends `caffeinate -i`.
- **Self-test:** 490 checks.

## 0.7.0 (2026-10-09)

Unattended runs, with CI as the authority.

- **`harness.py run`** (autonomous mode, user or scheduler only): for each ready task (a `[WIP]` one first, BLOCKED ones skipped), it starts a fresh session with `HARNESS_AGENT_CMD` (prompt on stdin).
  - Budgets: `HARNESS_RUN_TASK_TIMEOUT` per session and `HARNESS_RUN_ATTEMPTS` per task.
  - The outcome is read from `3-TASKS.md`: done when `[x]` and committed, otherwise retried and then escalated as `runner`.
  - It honours the kill switch between sessions and keeps a log per session. Agents can't start it.
- **CI workflow** `.github/workflows/harness-verify.yml` (harness-owned): runs `verify --range` on every pull request with the base branch's `scripts/harness/lib` (new `HARNESS_ROOT`), so a pull request can't change its own verifier. In a range, harness changes and user-only setting changes need the `harness-change-approved` label.
- **The lock is protected:** agents can no longer edit `backbone/.harness-lock.json`. Before, the main session could rewrite it to match a modified harness file.
- **Event log** `.git/harness/events.jsonl` (blocks, verify refusals, verdicts, approvals, escalations, run attempts), summarised by `harness.py report`.
- **Self-test:** 441 checks.

## 0.6.0 (2026-10-09)

Autonomous mode: the harness runs without a human in the loop, and the human-only decisions become policy or escalations.

- **`HARNESS_AUTONOMY`** (`supervised` default, or `autonomous`; user-only). AGENTS.md section 7 replaces every "ask the user", and session start announces the mode.
- **Policy approval:** `harness.py approve <id>` writes `Approved-by: policy:low-risk (...; base <commit>; ...)` for a valid, grilled spec only when it is low-risk.
  - **Risk** is deterministic: `HARNESS_RISK_TERMS` in the spec, `HARNESS_RISK_PATHS` it names, or a referenced ADR that isn't Accepted.
  - When the task finishes, the judge gate re-assesses the diff since the base commit: sensitive paths, or more than `HARNESS_RISK_MAX_FILES` files.
  - `harness.py risk <id>` shows the assessment. `HARNESS_AUTO_APPROVE` (`low`/`off`).
- **Escalation:** `harness.py escalate <id> --reason ...` parks a task (`BLOCKED:` note, out of `[WIP]`) and appends to `backbone/escalations.md`, optionally opening a GitHub issue (`HARNESS_ESCALATE_GH`).
  - BLOCKED tasks can't start, and agents can't clear the note or edit the file.
  - The griller's and judge's recorders escalate automatically after `HARNESS_GRILL_MAX_ROUNDS` / `HARNESS_JUDGE_MAX_ROUNDS` fails.
  - `harness.py escalations` lists open entries.
- **Kill switch:** `.git/harness/STOP` refuses every tool call and lets the session end.
- **Stop hook** acts as `block` in autonomous mode.
- **Doctor:** errors on autonomous mode without `HARNESS_TEST_CMD`, or with verify or a gate off.
- **Self-test:** 419 checks.

## 0.5.0 (2026-10-09)

The gates hold no matter how a change is made. A probe of 0.4.2 found that every file-level gate could be bypassed through the shell (`sed -i` on `3-TASKS.md`, `echo Approved-by: >> spec`, a Python one-liner writing a verdict), that `git commit -n` and `core.hooksPath` switched off the git hooks, and that a task marked `[x]` with no spec, grill or judge verdict could be committed.

- **`harness.py verify`:** re-checks the gates on the resulting state, not on the edit.
  - It runs in pre-commit on the staged change, and in CI with `verify --range <base>..HEAD`.
  - It checks that new `[WIP]`/`[x]` tasks passed the start gate, and that finished tasks have a judge pass matching the committed code.
  - It also checks that verdict history is append-only, user-only settings are unchanged, harness enforcement files match the lock, and settings still run the hooks.
  - `HARNESS_VERIFY` (`block`/`off`, user-only) controls it; the user commits a deliberate exception with `HARNESS_VERIFY=off`.
  - `HOOKS.md` has a GitHub Actions example.
- **Shell checks:** commands are split into segments and tokenized instead of matched as raw text.
  - Shell writes to `backbone/`, `scripts/harness/`, `.claude/`, `AGENTS.md`, `CLAUDE.md`, `.git/hooks`, `.git/harness` and `.git/config` are refused. This covers redirections, `rm`/`mv`/`cp`/`tee`, `sed -i`, `git rm`, and interpreter one-liners and heredocs; `cd`, `bash -c` and `eval` are followed.
  - Also refused: `git commit -n`, `core.hooksPath` changes, `HARNESS_*=`/`SKIP_BUILD=` from the shell, `+<ref>`/`--mirror`/delete pushes, `find / -delete`, `DELETE` without `WHERE`, and `curl | sh`.
  - `@bash` rules no longer match commit messages or data heredocs, so `git commit -m "docs: why we never drop table"` is allowed.
- **The judge's tests are run by the harness:** on a claimed pass the recorder runs `HARNESS_TEST_CMD` (`HARNESS_TEST_TIMEOUT`, default 900 s) and records `test_run` (exit code, duration, output hash and tail) in the verdict. A failure or timeout turns the pass into a fail, and test evidence in the judge's JSON is ignored. The judge's hook timeout is 1200 s.
- **Recorded passes are re-derived** from their stored evidence by the gates, so a hand-written `{"verdict": "pass"}` does not count.
- **ADR acceptance is the user's:** agents can't set an ADR to `Accepted`, and an accepted ADR is frozen except for being superseded.
- **Orchestrator scope** (`HARNESS_ORCHESTRATOR_SCOPE`, user-only, default `on`): the main session (no `agent_id`) may edit only `backbone/` docs and configuration, `.claude/skills/` and `CLAUDE.md`. Specs, ADRs and code go through the role agents.
- **`SKIP_BUILD=1` is user-only**, like the other escape hatches.
- **Self-test:** 389 checks, up from 314.

## 0.4.2 (2026-10-05)

- **java pack:** test paths now include `src/intTest` (Gradle's common name for an integration-test source set), for the JUnit-assertion rules, the `java-test` route and the `gradle` option's `HARNESS_TEST_PATHS`. The gap was found by the griller in the first live trial.

## 0.4.1 (2026-10-05)

- **Decision layer: `ollama` provider** for a local Jev-style decision endpoint (Ollama's `/v1/systemone`, default model `nimble`).
  - Data stays on the machine and calls are free.
  - `HARNESS_DECISION_URL` overrides the endpoint, and is user-only like the other decision settings.
- **Decision thresholds:** a choice's `warn_if` can use `min_probability`, the probability of the chosen option, besides `min_confidence`. Local Jev-style models report a low confidence even for likely answers.
- **The `claude` provider uses plain HTTPS** (standard library), so there's no SDK to install.

## 0.4.0 (2026-10-05)

The stack is decided in design, not at install; the reviewed skill library from agentic-backbone.

- **Stack-neutral install:** nothing language- or tool-specific is installed or assumed.
  - First-run setup records the stack in an ADR.
  - A **catalog** of stack packs ships inert in `scripts/harness/catalog/`.
  - `harness.py catalog` lists the packs. `harness.py adopt <pack> --adr ADR-NNN --with ... --without ...` adopts them only from an **Accepted** ADR that names them, and only with every pack option decided.
  - Adopted rules and routes are written into the project's `guardrails.conf` and `routing.conf` as blocks citing the ADR, and options set `harness.conf` values.
  - `adopt --remove` undoes an adoption. Updates refresh adopted packs' files. Doctor warns when a pack's ADR is no longer Accepted.
- **Catalog packs** were rewritten against the review findings (Java 25 API fixes, no Spring/Lombok/JPA in examples), with every tool choice conditional on an option:

  | Pack | Skills | Options |
  |---|---|---|
  | `java` | `java`, `java-review`, plus `java-test` via the `junit5-assertj` option | `gradle`/`maven`, `no-lombok` |
  | `quarkus` | `quarkus`, `quarkus-cdi`, `native-test.sh` | `no-spring`, `hexagonal-layers`, `named-use-cases` |
  | `jdbi` | `jdbi` | `no-orm`, `hexagonal-layers`, `flyway` |
  | `container` | `containers`, `container-security` | `podman`/`docker` |

  The rules ported from agentic-backbone's `validate-quarkus.sh` are now pack options.
- **New core skills:**
  - `code-quality`, routed to all source files;
  - `module-testing`, routed to tests, with acceptance-criterion traceability;
  - `security`, covering the OWASP Top 10:2025 and NIST SP 800-63B rev. 4;
  - `changelog`, used on demand.
- **Merged into existing core skills:** `architecture` gains `review.md` (with the driving/driven port labels fixed) and `api-design` gains `compatibility.md` (Deprecation/Sunset headers). Every skill now has a **Linked skills** section.
- **`harness.py scan`:** checks the full content of existing files against the rules (drift). It is reported at session start and by `doctor.sh`.
- **Warning rules for shell commands,** reported after the command runs.
- **commit-msg** warns when the scope matches no staged path.
- **Stop hook** nudges to commit when no task is `[WIP]` and many files have changed.
- **`8-WORKFLOW`** gains commit scope and BREAKING CHANGE rules. The judge loads `code-quality`, `module-testing`, `security` and adopted `*-review` skills.
- **Self-test** enforces the skill format contract: frontmatter first, SKILL.md at most 220 lines, linked skills that exist, and no secret-like literals.

## 0.3.0 (2026-10-04)

The define, build, judge and record pipeline.

- **Specs:** one per task in `backbone/specs/<id>.md` (template `backbone/templates/spec.md`).
  - Numbered requirements `REQ-<id>-<n>` and Given/When/Then acceptance criteria `AC-<id>-<n>`, each linked to its requirements.
  - NFRs, an Architecture section with the governing ADRs (at least one required), Skills, Out of scope, Open questions, and Approval.
  - `harness.py spec-check <id>` reports readiness.
- **ADRs** are files in `backbone/adr/` (template `backbone/templates/adr.md`), and `5-DECISIONS.md` is now their index. The seed includes `ADR-001`.
- **Agents:** `analyst` (spec), `architect` (ADRs, tech requirements, skills), `griller` (adversarial spec review), `implementer` (code and tests), `judge`, `scribe`. Analyst, architect, implementer and scribe each have a hook-enforced write scope. `planner` is removed.
- **Start gate:** a task becomes `[WIP]` only with a valid spec, a griller pass on the current spec and ADRs (spec and ADR fingerprint), and the user's `Approved-by:` line. Agents can't write approval lines, and approved specs are frozen.
- **Skill gate:** before editing a file, an agent must have loaded (read or invoked) every skill routed to its path in `scripts/harness/routing.core.conf` and `backbone/routing.conf`. For code during a task, it also needs the skills the spec lists. This is tracked per session in `.git/harness/sessions/`.
- **Judge gate** now judges against the spec. Every AC must be evaluated as met, list its tests, and be mentioned in a test file (`HARNESS_TEST_PATHS`). Tests must be reported `passed`.
- **Harness skills** in `.claude/skills/`: `requirements-writing`, `adr-writing`, `architecture`, `api-design`, `openapi`.
- **New user-only settings:** `HARNESS_SPEC_GATE`, `HARNESS_SKILL_GATE`; plus `HARNESS_TEST_PATHS`.
- The task format is now one line per task, `- [ ] **Task <id>: <title>** (spec: ...)`. The steps and "Done when" lists move into the spec.
- **Upgrade notes from 0.2.0:**
  - Verdict files are now named `<id>.judge.json` and `<id>.grill.json`. Old `<id>.json` files are ignored.
  - A task already `[WIP]` keeps going, but finishing it needs a spec with acceptance criteria and a judge pass. Otherwise the user finishes it or switches `HARNESS_JUDGE_GATE` off.
  - Add `HARNESS_SPEC_GATE` and `HARNESS_SKILL_GATE` to `harness.conf` to make them explicit; both default to on.
  - `routing.conf` and `adr/ADR-001` are created by the update.

## 0.2.0 (2026-10-04)

Agent roles and the judge gate.

- New harness-owned agents in `.claude/agents/`:
  - `planner`: read-only; drafts tasks with "Done when" criteria.
  - `judge`: independent review that returns a structured verdict.
  - `scribe`: writes decisions and memory; a scoped hook limits it to `5-DECISIONS.md` and `6-MEMORY.md`.
- Judge gate: finishing a `[WIP]` task requires a current pass verdict.
  - The judge's scoped Stop/SubagentStop hook records each verdict in `backbone/.verdicts/<task>.json`, with a fingerprint of the code (git tree hash excluding `backbone/`).
  - A claimed pass is recorded as a fail if the judge's own evidence shows an unmet criterion, a blocker or major finding, or failed tests.
  - Rewording or deleting a task line counts as finishing it; reverting to `- [ ]` abandons it.
  - After `HARNESS_JUDGE_MAX_ROUNDS` fails, the agent is told to escalate to the user.
  - Agents can't write verdicts or change `HARNESS_JUDGE_*`.
- New task format: tasks are list lines (`- [ ] **Task <id>: ...**`) with nested "Done when" and steps. `[WIP]` goes on task lines only.
- `doctor.sh` checks the judge configuration.
- **Upgrade note:** the gate is on by default for updated projects too. Existing tasks need "Done when" criteria before the judge can pass them. To finish old tasks without review, set `HARNESS_JUDGE_GATE="off"` in `backbone/harness.conf` yourself.

## 0.1.0 (2026-10-04)

First release. Extracted from `agentic-backbone` as a stack-agnostic core.

- `bootstrap.sh` / `update.sh`: install into any repo root, with hash-tracked updates, conflict files, `--dry-run`, `--force`, and `status`.
- Settings merge: only harness hook entries are replaced; custom hooks, permissions and other settings are kept.
- Git hooks via `core.hooksPath`, so they work in worktrees and nothing is copied into `.git/hooks`.
- A single Python runtime for all hooks, using the output formats Claude Code reads:
  - Blocks go through exit 2 with the reason on stderr.
  - Feedback goes through `additionalContext`.
  - The Stop hook uses `systemMessage`, or `decision: block` guarded by `stop_hook_active`.
- Guardrail rules in a data file (`guardrails.conf`), with core rules for destructive commands and secrets.
- The WIP check matches task lines only. A second `[WIP]` task is refused at edit time.
- Session start reports unfinished setup (FILL placeholders), the open WIP task and harness errors in a few lines.
- `doctor.sh` health check.
