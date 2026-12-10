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
