# Proposed plan: give the harness a least-privilege Linear identity

- **Status:** Proposed. Nothing is implemented and no Linear setting is changed by this plan.
- **Date:** 2026-12-10 (Europe/Madrid).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-12-linear-agent-identity-plan.md`. No ADR yet. If the plan is accepted, the decision goes in the next free ADR number, with a row in `docs/adr/README.md`.
- **Decision authority (proposed role, unassigned):** repository maintainer. Any Linear admin step belongs to a Linear workspace admin; Pedro is not admin on the Triple workspaces.
- **Related:** [ADR-008](../adr/ADR-008-harness-inside-agent-factory.md) (identity and the required factory permissions), `docs/sdlc/README.md` (identity and merge), `payload/owned/scripts/harness/lib/linear.py`.

## Why now

Linear's launch on 9 Dec 2026 added team-scoped MCP access (3 Dec) and documents an agent platform with its own agent users. The KB note `del-Linear-New-Orbit-Launch-2026-12` has the sources. Those pages show a way to close an identity gap that ADR-008 already names.

## Evidence

### What the harness does today (code read at `origin/main` `705a678`, not executed)

- `linear.py` sends one personal API key (`LINEAR_API_KEY`) as the `Authorization` header. It runs three operations: `issue` (read), `commentCreate` and `issueUpdate` with a `stateId` (`post_comment`, `move_issue`).
- `target_state()` refuses states of type `completed` or `canceled`, so the harness never closes a ticket. Issue text is treated as untrusted.
- ADR-008 says the factory uses Andrei's Linear login or key and acts as him, and that dedicated identities remain a next action. The same ADR lists the permissions a dedicated factory identity needs in Linear: "read issues and comment".
- `docs/sdlc/README.md` repeats it: the factory uses Andrei's credentials, and the integration requires a separate identity.

### The mismatch inside the repo

`move_issue` writes an issue state. A "read and comment" identity cannot do that. So the permission ADR-008 asks for and the code path in `linear.py` disagree. Either the state move is dropped, or the identity needs more than "read and comment". The repo does not say which.

### What Linear documents (read 10 Dec 2026, not tried)

- **API keys** (`linear.app/docs/api-and-webhooks`): a personal key can be limited to Read, Write, Admin, "Create and update issues" or "Create comments", and can be limited to chosen teams. Admins can decide whether members may create keys.
- **Agent platform** (`linear.app/docs/agents-in-linear`): an admin installs an agent and picks the teams it can reach. Agents are not billable seats. They can be assigned issues and mentioned. They cannot sign in or use admin functions. Their activity shows on an agent user page and can be filtered by delegate.
- **MCP** (`linear.app/changelog`, 3 Dec 2026): a connection can be limited to chosen teams, for reads and writes.
- I did not read Linear's developer docs for the agent API, so scopes, token lifetime and webhook behaviour for agent users are unverified.

## Options

| | What changes | Needs | Result |
|---|---|---|---|
| A | Replace the personal key with a key limited to the Triple teams and to "Create comments", or to Write if the state move stays | A Linear member who can create keys; Linear's key list shows the scope | Smaller blast radius. Comments still appear as the key's owner |
| B | Install the harness as a Linear agent user | A Linear admin, plus a read of the developer docs for the agent API | Own identity in the activity log. Most work |
| C | Keep the current key | Nothing | The gap in ADR-008 stays open |

## Work packages

- **WP0, facts (read only).** Open the key settings and record: whose key it is, its scopes, its team limits. Decide whether `linear receipt` needs the state move. No code change. Done when the answer is written in this plan.
- **WP1, decide.** Pick A, B or C. If A, choose between "Create comments" only (drop `move_issue`) and Write with team limits.
- **WP2, if A.** Document the key scope in `docs/install.md` and add a test in `tests/test-intake.py` that a permission refusal from Linear ends in a clear `LinearError` and no second write (see the lost-reply findings in `2026-11-runtime-gap-audit.md`).
- **WP3, if B.** Read the developer docs, write the ADR, and test in the personal Linear workspace first.

## Risks

- Option A may break `linear receipt` state moves silently if the scope is too narrow. WP2's test covers it.
- Linear's agent features are new, and Autopilot has no docs yet. This plan uses only the pages listed above.

## Decision needed

Whether to run WP0. It is read only and takes minutes, but someone with access to the key settings has to do it.

## Addendum 2026-12-11: Uber Vibe as a reference design

- **Status:** Proposed, evidence only. Updated 11 Dec 2026: Pedro decided that the requester field is part of option A. It still changes no code and is not permission to change code.
- **Source:** Uber Engineering, "From Prompt to Solution: The Platform Behind 30,000 AI-Built Apps at Uber" (https://www.uber.com/us/en/blog/ai-vibe-coding/, 10 Dec 2026, read in full on 2026-12-11). KB note: `60-AI/Research/ai-Uber-Vibe-Internal-App-Platform-MCP-Gateway-2026-12.md` (branch `soyPeter/uber-vibe-platform-note-2026-12-11`). Uber's figures are self-reported. It published no code.

### What Uber does

- An app holds no credential for company data. Each call goes through the MCP Gateway as the person using the app, and the service applies that person's permissions. A call with no verified person is refused.
- Uber's own agents get the asker's permissions. The support bot is refused every admin action.
- An agent cannot delete or transfer an app. The tool only records a request. The person confirms in a direct message within 30 minutes, or nothing happens.

### What the harness already does (code read at `c07f239`, not executed)

- **Unverified requests are refused.** `intake` and `linear import` take a `sender_verdict`. An `untrusted` request is recorded and escalated, and a person approves the spec before anything builds (`harness.py`, the untrusted-sender check near line 4079 and the intake handlers near lines 13470 and 13723).
- **No closing of tickets.** `target_state()` in `linear.py` refuses completed and canceled states. The receipt comment says only a human merges and closes.
- **Destructive commands are blocked, not confirmed.** `guardrails.core.conf` blocks `git reset --hard`, force push, `--no-verify`, `DROP` and `TRUNCATE`. The user can still run them.
- **Outward writes are journaled.** `journaled_write` and the `outward` events record Linear comments and state moves, pushes, PRs and issue creation.

### The difference and the one small gap

- **Difference.** The harness holds one standing personal key. Uber holds none. This is the gap the plan's options A, B and C already address, so the Uber post only supports the direction of B (own identity) or A (smaller key).
- **Gap with evidence.** The `outward` events for `linear-comment`, `linear-state`, `push`, `pr-create` and `issue-create` log the task and `via`, not who asked (field list near line 10085 of `harness.py`). The requester is in the task's `## Source` section, so it can be joined by task id. Under option A the comment author in Linear is the key owner, and the comment body names only the task. Someone reading Linear alone cannot see who asked.
- **Decided part of option A (Pedro, 11 Dec 2026):** if option A is chosen, WP2 also puts the requester (sender and door, from the `## Source` section) in the receipt comment body, and adds it to the `outward` field list. Test that a task with no `## Source` section still posts, with the requester shown as unknown.

### Not adopted

- A recorded-request-then-confirm step for Linear state moves. The harness already refuses closing states, so a confirm would add a human step to an action that cannot do the harmful thing. Revisit only if the factory gets rights to close tickets. ADR-008 describes the factory's merge rights as living outside this repository.
- Per-person passthrough. The harness runs for one maintainer, and Linear does not offer per-person delegation to a key. It would also need Uber-style services that enforce access per person.

### Evidence limits

One company, internal tools only, no failure or incident data. I did not check how Linear agent users handle attribution, which WP3 covers.
