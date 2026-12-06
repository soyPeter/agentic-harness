# ADR-003: Sandbox backends and sandbox evidence

## Status
Accepted

## Date
2026-11-07

## Context
`harness.py run` drives tasks unattended. For each task it starts a fresh agent session with `HARNESS_AGENT_CMD`
(a shell command, the prompt on stdin) in the folder the runner runs in. Unattended runs are meant for
`.devcontainer/harness-agent/`: the user opens the project in that container and starts `run` there, and the agent
skips its permission prompts (`--dangerously-skip-permissions`) because the container is the boundary.
`harness.py orca` hands each step to an Orca worker, which Orca starts on the host in the task's worktree.

The container today:

- It is a plain Docker container on the host's kernel, built `FROM node:22-bookworm`. That is a tag, so two builds of
  the same files can differ.
- `init-firewall.sh` limits outbound traffic to an allowlist (the Anthropic API, GitHub, `HARNESS_FIREWALL_ALLOW`)
  with iptables rules applied **inside the container it polices**. So the container gets
  `--cap-add=NET_ADMIN --cap-add=NET_RAW`, and the agent user may run the script as root through sudo, with its own
  `HARNESS_FIREWALL_ALLOW`.
- Checked on a real container (2026-11-07): the agent re-ran the script through sudo and the rules in force changed.
  This time the list emptied and cut GitHub off, because DNS is dropped while the script rebuilds it. Any way to root
  (a sudo or setuid flaw, a bug in the script) rewrites the rules at will.

The change receipt (`harness.py receipt`) states what the harness can prove about a task, but not where the work
ran. A run inside the container and a run on the host give the same receipt.

The research ([2026-11 landscape](../research/2026-11-agent-sdlc-landscape.md), recommendation 1 and Space 6g) ranks
this first: define a backend interface and the evidence before touching any vendor.

- Hosted sandbox vendors are consolidating faster than the harness ages:
  - Daytona archived its open-source repository on 2026-10-03, and its core has been private since June 2026.
  - Gitpod became Ona, which OpenAI is acquiring; Blaxel is joining Baseten and Koyeb Mistral; Morph is gone.
  - Northflank has an unresolved control-plane secret compromise.
- No sandbox vendor reviewed publishes a PCI-DSS attestation.
- The CI floor, `harness-verify`, checks every pull request with the base branch's verifier (ADR-001). It must keep
  depending on nothing but that engine and git: no vendor SDK, image or control plane.

Prior art: [sandcastle](https://github.com/mattpocock/sandcastle) (MIT) defines a sandbox provider as `create`
returning a handle with `exec`, file copy in and out, and `close`.

- Worktrees, branches and commit extraction stay with the orchestrator.
- Bind-mount providers (Docker, Podman, the OS sandboxes) share the worktree with the host; isolated ones (E2B,
  Daytona, Modal, Vercel) copy files across.
- A no-sandbox provider runs on the host.

## Decision
Where an unattended session runs becomes a **sandbox backend's** job, behind one interface in the engine. Every
receipt records the sandbox its judge pass ran in. The local devcontainer stays the default backend and is the only one
the CI floor may use. Vendor backends come later, each with its own decision.

### The interface
A backend provides six operations:

| Operation | Contract | The local `devcontainer` backend |
|---|---|---|
| `create(workspace)` | provides a sandbox for a task's workspace and returns a handle | a handle on the environment the runner is in: it already runs where its sessions run, so nothing is started |
| `exec(handle, command, stdin, log, timeout)` | runs a shell command in the sandbox's workspace, stdin in and output to the log; returns the exit code, or none once the timeout has stopped it | a subprocess in the workspace folder, as `run` started sessions before |
| `copy_in(handle, host_path, sandbox_path)`, `copy_out(handle, sandbox_path, host_path)` | moves a file across the boundary | a plain copy: the workspace is a bind mount, so the sandbox sees the host's files |
| `egress_policy()` | the allowlisted host names in force, or none when nothing restricts outbound traffic | the list the egress container publishes (below), else none |
| `teardown(handle)` | destroys the sandbox; runs after every session, a timed-out one included | nothing: the container is the user's and outlives the run |
| `identity()` | the sandbox evidence (below) | read from the environment |

- A backend runs sessions; it doesn't own git. Worktrees, branches, commits, pushes and pull requests stay with the
  runner, as in sandcastle.
- `HARNESS_SANDBOX_BACKEND` (user-only, default `devcontainer`) chooses the backend. v1 has only `devcontainer`. Any
  other value is a doctor error, so `run` and `orca` refuse to start: an unknown backend fails closed.
- The interface lives in the engine (`scripts/harness/lib/sandbox.py`), standard library only. An adapter talks to a
  vendor through its CLI (a subprocess) or its REST API (`urllib`), never by importing an SDK. The vendor SDKs need
  Python 3.10 or 3.11; the engine runs on 3.8.
- v1's runner calls `create`, `exec` and `teardown` for each session; the judge-stop hook calls `identity`, which reads
  `egress_policy`. `copy_in` and `copy_out` are needed once a backend doesn't share the host's files, so nothing calls
  them yet.

### The local devcontainer: the default, and the only backend the CI floor may use
- `devcontainer` runs each session where the runner runs, as `run` did before this ADR. That is inside the
  harness-agent container when the user started `run` there, and on the host otherwise. It starts and destroys
  nothing.
- The CI floor never selects a backend. `verify`, which `harness-verify` runs, doesn't read `HARNESS_SANDBOX_BACKEND`,
  selects no backend and starts no agent session. A backend added later is for `run`; `harness-verify` keeps needing
  only the base branch's engine and git.
- `orca`: Orca starts the workers itself, on the host in each task's worktree, and v1 keeps that. The backend check
  applies (an unknown backend stops `orca`), and an orca task's evidence is recorded at its judge pass, like any
  other task's. Running Orca's workers inside a backend's sandbox is a follow-up.

### Sandbox evidence
| Field | Meaning | Inside the harness-agent container | Anywhere else |
|---|---|---|---|
| `backend` | the backend that ran the session | `devcontainer` | `devcontainer` |
| `isolation_class` | the boundary between the agent and the host: `none` < `container` < `userspace-kernel` (gVisor) < `microVM` (Firecracker, Cloud Hypervisor, Kata) < `dedicated-VM` | `container`, once the process shows the container's restrictions (below) | `none` |
| `base_image_digest` | the digest of the base image the Dockerfile builds from; `unpinned` when that base is named by a tag. It does not cover the packages or the agent CLI installed on top | the base's digest, as baked into the image's environment | `none` |
| `allowlist_hash` | `sha256:` over the allowlisted host names, lower-cased, deduplicated, sorted, one per line | of `/run/harness-egress/allowlist`, the list the egress container publishes | `none` |
| `region` | where the sandbox runs: a hosted backend's region or jurisdiction | `local` | `local` |
| `control_plane` | who creates and holds the sandbox | `local` (the machine's container engine) | `none` |
| `credential_mode` | how the agent's credentials reach it: `host`, `env`, `login`, later `brokered` | `env` with `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` set, else `login` (the login stored in the container) | `host` |

- **Where it is recorded.** The judge-stop hook records the evidence with every judge verdict, as `sandbox` in
  `backbone/.verdicts/<task>.judge.json`. It is taken from the environment the hook runs in, which is where the judge's
  evidence was produced, the harness's own test run included. It is committed with the verdicts, so CI, reviewers and
  other clones see it. Recording it when the receipt is printed instead would describe the machine printing it.
- **Where it is shown.** `receipt` shows the evidence of the judge pass it relies on: a SANDBOX section in the text and
  `sandbox` in `--json`. A judge pass recorded before this ADR shows `null` (text: "not recorded"). The pull requests
  `run --worktree --pr` and `orca` open carry it inside the receipt, and so does `linear receipt`.
- **The local backend vouches only for what it can see.** `HARNESS_SANDBOX_IMAGE` is baked into the harness-agent
  image, but a host can export it, and `docker run --cap-add NET_ADMIN` or `--privileged` gives a container the same
  variable. So the backend reports `container` only when the process itself shows the container's restrictions: Linux,
  a container marker (`/.dockerenv` or `/run/.containerenv`), `NoNewPrivs` set in `/proc/self/status`, no NET_ADMIN,
  NET_RAW or SYS_ADMIN in its effective or its bounding set (`CapEff` and `CapBnd`: a non-root process's effective set
  is empty even when `--cap-add` gave it a capability, so the bounding set is what shows it), and the egress
  container's allowlist readable at `/run/harness-egress/allowlist` with `HARNESS_EGRESS_ALLOWLIST` naming that path.
  Anything else reports `none`, with `isolation_reason` saying which check failed, other containers included. It
  understates rather than overstates. These are checks on what the process shows, not proof of how the container was
  started: a container with the same restrictions and the same published list passes them.
- The evidence also carries `isolation_reason`, beside the fields above: why the class is what it is.
- `allowlist_hash` identifies the policy as published, not the addresses the names resolved to, and not the GitHub
  address ranges `init-firewall.sh` adds from `api.github.com/meta`, which change. Anyone can recompute it from the
  list. A receipt says so.
- A container with no published allowlist is flagged in the receipt ("container without an allowlist"): its outbound
  traffic isn't limited by the egress container, whatever its class.
- The evidence names how credentials arrive, never a credential.
- It is a record, not a gate: v1 refuses nothing because of it.

### The image is pinned by digest
- The Dockerfile names its base once, `ARG HARNESS_SANDBOX_IMAGE=node:22-bookworm@sha256:7702d8aa…` (the multi-arch
  index of 2026-11-05), builds `FROM ${HARNESS_SANDBOX_IMAGE}`, and bakes the same value into the image's environment.
  The evidence names the base the image was really built from: a build-arg override shows up as given, and one
  without a digest is `unpinned`.
- The digest covers the base. The packages and the agent CLI the Dockerfile installs on top aren't pinned by it. The
  evidence field is `base_image_digest`; a receipt recorded before the rename says `image_digest`, which it reads as the
  same thing.
- Moving the base is a reviewed change to one line.

### Egress is enforced outside the agent's container
`devcontainer.json` names a Compose file with two services, both built from the same image:

- `egress` runs as root with NET_ADMIN and NET_RAW.
  - It runs `init-firewall.sh` in the network namespace it owns, with the same allowlist as before. Outbound IPv6,
    which nothing allowed, is now dropped instead of left open.
  - It writes the host list to a volume, then waits.
  - Its health check passes once the OUTPUT policy is DROP and the list is written.
- `agent` joins that namespace (`network_mode: service:egress`), so its traffic meets the same rules.
  - It drops NET_ADMIN and NET_RAW, runs with `no-new-privileges`, and has no sudo.
  - It mounts the published list read-only at `/run/harness-egress/allowlist`, the one path the evidence reads
    (`HARNESS_EGRESS_ALLOWLIST` names it).
  - It starts only once `egress` is healthy.

The agent can't reach the rules: it has no capability to change them and no sudo, and the egress container's
processes and files are in namespaces it doesn't share. If `egress` stops, the shared namespace loses its network
interface and the agent loses its network, so it fails closed. `HARNESS_FIREWALL_ALLOW` moves from `devcontainer.json`
to the `egress` service in the Compose file.

An installed sandbox from before the Compose file has the single-container shape, and that shape must not pass
silently:

- Inside the harness-agent image (`HARNESS_SANDBOX_IMAGE` set), an egress allowlist that isn't published at
  `/run/harness-egress/allowlist` is a doctor error, so `run` and `orca` refuse to start.
- `doctor` warns when `devcontainer.json` names no `dockerComposeFile`, or can't be parsed (it is read as JSONC).
  `update` warns when it keeps a locally edited `devcontainer.json` that conflicts with the new one, and says what to
  merge from the `.harness-new` file.

Still open after v1:

- DNS (port 53) is allowed to any resolver, so data can leave in DNS queries.
- Names resolve once, at start.
- TLS isn't inspected, and the allowlist is per host, not per path.
- The agent's API credential is in its environment.
- The container shares the host's kernel.

### Vendor backends: later candidates, not v1
| Candidate | Why it is a candidate | Risks the research found |
|---|---|---|
| **E2B** | Apache-2.0 Firecracker stack; BYOC in your VPC or Embed on one node; control-plane egress with a fail-closed proxy; secrets resolved at egress; memory fork for `orca` fan-out | Enterprise and BYOC are quote-only with a one-year commitment; BYOC still sends aggregate metrics to E2B; private cloud isn't GA; fast SDK churn (Python 3.11 or later), so CLI or REST only; SOC 2 Type II but no PCI-DSS attestation |
| **Freestyle** | control-plane firewall, allow-only, with the action required rather than defaulted; hibernate with memory; branching | pricing, company and licence unverified; its docs carry instructions addressed to evaluating agents; no PCI-DSS attestation found |
| **Coder** | fully self-hosted control plane; Terraform workspaces; reuses `devcontainer.json`; Agent Firewall audit log | AGPL core with the enterprise features behind a licence key; real ops burden; Docker-in-Docker weakens the boundary; its nsjail mode needs `CAP_NET_ADMIN` and landjail has a documented bypass; full-internet egress by default; no PCI-DSS attestation found |
| Daytona | not a candidate to self-host | open-source repository archived 2026-10-03, core private since June 2026, the frozen AGPL v0.190.0 unpatched; its control plane stays SaaS even with BYOC; its egress proxy terminates TLS with a vendor CA. At most a SaaS opt-in for non-regulated profiles |

- None of them publishes a PCI-DSS attestation. For regulated work the control stays keeping cardholder data out of
  the sandbox (allowlist, scoped credentials, human merge) and making that exclusion auditable, which this evidence
  starts.
- Each adapter gets its own ADR and must pass the research's egress parity checks before it can be selected:
  - outbound to a host off the list fails on every protocol;
  - DNS doesn't leak to an unlisted resolver;
  - TLS to a listed host works;
  - no host credential is in the guest;
  - nothing but the workspace is mounted;
  - teardown is guaranteed after a budget, a timeout or a stall.
- A backend with snapshots or forks must keep the egress policy with them, or re-assert it on resume and fail closed
  if it can't.

### v1 (this change)
1. `sandbox.py` with the interface and the `devcontainer` backend, and `HARNESS_SANDBOX_BACKEND` with its doctor check.
2. `run` starts its sessions through the backend, with no change in behaviour.
3. The judge-stop hook records the evidence; `receipt` shows it in text and `--json`.
4. The image's base pinned by digest, and the reference baked into the image.
5. The egress allowlist enforced from a separate container; the agent's container without NET_ADMIN or NET_RAW.
6. `tests/test-sandbox-evidence.py` in the self-test, and `tests/test-sandbox-egress.py` against a real container
   (with `HARNESS_E2E=1`).
7. Not in CI yet. A Linux job for `tests/test-sandbox-egress.py` with `HARNESS_E2E=1` would be the only job that runs
   the container path, and the test skips without docker or the devcontainer CLI, so a job would need guard steps. It
   isn't added because the test doesn't build reliably here. On Docker Desktop 29.8.2 (buildx v0.37.2), devcontainer CLI
   0.88.0 passed all 11 tests in one full run; the next full run stopped the `Tamper` class, and `Tamper` alone failed
   in two of two runs. 0.90.0 stopped the `Allowlist` and `Tamper` classes. Each failure is buildx's "additional
   privileges requested: pass --allow=fs.read=…" error for the Dockerfile the CLI writes under the temp folder. That is
   buildx's check for files a bake reads outside its context, so it isn't switched off here:
   `BUILDX_BAKE_ENTITLEMENTS_FS=0` made the failing class pass, but the buildx material found disagrees on what it does.
   To settle it, run the test in a Linux job with the same CLI and buildx, and add the job, with its guard steps, once
   it passes there.

## Alternatives considered
- **A vendor adapter first (E2B or Daytona):** gives microVM isolation soon, but without the local fallback and the
  evidence, each vendor's exit or breach becomes the harness's problem, and the CI floor risks depending on one.
- **Keep the container as it is and record nothing:** no work, but a receipt can't tell a sandboxed run from a host
  run, and the firewall stays inside the container it polices.
- **An HTTP(S) proxy as the egress point** (the agent on an internal network, `HTTPS_PROXY` set): it would close DNS
  and log every host. But it only works for tools that honour the proxy variables. Java's tools (Gradle, Maven) and
  Node's built-in `fetch` don't, so builds would break. The two-container design keeps today's transparent rules.
- **eBPF egress enforced from the host** (as Containarium does): audit-logged denials and no capability in the guest at
  all. But it needs a privileged agent on a Linux host kernel, which Docker Desktop and OrbStack on macOS don't give
  the developer.
- **Record the evidence when the receipt is printed:** simpler, but a receipt printed on the host for a task run in the
  container would describe the host.
- **Record it in the event log (`.git/harness/events.jsonl`):** that log isn't committed, so CI and other clones would
  never see it.
- **Treat any container as `container`** (`/.dockerenv`): it would vouch for containers whose egress and credentials
  the harness knows nothing about.

## Consequences
- **Easier**:
  - A receipt says where its judge pass ran, and a run that wasn't isolated shows it (`isolation_class: none`).
  - A vendor backend plugs in behind one interface without touching the runner's git handling, and the default
    and the CI floor don't depend on it.
  - A root escalation inside the agent's container no longer opens its network: the capability isn't in the container
    at all.
  - Two builds of the sandbox start from the same base.
- **Harder**:
  - The sandbox is two containers and a Compose file. A project that edited `devcontainer.json`, for example to set
    `HARNESS_FIREWALL_ALLOW`, gets the new version as `devcontainer.json.harness-new` and moves its edits into the
    Compose file. Until it does, `doctor` warns, and inside the image `run` and `orca` refuse to start.
  - An image built before this ADR has no `HARNESS_SANDBOX_IMAGE`, so its judge passes record `isolation_class: none`
    until it is rebuilt. A sandbox whose agent still holds NET_ADMIN, or runs without `no-new-privileges`, records
    `none` too, with the reason.
  - Moving the base means updating the digest by hand.
- **Unchanged**:
  - `run` starts sessions where it runs, with the same command, budgets, retries and logs.
  - `orca` starts its workers through Orca.
  - `verify` and `harness-verify` don't involve any backend.
  - Thin installs still come without the sandbox, so their judge passes record `none`. Follow-up 9 (below) has
    since given them the sandbox.
- **Follow-up work**, each as its own change:
  1. DNS: resolve only allowlisted names from the egress container, and drop port 53 everywhere else.
  2. Credentials brokered at egress, so the agent's API key stays outside its container (`credential_mode: brokered`).
  3. Pin the whole built image (publish it and pin its digest), not just its base.
  4. Gate on the evidence: for example `schema`-class work needs at least `container`, checked from the recorded
     evidence (ADR-002's ladder).
  5. `run` on the host starting the sandbox itself, instead of the user starting `run` inside it.
  6. Orca's workers inside a backend's sandbox.
  7. A first isolated backend, behind its own ADR, passing the egress parity checks.
  8. Egress denials logged and cited by the receipt.
  9. The sandbox for thin installs.

## Follow-up status
Follow-ups 1, 4, 5, 8 and 9 were merged into main in PR #89 on 22 Nov 2026 and released in 0.31.0; the date after
each one is when it was built.

- **1. DNS: done (2026-11-11).** `egress.py` answers DNS on `127.0.0.1:53` in the shared network namespace and
  resolves a name, over UDP or TCP, only when it is on the published allowlist (exactly, in any case), through the
  `egress` container's own resolver; any other name gets NXDOMAIN without leaving and is logged as a denial.
  `init-firewall.sh` redirects every DNS query from a process other than root to it (a `nat` rule), drops port 53 to
  anywhere else, and drops traffic to Docker's resolver (`127.0.0.11`, on any port) from anyone but root; the agent's
  container has no root. After review, a name with a label no host name has (a dot inside it, a space, a control
  byte) gets FORMERR, and the query for a listed name is rebuilt from the name alone (lower case, a fresh id, no other
  section), so an EDNS option or the id the agent chose doesn't leave. Still open: names resolve to addresses once, at
  start; TLS and paths aren't inspected, so DNS over HTTPS to an allowlisted host that offers it, or domain fronting
  through an allowlisted CDN, would still carry data out.
- **2. Credentials brokered at egress: deferred (2026-11-11).** Keeping the API credential out of the agent's
  container needs a broker in the `egress` container that adds it to the agent's requests: either TLS interception
  with a CA the agent's container trusts, or an Anthropic API relay the agent reaches through `ANTHROPIC_BASE_URL`, and
  the same for git's GitHub token. Either one changes what the agent's container trusts and what the `egress`
  container can read, and whether a subscription token may be relayed that way is unverified. That is a decision of
  its own, to take with its threat model before any code; `credential_mode: brokered` stays reserved for it.
- **3. Pin the whole built image: deferred (2026-11-11).** Pinning the built image, not just its base, means
  publishing it to a registry the harness controls, from a reviewed workflow that signs it, and having
  `docker-compose.yml` name it by digest; a project that adds its toolchain then needs an image of its own published
  the same way. There is no registry for this yet, and none of it can be built or checked locally, so it waits for that
  registry and its own change. Until then `base_image_digest` covers the base only, as the evidence says.
- **4. Gate on the evidence: done (2026-11-11).** `HARNESS_SANDBOX_REQUIRE` (user-only) names the isolation class
  each Change-Class needs, as `<class>=<isolation class>` pairs. Its default, `auto`, is `schema=container` in
  autonomous mode and nothing in supervised mode: a review found that requiring it everywhere refused schema work in
  ordinary supervised use on the host, judged passes already recorded there and Orca's workers. A pair holds for its class
  and every class above it on ADR-002's ladder. A task of such a class starts only in a session whose own sandbox has
  that class (`start`, an edit of `3-TASKS.md`), and finishes only when its latest judge pass recorded one (`finish`, an
  edit, and `verify`, so the pre-commit hook and CI check the recorded evidence, never their own sandbox). It fails
  closed: a judge pass recorded before the evidence, an unknown isolation class or backend, and a setting that can't be
  read all refuse, and the last is a doctor error. While such a task is `[WIP]`, a session without the sandbox it
  needs may read but not write or run anything (write and exec tool calls, and tools without a contract, are
  refused), so its code isn't written outside the sandbox and then judged inside it. `run` skips such a task before
  starting a session for it, and the receipt says what the class requires and whether the judge pass met it. The evidence stays a record of the sandbox;
  the gate is what refuses.
- **5. `run` on the host starting the sandbox: done (2026-11-11).** With `HARNESS_SANDBOX_START=on` (user-only,
  default `off`), the `devcontainer` backend's `create` brings `.devcontainer/harness-agent/` up with the devcontainer
  CLI when the runner isn't already in it, has the harness inside run `doctor` and refuses every session when either
  fails. `exec` runs each session in the agent's container with the agent command the sandbox defines and the harness
  settings the user's environment sets, and enforces the session's timeout inside the container. `teardown` removes the
  containers the backend started after every session. `doctor` errors without
  the devcontainer CLI, `docker` or the sandbox files, so `run` refuses; `run --worktree` is refused in this mode,
  because a worktree's git metadata lies outside what the sandbox mounts. The default stays `off`: turning it on needs
  Docker and the devcontainer CLI on every machine that runs `run`. The Compose project is named after the sandbox's
  folder, so one project's sandbox runs per machine at a time.
  A review found that an agent in the sandbox could edit the definition `devcontainer up` reads on the host (an
  `initializeCommand` runs there) and have the next session's `up` run it. So before every `up` the backend checks
  the definition's folder against a digest this machine trusts: the running engine's own copy when the engine lives
  outside the project (thin mode), or one the user approved with `harness.py sandbox-approve`, kept in
  `~/.agentic-harness/sandbox-approvals.json`, which no sandbox mounts. The lock isn't the anchor, because it lives in
  the workspace the agent can write. After `up`, the host's own code checks that a process in the agent's container is
  isolated. Agents can't write the definition, the approvals or the private runs, delete, move or replace a folder
  that holds them (wherever the project is), or run `sandbox-approve`. Like every shell check, the hooks read the
  command, not a script it runs.
  A second review found a window between the check and `devcontainer up` reading the files, which an agent's process
  left in a sandbox that was already up could use to swap them. So `run` refuses to start while the project's sandbox
  is up, stops (later: removes) it after every session, and brings up a private copy of the definition, checked after it was copied,
  from `~/.agentic-harness/sandbox-runs/` (a generated Compose file mounts the workspace by its absolute path). The
  isolation check runs in Python's isolated mode, so no module in the workspace stands in for the standard library,
  and a definition file that can't be read counts as a changed one.
  A third review found that moving the Compose file into the private copy made its relative mounts resolve from there:
  an approved definition whose `workspaceFolder` isn't the template's mounted `~/.agentic-harness/sandbox-runs` into
  the agent's container, so one project's agent could rewrite another's copy between its check and its `up`. Each run
  now has a private folder of its own (`mkdtemp`, removed after the session), and `docker compose config` resolves the
  Compose files from the workspace and from the copy before `up`: a bind whose source differs between the two is
  relative, and only the workspace mount the generated file replaces may be one; no bind may hold or lie in
  `~/.agentic-harness`. Symlinks in the definition are refused, the Compose project is named by the harness (a `.env`
  in the workspace can't choose it), and the containers are removed after every session and recreated by the next
  `up`, so nothing an agent changes inside them persists; the isolation probe runs with `/usr/bin/python3` under
  `env -i`.
  A fourth review found that the shared Claude Code login volume let an agent leave a `~/.claude/settings.json`
  (`disableAllHooks`, an `env` with `PYTHONPATH`) that later sessions, in every project, would read. In the sandbox the
  image now ships root-owned managed settings (`/etc/claude-code/managed-settings.json`, `disableAllHooks: false`),
  which outrank user and project settings, and `run` replaces every named volume the agent's container writes to with
  a tmpfs for the session, so nothing written under `~/.claude` outlives it; Claude Code's credentials then come from
  the environment (`CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`), and `run` refuses without one. The engine side
  (refusing agent writes to user-level agent configuration, doctor and session-start errors for `disableAllHooks`,
  user hooks and `env`, and hooks run with `python3 -I`) is another change, made on main; until it lands, an agent can
  still change `~/.claude` during its own session, and a sandbox opened in an editor still uses the shared login
  volume. `run` also refuses a definition that reaches past its folder or the sandbox (`initializeCommand`, `mounts`,
  `runArgs` and the like in `devcontainer.json`; `extends`, `include`, `env_file`, an outside build context,
  `volumes_from`, privileges, host namespaces, extra capabilities, the docker socket and bind-device volumes in the
  Compose file), and explains docker buildx's file entitlement failure when `devcontainer up` hits it.
  A fifth review showed that refusing unsafe content by name keeps leaking (a key on one line, an escaped key, a socket
  directory, `container:` namespaces, a seccomp profile, a feature, a port), so the final rule is an allowlist.
  `container` now means the shipped definition with only these differences: the values of `HARNESS_FIREWALL_ALLOW` and
  `HARNESS_AGENT_CMD` in the Compose file, the base image line of the Dockerfile and a `workspaceFolder` under
  `/workspace`, compared, in thin mode, with the release's copy the engine keeps outside the project (a full install has
  none, so its definitions are always custom). Anything else is a new isolation class, `custom`, ranked between `none`
  and `container`: run brings it up only once the user approved it, mounts a read-only marker saying so into the agent's
  container, and its judge passes record `custom`, which the default gate refuses for schema work. Refused even when
  approved: symlinks, references to files outside the definition (`extends`, `include`, `env_file`, `secrets`,
  `configs`, an outside build context; JSON Compose files are checked parsed, so escaped keys count),
  `devcontainer.json` keys that act on the host (`initializeCommand`, `mounts`, `runArgs` and the like), relative
  binds the private copy can't reproduce and binds of `~/.agentic-harness`.
  A sixth review found that the comparison split lines with Python's `splitlines()`, which also breaks at `\f`, `\r`,
  `\x1c` and the like, while Docker breaks a Dockerfile only at `\n`: a form feed in place of the newline before
  `COPY managed-settings.json` folded that instruction into the comment above it, and the definition still counted as
  shipped while its image had no managed settings. The comparison is now of bytes, split on `\n` only, with every byte
  of every other line compared; it is still a text comparison, not one of the resolved configuration (`docker compose
  config` needs Docker, and `sandbox-approve` and `doctor` classify the definition without it), so anything Docker,
  Compose or the devcontainer CLI would read differently from the shipped bytes is `custom`. The allowed values are now
  patterns of printable ASCII: a double-quoted host list for `HARNESS_FIREWALL_ALLOW`, another tag or digest of the
  shipped image's repository (not another registry or name), and a `workspaceFolder` under `/workspace` with no `.`
  or `..` segment; resource limits (`cpus`, `mem_limit`, `memswap_limit`, `pids_limit`), which only lower what a
  container may use, may be added on the lines right after a service's `build: .`. `HARNESS_AGENT_CMD` is no longer
  allowed: it decides what runs in the container, the harness's hooks included. A property check changes one byte of
  a shipped file anywhere outside the allowed values and expects `custom`. A container with the agent's restrictions
  but no marker from `run` (an editor's, say) used to record `container`; it now records `custom`, since nothing says
  which definition it came from, and `run` and `doctor` inside any container no longer try to start a sandbox.
  Limits: in a full install, `run` on the host executes the workspace's own `scripts/harness/`, which an agent in the
  sandbox can write too, so the approval protects thin installs, whose engine lives outside the project; use thin mode
  with `HARNESS_SANDBOX_START=on`. Other spellings of `harness.py sandbox-approve` in an agent's shell command (a
  split path, `xargs`, `runpy`) are the class PR #90 refuses for every user-only command through its `USER_COMMANDS`
  list. PR #90 merged first, and the merge of main into this branch added `sandbox-approve` to `USER_COMMANDS`, so
  every spelling it refuses is refused for `sandbox-approve` too. One spelling it didn't refuse then, for any
  user-only command: `timeout`, `stdbuf` or `caffeinate` before an interpreter given the engine's path in a variable
  (`timeout 5 python3 $H sandbox-approve`). PR #96 added generic wrapper unwrapping to the shell checks on main; this
  change depended on it rather than adding a second unwrapping, and its test of those spellings, skipped until #96
  landed, now runs.
  A review of v0.31.0 (2026-11-23) found that narrowing the records check let some copies reach the approvals in a
  full install, and that a project kept inside `~/.agentic-harness` skipped the machine-settings check. The records
  now have a check of their own for whole operations, which doesn't depend on where the project is.
- **6. Orca's workers inside a backend's sandbox: deferred (2026-11-11).** Orca starts each worker itself, on the host,
  in the task's worktree. Running workers in the sandbox needs Orca to launch them through the sandbox (a launch command
  per agent that goes through `devcontainer exec`) and worktrees whose git metadata the sandbox can see: a worktree's
  `.git` points into the main checkout, outside the folder the sandbox mounts, which is also why `run --worktree` is
  refused with `HARNESS_SANDBOX_START=on`. That needs a design for mounting the repository's git metadata, and checking
  it needs a live Orca run, which this change doesn't start. Until then a worker can't start work whose class needs a
  container (follow-up 4): the start gate refuses it on the host and says why.
- **7. A first isolated backend: deferred (2026-11-11).** As decided above, each vendor backend gets its own ADR and must
  pass the egress parity checks before it can be selected. That needs a choice among the candidates, an account, and
  the vendor's sandbox to run the parity checks against, none of which a local change has. The interface it plugs into
  is in place: `create` may now raise `SandboxError`, and `exec` passes the harness settings in, as the host-started
  devcontainer does.
- **8. Egress denials logged and cited by the receipt: done (2026-11-11).** `init-firewall.sh` sends every packet
  its rules drop to NFLOG group 7 first (rate-limited to 50 a second; the rest are still dropped). `egress.py`, the
  `egress` container's main process, reads the group over netlink (standard library only) and appends one JSON line per
  packet to `/run/harness-egress/denials.jsonl` (target address, port and protocol, and the sending uid), on the volume
  the agent mounts read-only; its health check waits for the log, and if it stops the agent loses its network. Each
  judge pass in a container records `egress_denials`: since when the log runs, how many packets were denied, the ten
  targets denied most and the log's sha256. The receipt cites them, or says "not logged" for an `egress` container
  from before the log. The log restarts with the `egress` container, so it covers the container's lifetime, not one
  task. A review found that a name the agent asked for could carry line breaks into the receipt, and so into a pull
  request; a target now shows only the characters of a host name, address and port (`?` for any other, at most 255),
  both in the recorded summary and in the receipt.
- **9. The sandbox for thin installs: done (2026-11-11).** `init --thin`, `pin` and `update.sh --to-thin` install
  `.devcontainer/harness-agent/` from the pinned release; `pin` and `--to-thin` update the files nobody edited and keep
  an edited one with the release's copy beside it (`<file>.harness-new`), by the hashes the lock records under `kept`,
  as `update.sh` does. When the container starts, `thin-engine.py` fetches the pinned release into the launcher's engine
  cache, refuses it unless it is the pinned commit with no local changes, and links it into the folder
  `CLAUDE_CODE_PLUGIN_DIRS` names, so every Claude Code session in the sandbox loads the pinned plugin and its hooks,
  and judge passes record the same evidence as a full install's. Inside the image, `doctor` reports an error, so `run`
  and `orca` refuse to start, unless the sessions would load exactly the pinned plugin. Codex and OpenCode sessions in
  a thin project's sandbox get no plugin from this; the image runs Claude Code.

## Amendment (2026-12-05): an external sandbox command backend

Status of this amendment: Accepted (2026-12-05, accepted 2026-12-06 by the user). The ADR's own Status above is unchanged.

**Context.** The agents VM is one GCP VM with rootful Docker, and it puts no user in the `docker` group. So the runner
can't call `docker` or the devcontainer CLI, which talk to the Docker socket directly. It reaches Docker only through a
root-owned wrapper allowed by sudo. The wrapper builds from a root-owned, pinned copy of the sandbox definition, never
the workspace's, which agents can write. Before `up` it checks the resolved Compose configuration:
- only the egress service has NET_ADMIN or NET_RAW;
- nothing is privileged;
- there is no host network or host PID namespace;
- the only bind mount is the task workspace.

**Decision.**
- **The backend.** A second backend, `external`, runs the program named by `HARNESS_SANDBOX_CMD`. It is selected by
  `HARNESS_SANDBOX_BACKEND=external` with `HARNESS_SANDBOX_START=on`. `HARNESS_SANDBOX_CMD` is user-only: one absolute
  path outside the workspace, run as an argument list, never through a shell.
- **The verbs.** Five per session: `ps <repo>`, `up <repo> <task-workspace>`, `exec <repo> <handle> -- <command...>`,
  `logs <repo> <handle>` and `down <repo> <handle>`. `backbone/HOOKS.md` (Runner) has the protocol and the report's
  schema.
- **The report.** `up` prints one JSON object: `isolation_class`, `base_image_digest`, `allowlist_hash`, `backend`,
  `backend_version` and `handle`. The harness refuses an `up` whose report is missing or malformed, and one that
  reports `none`. A class it doesn't know counts as `custom`.
- **Trust.** The harness trusts the report: the wrapper is part of the trusted base, installed root-owned. The harness
  checks the report's shape, not the sandbox. The report reaches each session as `HARNESS_SANDBOX_EVIDENCE`. The
  judge-stop hook records it there (`backend` `external`, `control_plane` `external`, and the wrapper's backend,
  version and handle), and the sandbox gate reads it there, so `HARNESS_SANDBOX_REQUIRE` works unchanged.
- **Secrets.** No credential or setting value goes on the wrapper's argv. `exec` gets them in its environment, and
  `HARNESS_SANDBOX_ENV` names the variables the wrapper forwards into the agent's container.
- **The default.** `devcontainer` stays the default, unchanged.

**Alternatives considered.**
- **The devcontainer CLI run through sudo, under the existing backend.** The CLI talks to the socket and builds
  whatever definition it is pointed at, so anyone who may sudo it gets root from one `privileged: true`.
- **Keep the host-side isolation probe for this backend.** The probe checks a Docker container's restrictions, while a
  wrapper may isolate another way (gVisor, a microVM). So the wrapper vouches instead.
- **A root-owned evidence file the wrapper mounts into the container**, like the definition marker. It would resist a
  spoofed environment better. But it duplicates what `up` reports and asks more of every wrapper, while the environment
  is already where every user-only setting is trusted.

**Consequences.**
- Receipts can show `backend: external`. What they say about isolation is the wrapper's claim, and they say so.
- `harness.conf` lives in the workspace, so on a shared machine the three settings belong in the runner's environment,
  which overrides the file.
- Follow-up: the `devcontainer` backend still passes Claude Code's credentials to `docker exec` as arguments, through
  the devcontainer CLI's remote environment, where `ps` shows them.
