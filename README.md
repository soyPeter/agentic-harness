# Agentic Harness

A stack-agnostic harness for AI coding agents such as Claude Code, Codex and OpenCode. Install it into any git
repository and every change goes through **one defined, gated pipeline**, whoever or whatever starts it, while people
set the rules. The four diagrams below are explained in [docs/sdlc](docs/sdlc/README.md). Solid shapes show shipped
harness mechanisms, and enforcement depends on the project's enabled gates and required CI checks; dashed ones show
unbuilt behavior or behavior outside the harness, since ADR acceptance and implementation status are separate; the
orange person marks each point where the harness waits for a human.

The harness never generates application code. On the first session, the agent interviews you to fill in the project's
knowledge, stack ADR, language skill and routes. Requirements: `git` and `python3` (3.8 or later, standard library
only).

## The factory

![The factory: signals, define, one start gate that checks approval and task dependencies, build, judge and deliver with journalled outward writes, merge and observe, with people setting the rules above](docs/sdlc/1-factory.svg)

- **People set the rules.** Only the user accepts an ADR, writes the tool contracts in `tools.conf`, admits or
  revokes third-party skills in `admissions.conf`, or changes the user-only keys of `harness.conf`.
- **Signals.** Work starts from a person, an issue-tracker ticket or the task list, and from the harness's own
  feedback: escalations, red CI, failure-class proposals and `harness.py report` candidates.
- **Two lanes, one standard.** A supervised session (the default) or an autonomous run; either way the task passes the
  judge, the three review lenses, verify and `harness-verify` in CI. Then a person merges the pull request (ADR-002).
- **What fails becomes the next task.** Tracing a production incident back to its pull request and spec is accepted
  in [ADR-007](docs/adr/ADR-007-evidence-closed-loop.md), but not built.

[ADR-008](docs/adr/ADR-008-harness-inside-agent-factory.md) (Accepted) places this pipeline inside each lane of an
always-on agent software factory: the factory owns the doors, sender checks, identity, keys and lanes; the harness owns
everything inside a lane and stays the system of record for task state. The harness side of that contract ships in
0.31.0 (contract v1, provenance intake, per-task budgets, external delivery, the `no-merge` profile); the factory's
own adapter is unverified, and the [readiness audit](docs/research/2026-11-factory-integration-readiness.md) lists what
a live pilot still needs.

## One task, request by request

![A sequence diagram of one task, from the request to the merged pull request, with the start gate's dependency check and the journalled pull request write](docs/sdlc/2-task-flow.svg)

- **Definition first**: one spec per task, questioned by an adversarial `griller` until it passes (a light-lane task
  skips it), then approved by the user. An approved spec is frozen.
- **Task order**: a task whose line says `(after: ...)` starts, and is picked by `next`, `run` and Orca, only once
  those tasks are `[x]` ([ADR-017](docs/adr/ADR-017-task-dependency-gate.md): Proposed, and built since 0.32.0).
- **Skills and tools**: `routing.conf` names the skills an agent must load before it edits a file, and
  `backbone/tools.conf` says what each tool may do.
- **Judging and review**: an independent `judge`, whose verdict a hook re-derives from the evidence, then three
  `reviewer`s, one lens each: correctness, structure and lean.
- **Delivery**: the `deliverer` pushes the branch, opens the pull request with each task's receipt and watches CI. The
  hooks refuse its merge commands. The harness journals each in-scope outward write before it runs (creating or
  editing a pull request, creating an issue, issue-tracker receipt comments); one with no observed result is never
  retried, and parks the repository until the user reconciles it with `harness.py write-reconcile`
  ([ADR-011](docs/adr/ADR-011-indeterminate-side-effect-outcomes.md): Proposed, and built since 0.32.0).

## Who decides, by Change-Class

![Change-Class ladder: light lane, spec approval in supervised and autonomous mode, receipt labels and merge, per class](docs/sdlc/3-change-class.svg)

- The spec declares its `Change-Class`: `docs`, `refactor`, `feature` or `schema`
  ([ADR-002](docs/adr/ADR-002-change-class-ladder.md)). The class decides whether the light lane applies, whether
  autonomous mode may approve the spec by policy, and which risk label the receipt suggests.
- Whatever the class, a person approves every spec in supervised mode and merges the pull request.
- Autonomous mode (opt-in, user-only) approves only low-risk `docs` and `refactor` specs and escalates the rest. A kill
  switch halts everything.

## What the harness can prove

![The evidence chain from spec to receipt, its independent checks, and shipped evidence extensions under accepted ADRs](docs/sdlc/4-evidence.svg)

- **Change receipt** (`harness.py receipt <id>`): what changed, each acceptance criterion with its tests and what is
  *not* verified, built from the spec, the verdicts and the diff, not from what the agents said.
- **Verify**: the gates are checked again on every commit and, in CI, with the **base branch's** verifier.
- **Traceability export** ([ADR-004](docs/adr/ADR-004-traceability-export.md)) and optional **signed verdict
  attestations** ([ADR-005](docs/adr/ADR-005-verdict-attestations.md)).
- **What binds whom**: the hooks and gates bind agents; CI's `harness-verify` is what binds everyone, once it is
  required.

## What the harness records

As a by-product of its work, the harness builds a knowledge base of each project's requests, decisions, changes and
lessons:

- **Requests**: a task line in `backbone/3-TASKS.md` and one spec per task, `backbone/specs/<id>.md`, with its
  requirements and acceptance criteria ([AGENTS.md](payload/owned/AGENTS.md#4-task-protocol)).
- **Decisions and lessons**: ADRs in `backbone/adr/`, indexed in `backbone/5-DECISIONS.md`. After the judge passes a
  task, the `scribe` writes an ADR for each implementation decision no ADR covers, and adds lessons and traps to
  `backbone/6-MEMORY.md`, which agents check before each task ([AGENTS.md](payload/owned/AGENTS.md#3-the-pipeline)).
- **Project knowledge**: the PRD, planning, knowledge and conventions pages, filled in at first-run setup
  ([AGENTS.md](payload/owned/AGENTS.md#1-first-run-setup)).
- **Per change**: the verdicts in `backbone/.verdicts/`, the change receipt in the pull request, and the traceability
  export, requirement → acceptance criterion → test → verdict → commit, also as ReqIF
  ([HOOKS.md](payload/owned/backbone/HOOKS.md#change-receipt)). At release time the `changelog` skill writes the
  CHANGELOG entries from the Conventional Commits ([skill](payload/owned/.claude/skills/changelog/SKILL.md)).
- **History**: the event log, read with `harness.py trace <id>` and `harness.py report`. It is kept in the git
  directory, local to each clone, and never committed
  ([HOOKS.md](payload/owned/backbone/HOOKS.md#event-log-trace-and-report)).
- **Limits**: it is per repository, not a knowledge base shared across projects. The optional knowledge source
  (`HARNESS_KNOWLEDGE_ROOT`) is read-only input for answering the griller's questions
  ([HOOKS.md](payload/owned/backbone/HOOKS.md#knowledge-source-harness_knowledge_root)).

## Install

```sh
./bootstrap.sh /path/to/repo [--name my-service] [--git-init] [--dry-run]
cd /path/to/repo && git add -A && git commit -m "chore: adopt agentic harness"
```

Then start an agent session in that repo. It reports **SETUP INCOMPLETE** and runs first-run setup with you
(`AGENTS.md` section 1). After a fresh clone, each developer runs `git config core.hooksPath scripts/harness/git-hooks`
once. `./update.sh status /path/to/repo` shows what is outdated or edited locally, and `./update.sh /path/to/repo`
applies the update. Updating, switching modes and what each install writes: [docs/install.md](docs/install.md).

## Thin mode

In thin mode the engine isn't copied into the project: an agent plugin, installed once per machine, runs the release
the project pins ([ADR-001](docs/adr/ADR-001-thin-mode-plugin.md)). Install the plugin for each agent CLI you use, at
the release your projects pin:

- Claude Code: `/plugin marketplace add soyPeter/agentic-harness#v<version>`, then
  `/plugin install agentic-harness@agentic-harness`. A thin project names both in `.claude/settings.json`, so Claude
  Code offers them to teammates.
- Codex: `codex plugin marketplace add soyPeter/agentic-harness --ref v<version>`, then
  `codex plugin add agentic-harness@agentic-harness`. Codex runs the plugin's hooks once you trust them (`/hooks`).
- OpenCode: a global plugin file, `~/.config/opencode/plugins/agentic-harness.js`, containing
  `export { default } from "/path/to/agentic-harness/plugin/opencode.js";`, where the path is a checkout of the
  release.

Then start a project from its repository root with
`python3 /path/to/agentic-harness/plugin/launcher.py init --thin [--version <version>]` (in Claude Code,
`/agentic-harness:init`), and commit what it writes. Upgrading, where the pin and the plugin move together
([docs/install.md](docs/install.md#upgrade-a-thin-project)), switching an installed project (`update.sh --to-thin`,
`update.sh --to-full`), CI and the limits: [docs/install.md](docs/install.md#thin-mode).

## Driving it

- **Agent CLIs**: the same gates for Claude Code, Codex and OpenCode, and the Codex and OpenCode role agents are
  generated from the Claude Code ones ([HOOKS.md](payload/owned/backbone/HOOKS.md#agent-clis-claude-code-codex-opencode)).
- **Orca coordinator** (`harness.py orca`): drives tasks in parallel with Orca supervised workers, one per step and one
  worktree per task ([HOOKS.md](payload/owned/backbone/HOOKS.md#orca-coordinator-harnesspy-orca)).
- **Coordinator API**: `state`, `next`, `questions`, `start`, `finish` and `contract --json` let a coordinator or an
  agent factory drive tasks without knowing the workflow, and `intake` turns a factory request into a task
  ([HOOKS.md](payload/owned/backbone/HOOKS.md#coordinator-api)).
- **Runner**: `harness.py run` drives ready tasks unattended, one fresh agent session per task, with time and cost
  budgets ([HOOKS.md](payload/owned/backbone/HOOKS.md#runner-harnesspy-run)).
- **Knowledge source** (opt-in, user-only): in autonomous mode, griller questions `backbone/` can't answer are looked
  up in a read-only notes vault, with citations the harness checks
  ([HOOKS.md](payload/owned/backbone/HOOKS.md#knowledge-source-harness_knowledge_root)).
- **Observability**: `harness.py report` summarises the event log, and `harness.py trace <id>` shows one task's
  history ([HOOKS.md](payload/owned/backbone/HOOKS.md#event-log-trace-and-report)).
- **Eval replay**: refused and allowed hook calls are captured, exported as fixtures the user commits, and replayed
  against an engine ([HOOKS.md](payload/owned/backbone/HOOKS.md#captured-calls-and-eval-replay-harnesspy-eval)).

## Sandbox and model provider routes

Unattended runs can go through the sandbox in `.devcontainer/harness-agent/`, where a second container limits the
agent's outbound traffic to an allowlist ([ADR-003](docs/adr/ADR-003-sandbox-backends.md),
[HOOKS.md](payload/owned/backbone/HOOKS.md#runner-harnesspy-run)). The policy for the model hosts on that list:

- **First-party hosts by default.** Model traffic goes to the model provider's own hosts. The default allowlist holds
  `api.anthropic.com` and `statsig.anthropic.com` for the model, and GitHub's hosts. A session that runs Codex needs
  OpenAI's own host, `api.openai.com`. Only the user adds a host, in `HARNESS_FIREWALL_ALLOW` on the `egress` service
  of `docker-compose.yml`.
- **A router or marketplace host needs a recorded human decision.** Before a model router's or a marketplace's host
  goes on the allowlist, a person decides it and the decision is written down, with a pinned list of the upstream
  providers that route may use.
- **Zero data retention is a contract term, not a control.** A ZDR flag says what a provider agreed to. The harness
  can't check it, and it binds only the first hop, not the providers a router passes the prompt to.
- **The policy controls routes, not what providers do with prompts.** It says which hosts model traffic may reach,
  and nothing about what a provider keeps, logs or loses once it has a prompt.

This is a written policy, and the harness doesn't check a host against it. A receipt shows the sandbox's
`allowlist_hash`, so a changed list is visible; who decided the change is not. Outside the sandbox the harness limits
no traffic: the agent CLI's own configuration chooses the model host. The policy is work package E1 of the
[brokered credentials plan](docs/research/2026-11-brokered-credentials-egress-proxy-plan.md)'s appendix. The plan's
proxy, its canary (E2) and its read checks (E3) are parked.

## Stack-neutral by design

The harness assumes no language, framework or tool. The stack is decided in the design phase, in an ADR you accept;
only then does the project adopt matching packs from the catalog, which ships with every install but stays inert. The
packs and their options: [docs/catalog.md](docs/catalog.md).

## Where everything lives

| Where | What |
|---|---|
| [docs/sdlc](docs/sdlc/README.md) | The four diagrams above, explained step by step |
| [docs/install.md](docs/install.md) | Install, update, thin mode, switching modes, and what each install writes |
| [docs/enforcement.md](docs/enforcement.md) | Enrolling every project, the machine guard, the Orca skill, profiles |
| [docs/catalog.md](docs/catalog.md) | The stack packs and their options |
| [HOOKS.md](payload/owned/backbone/HOOKS.md) | Every hook, gate, command and setting, in full; installed as `backbone/HOOKS.md` |
| [AGENTS.md](payload/owned/AGENTS.md), [8-WORKFLOW.md](payload/owned/backbone/8-WORKFLOW.md) | The rules every agent follows, the orchestration loop and the Definition of Done |
| [0-START-HERE.md](payload/owned/backbone/0-START-HERE.md) | The map of a project's `backbone/` |
| [docs/adr](docs/adr/README.md) | The harness's decisions, with their status |
| [docs/research](docs/research/README.md) | The plans, audits and research behind them |
| [Orca skill](orca/skills/agentic-harness/SKILL.md) | For coordinators that drive a harness repository in Orca by hand |
| [docs/development.md](docs/development.md) | Working on the harness itself: tests, releases, repository layout |
| [CHANGELOG.md](CHANGELOG.md) | What each release changed |
