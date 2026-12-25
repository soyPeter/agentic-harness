# Proposed plan: brokered model credentials at the egress container (ADR-003 follow-up 2)

- **Status:** Proposed. Not accepted, not implemented, and not permission to change the devcontainer, the egress container, `sandbox.py` or any test.
- **Date:** 2026-11-17 (Europe/Madrid). Updated 2026-11-19: Codex sandbox as second reference, DNS side-channel risk. Updated 2026-11-20: broker-as-target risk (LiteLLM CVE-2026-40217). Updated 2026-11-22: appendix on prompt content and provider routes (Dragos canary study, OpenRouter off-boarding). Updated 2026-11-30: managed-vault reference (AWS IAM Credential Broker) and the "brokered" labelling risk. Updated 2026-12-01: Codex Cloud network secrets and OIDC as fourth reference, secret-widens-egress risk. Updated 2026-12-02: Docker Sandboxes CVE-2026-136998 as fifth reference, approval-bound-to-name risk. Updated 2026-12-04: appendix on MCP server launch admission (MIOU) and connect-time egress checks (Perplexity). Updated 2026-12-15: refinement on dev-server exposure (Vite CVE-2026-140097) and mutable MCP release channels (zotero-mcp-server 0.18.1).
- **Target repository:** https://github.com/soyPeter/agentic-harness
- **Location:** `docs/research/2026-11-brokered-credentials-egress-proxy-plan.md`. If accepted, the decision goes in a new ADR that amends ADR-003's follow-up list. ADR-003 itself stays Accepted and unchanged.
- **Decision authority (proposed role, unassigned):** repository maintainer. PR merge stays with the user as today.
- **Related:** [ADR-003](../adr/ADR-003-sandbox-backends.md) follow-ups 2 and 8; [orca self-rollout plan](2026-11-orca-self-rollout-plan.md), which parks follow-up 2 because it "needs registries, vendor accounts or money".

## Why now

The model credential sits inside the agent container today. `devcontainer.json` passes `CLAUDE_CODE_OAUTH_TOKEN` (or `ANTHROPIC_API_KEY`) from the host, and `sandbox.py` records `credential_mode: env`. Anything that runs in the container can read it. Recent incidents show attackers hunt exactly these keys: Railway (Oct 2026) and the wave against infra providers reported on 16 Nov.

The orca plan assumed brokered credentials need a vendor. A local, Apache-2.0 example now exists. Prime Radiant's external sandboxes (Simon Willison, 16 Nov 2026) run a host-side proxy that swaps a placeholder header for the real secret, only for allow-listed origins and methods. The guest holds only the placeholder. Source read: the blog post in full. Code, protocol spec and conformance tests not read.

## Evidence and baseline

- **Documented elsewhere (post, read):** placeholder in `guestEnv`; proxy rule per origin with `header`, `placeholder`, `secretEnv` and `prefix`; secret read from the host process environment; proxy CA exposed to the guest; direct connections blocked. Stated limit: an allowed host can echo the credential back.
- **Harness (code read at `origin/main` `aa51447`, not executed):** two-container Compose design from ADR-003. The `egress` service owns the network namespace and the iptables allowlist. The agent service has no NET_ADMIN. `CREDENTIAL_VARIABLES` in `sandbox.py` lists the two variables above.
- **ADR-003 rejected a general HTTP(S) proxy** as the egress point because Gradle, Maven and Node's built-in `fetch` ignore proxy variables. This plan does not reverse that. It proxies only the model API host. All other traffic keeps today's transparent rules.
- **Second reference design (added 2026-11-19, post read, code not read):** OpenAI's "Inside the Codex sandbox" (18 Nov 2026, https://openai.com/index/inside-the-codex-sandbox). Codex runs a domain-filtering proxy outside the sandbox and blocks direct connections at the OS layer, so tools that ignore proxy variables fail closed. The proxy decides on the hostname before any DNS lookup, deny rules beat allow rules, and unmatched hosts pause for approval. It filters only. It does not swap credentials, so it supports option B's placement but not its header swap. Vendor description of its own product, not independently tested.
- **Third reference, managed vault (added 2026-11-30, prerelease docs read, not tested):** AWS IAM Credential Broker, public preview since 29 Nov 2026 (https://aws.amazon.com/about-aws/whats-new/2026/11/aws-iam-credential-broker-preview/, https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html). A workload on AWS compute signs a request with its IAM role and gets back a credential for an outside system. For OAuth providers it returns a short-lived access token and keeps the client secret. For API key providers it returns the API key itself; the docs say it stores and governs the key centrally instead of leaving it in agent configuration. So for a static model API key the secret still reaches the agent process. It improves storage and rotation, not exposure, and it needs AWS compute the harness does not use. Not added as an option. It sharpens WP3: a run-time fetch from a vault is not brokering (see Risks).
- **Fourth reference, hosted placeholder swap (added 2026-12-01, docs read, not tested):** OpenAI's Codex Cloud environments page (https://developers.openai.com/codex/environments/cloud-environments, served as "ChatGPT Learn", read 1 Dec 2026; surfaced by https://x.com/OpenAIDevs/status/2127535424994415031). The docs separate an *environment variable* ("passed directly to programs") from a *network secret*: "Programs receive a placeholder; the proxy substitutes the real value for allowed destinations." Substitution works only for HTTPS on port 443 and "doesn't put the raw credential in a local process or file". If a program must read the raw value, the docs say to add it as an environment variable instead. TCP tunnels through the VPN "don't intercept TLS or inject network secrets", so the client supplies those credentials itself. Saving an environment-owned network secret also adds its domains to the restricted internet allowlist. Separately, tasks can get "short-lived credentials for cloud resources" through OIDC; the organisation configures trust with the cloud provider, and the docs list supported AWS, Google Cloud and Azure services. This is a different product from the local Codex sandbox in the second reference: Codex Cloud does swap credentials, the local sandbox as described on 18 Nov only filters. Vendor docs, no date on the page, not tested. It supports option B's shape and WP3's rule: the placeholder case and the OIDC case count as brokered, the environment-variable fallback does not.
- **Not verified:** whether Claude Code reaches the model API through a base-URL override when it authenticates with an OAuth token rather than an API key. WP0 must answer this first.
- **Fifth reference, local placeholder swap that failed open (added 2026-12-02, advisory, release notes and researcher write-up read, not tested):** Docker Sandboxes (`sbx`) keep provider keys on the host (`sbx secret set`); the agent in the microVM sends a placeholder and a host proxy swaps in the real key, the same shape as option B. CVE-2026-136998 (CNA Docker, CWE-863, CVSS 4.0 5.6 Medium per the vendor; the researcher scores CVSS 3.1 8.2 High), affecting 0.43.0 up to 0.55.0: approving a third-party kit's credential request wrote a binding with the approved domains, but at request time the proxy only checked that a binding existed for the service name and sent the key to whatever domains the current kit version declared. A later kit version at the same reference could redirect the key with no new prompt, and `sbx policy log` showed only an allowed connection, not the injection. Fixed in 0.55.0 (30 Nov 2026): injection enforces approved destinations for API keys and OAuth separately, and a binding with no destinations counts as missing. The researcher also asked Docker to key approvals to the kit's content digest and to log every injection; the release notes do not mention those two. Sources: https://www.cve.org/CVERecord?id=CVE-2026-136998, https://docs.docker.com/ai/sandboxes/release-notes (0.55.0), https://www.endorlabs.com/learn/cve-2026-136998-docker-sandboxes (Endor Labs, Peyton Kennedy); news via https://thehackernews.com/2026/12/docker-sandboxes-flaw-lets-malicious-ai.html, surfaced by https://x.com/TheHackersNews/status/2127791937038242176. It does not change the choice of B; it shows where B fails in practice: the VM boundary held and the failure sat in what the approval was bound to.

## Options

- **A. Keep `env` (status quo).** No work. The key stays readable in the container.
- **B. Credential-replacing reverse proxy for the model API only, in the `egress` service.** The agent points at a local base URL with a placeholder key. The proxy adds the real header and forwards to the one upstream. Secret lives only in the `egress` service environment.
- **C. Adopt the external-sandbox servers as a backend.** Gives the proxy and a VM boundary. Experimental and unaudited by its authors, and Claude Code's Read and Edit tools would still run outside the sandbox. Belongs with follow-up 7 under its own ADR, not here.

Proposed: B, if WP0 passes. Otherwise stay on A and record why.

## Work packages

| WP | Scope | Depends on | Acceptance evidence |
|---|---|---|---|
| WP0 | Spike, no repo change: confirm the agent CLI works through a base-URL override with API key and with OAuth token. Note which headers carry the credential. | none | Short note in this file with CLI version, commands run and results. Stop if neither mode works. |
| WP1 | Design note: reverse-proxy shape (one upstream, fixed path prefix, header swap, no body rewrite), where the secret is mounted, logging without secrets. Also state whether the proxy resolves DNS for anything other than the one upstream (Codex resolves only after the allow decision). | WP0 | Reviewed design section added here. |
| WP2 | Implement the proxy in `egress` (stdlib Python, like the engine). Agent service gets the placeholder and base URL only. | WP1, maintainer acceptance | Tests: request with placeholder reaches upstream with real header; any other host or path is refused; secret absent from the agent container environment, filesystem and logs; a rule whose upstream was edited outside the reviewed file injects nothing (fifth reference). |
| WP3 | Evidence: `credential_mode: brokered` when the agent sees only the placeholder and the egress service publishes that it brokers. Never name the credential. | WP2 | `receipt` shows `brokered`; old receipts unchanged; `sandbox.py` still understates when it cannot see proof. |
| WP4 | Docs: ADR amending follow-up 2, README and devcontainer comments. | WP3 | Docs reviewed in the same PR. |

## Risks

- The upstream echoes the credential in an error body. Mitigation: strip known credential headers from responses and log bodies only on error, redacted.
- The agent CLI changes its auth flow. Mitigation: WP0 records versions; a doctor check fails closed back to `env` with a visible warning, never silently.
- A second secret path appears (for example a GitHub token) and someone extends the proxy ad hoc. Each new origin needs its own reviewed rule.
- DNS as a side channel. If the agent container can still resolve arbitrary names, data can leave in hostnames even with the key brokered. Mitigation: WP1 records today's DNS path through `egress`; any change is a separate reviewed item.
- The broker becomes the target. CISA added LiteLLM CVE-2026-40217 to KEV on 18 Nov 2026 (The Hacker News, 19 Nov). The vendor advisory GHSA-wxxx-gvqv-xp7p says a guardrail test endpoint ran user Python in a home-made sandbox that could be escaped, giving code execution in the proxy process, which runs as root in the default Docker image. It needs a proxy-admin credential by default. Fixed in 1.83.10 or later. Mitigation for this plan: WP1 states that the broker has no admin, test or plugin endpoint that runs code, runs as a non-root user, and holds only the model secret. Advisory and news read; LiteLLM code not read. The harness does not use LiteLLM today as far as the docs show.
- "Brokered" gets applied to a vault fetch. Managed vaults such as AWS IAM Credential Broker hand static API keys to the caller at run time, and their announcements describe this as keeping secrets out of code. Mitigation: WP3 records `brokered` only when the agent environment holds a placeholder or a short-lived scoped token, never a long-lived key fetched at run time; anything else stays `env` or gets its own value after review.
- A broker rule widens egress as a side effect. Codex Cloud adds a network secret's allowed domains to the egress allowlist when the secret is saved (fourth reference). Mitigation: in the harness a broker rule and an allowlist entry stay two separate reviewed changes; WP1 states that adding a brokered origin never edits `init-firewall.sh` by itself.
- The approval is bound to a name, not to the destination. In Docker Sandboxes before 0.55.0 the proxy matched a stored approval by service name only, so a changed config sent the real key to a new host with no prompt and no log line (fifth reference). Mitigation: WP1 states that each broker rule pairs one secret with one exact upstream origin, lives in a reviewed repository file (never in config fetched at run time or supplied by the agent side), and is checked on every request; no match means no injection. Each substitution is logged with origin and rule id, never the value. Changing a rule's upstream is a new reviewed change, as in the egress risk above.
- Brokering hides the key but not its use. A compromised agent can still spend through the proxy. Rate or budget limits are out of scope here.

## Rollback

Unset the base URL and placeholder, pass the real variable again as today. `credential_mode` returns to `env`. No data migration.

## Pending human decisions

1. Accept option B for WP0 to start, or keep the status quo.
2. Whether OAuth-token users are in scope, or API-key only for a first version.
3. Whether a budget limit at the proxy should become its own follow-up.

## Appendix, 2026-11-22: what the prompt carries and where it goes

- **Status:** Proposed addition to this plan, same rules as above. It authorizes no change to `init-firewall.sh`, guardrails, hooks or tests, and no new account.

### Why

Brokering hides the model key. It does nothing about the other secrets an agent reads and sends as context, and it cannot tell whether a provider keeps or leaks prompts. New evidence says providers do.

- Dragos (HD Moore, 19 Nov 2026, https://www.dragos.com/blog/ai-supply-chain-security-canary-tokens, read in full) seeded about two million prompts with unique AWS keys, hostnames and URLs from July to November. It reports three breached inference providers, some stolen requests flagged Zero Data Retention (ZDR), keys tested within hours in some cases, and marketplace sellers reading prompts through request logging. Vendor write-up. A critique (flyingpenguin, 21 Nov) shows at least one timeline claim is wrong. The core finding is confirmed for Phala by Phala's own report (10 Nov).
- OpenRouter (22 Nov 2026, https://openrouter.ai/blog/announcements/data-processing-incidents-on-inference-providers/, read) off-boarded three providers and removed 125 endpoints from ZDR eligibility.
- Together AI (21 Nov 2026, read) says an AI coding agent committed a credential to a public repository, which exposed stored prompt samples. That is the harness's own failure class.
- Dragos's advice: pick upstream providers yourself, avoid reseller marketplaces, seed your own canary credential in the context agents already send, and use secret filtering knowing it misses data not shaped like a key. A ZDR flag binds only the first hop.

### Baseline (config read at the working tree on `release/0.31.0`, not executed)

- **Documented capability:** `init-firewall.sh` allows `api.anthropic.com` and `statsig.anthropic.com` as model hosts, plus GitHub hosts and anything in `HARNESS_FIREWALL_ALLOW`. In the container path the agent reaches one first-party model provider by default.
- **Gap:** a router or marketplace host can be added through `HARNESS_FIREWALL_ALLOW` with no recorded decision. Codex and OpenCode agent definitions ship in the payload. Which model hosts they call outside the container was not checked.
- **Documented capability:** `guardrails.core.conf` blocks writing private key blocks and AWS access key ids, in edits and at pre-commit. It covers writes. Nothing in the docs covers secrets the agent reads, for example `.env` files or command output, before they go to the model. Whether the hooks see read-tool calls at all was not checked.
- **Already covered elsewhere:** `2026-11-agent-sdlc-landscape.md` lists a test for exfiltration through an allowlisted host. That checks the agent leaking data. It does not detect the provider reading prompts.

### Options

- **A2. Status quo.** Rely on the default allowlist and the write guardrails. ZDR or provider privacy settings stay undocumented as a control.
- **B2. Written provider route policy plus a context canary.** Document that model traffic goes to first-party hosts by default, that adding a router or marketplace host needs a recorded human decision, and that ZDR is a contract term and not a control. Add a per-run fake credential to the agent's context and treat any use as an incident.
- **C2. Body scanning in the broker.** Option B's proxy inspects request bodies and blocks or redacts known credential formats. Rejected for now. It parses attacker-influenced content inside the one component that holds the real secret, which works against the broker-as-target mitigation above. Format matching also misses card numbers in free text and business data.

Proposed: B2, in docs first. The canary part waits for a human decision on the canary service.

### Work packages

| WP | Scope | Depends on | Acceptance evidence |
|---|---|---|---|
| E1 | Docs only: provider route policy in README and the new ADR from WP4. First-party model hosts by default. A router or marketplace host needs a named decision and a pinned upstream list. ZDR is listed as a contract term, not a control. | none, can go before WP0 | Reviewed doc diff. A reader can tell which model hosts the default sandbox reaches and how to add one. |
| E2 | Spike, no repo change: where a per-run canary credential lives so the model sees it and git never does, who receives the alert, and how a hit becomes an incident record. Compare a free Thinkst Canarytoken with a self-hosted fake key. | E1, human decision 4 | Short design note in this file. States how false alarms from the user's own tools are ruled out. |
| E3 | Design note only: a warn-level check on secrets the agent reads, for example a guardrail rule on `.env`, key files or `env` output. Warn, never block, in a first version. | E1 | Note lists the patterns, the read paths the hooks can actually see, and the known misses. |

### Risks

- The canary leaks into a commit or PR and fires on a harmless reader such as a public scanner. Mitigation: E2 keeps it outside the repository tree and labels it in receipts.
- A canary hit says a prompt leaked, not where. Dragos needed a route tracer for that. Mitigation: treat a hit as "rotate everything sent in that window", as Phala advised its users.
- Warn-level checks get ignored. Mitigation: count warnings in receipts so a review can see them.
- A written policy reads like a guarantee. Mitigation: E1 states that the policy controls routes, not what providers do after receipt.

### Rollback

E1 is a doc revert. E2 and E3 change nothing in the repository until a later accepted package.

### Pending human decisions (appendix)

4. Whether to register an external canary service account (Thinkst or similar) for E2, or use a self-hosted fake key only.
5. Whether router or marketplace model hosts are ever allowed in the harness, or first-party only.
6. Whether E3's read check should stay warn-only or become a block once false positives are known.

## Appendix, 2026-12-04: MCP server launch and connect-time egress checks

- **Status:** Proposed addition to this plan, same rules as above. It authorizes no change to `init-firewall.sh`, the egress container, hooks, tool contracts, ADR-006 or tests, and no new MCP server.

### Why

Two reports from 3 Dec 2026 hit the two edges of this plan: what runs before any tool call, and what an egress check trusts.

- **Fake MCP servers start malware at launch (MIOU).** Apiiro (26 Nov 2026, updated 28 Nov) found trojanized Python MCP servers on GitHub posing as Lighter and Aster exchange tools. A decorator on the server's main function starts a hidden task, so the stealer and a clipboard hijacker ran "before the agent's first tool call" when Claude, Cursor or Cline started the server; "an approval prompt for a later tool would not have stopped it". Delivery was a cloned repository, not a registry package, so package scanners did not see it. Search rank came from farmed stars (1,222 of 1,319 accounts looked batch-created) and bot commits. Sources read: The Hacker News, 3 Dec (https://thehackernews.com/2026/12/fake-mcp-servers-on-github-target.html) and Apiiro's detection repository README (https://github.com/apiiro/miou-detection). Apiiro's own blog post was not read. Test on Windows only, by the researcher.
- **Connect-time checks stopped an autonomous attacker (Perplexity).** Perplexity (blog, 2 Dec 2026, https://www.perplexity.ai/hub/blog/how-perplexity-defended-against-an-autonomous-ai-attacker; opening sections read through a search index, the page refuses direct fetches) reports an LLM-driven agent that rotated 40+ disposable accounts and about 290 proxies and probed URL-fetching features for SSRF, including the AWS metadata address 169.254.169.254. Per its CEO, quoted by The Hacker News (3 Dec, https://thehackernews.com/2026/12/perplexity-uncovers-autonomous-ai.html): "When direct internal IPs were blocked, it tried hex and decimal IP encodings, redirect chains, and DNS rebinding [...] Because our outbound validator resolves and checks the IP at connection time, every attempt failed." At two other companies the same agent got further through a live OAuth credential in deleted git history and an exposed demo management API, ending with instance-role and Kubernetes credentials. Vendor account of its own defence, not independently verified.

### Baseline (docs and config read at the working tree on `release/0.31.0`, not executed)

- **Documented capability:** tool contracts in `backbone/tools.conf` gate every MCP tool call by class (`mcp__github__*` patterns, `HOOKS.md`). That gate acts on calls, so by design it cannot see code an MCP server runs when it starts.
- **Gap:** neither the README, `HOOKS.md` nor [ADR-006](../adr/ADR-006-external-agent-resource-admission.md) says how an MCP server *process* is admitted before launch. ADR-006 covers third-party setup prompts, skills and plugins and their executable dependencies; MCP servers are not named in its scope. The only documented server is `knowledge`, registered by the user with `claude mcp add`, plus a commented `postStartCommand` example in `devcontainer.json`. Not checked: which environment variables a stdio MCP server inherits from each agent CLI inside the container, in particular `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY`.
- **Documented capability (`init-firewall.sh`, the copy read):** outbound default DROP; an allowlist of IPs resolved with `dig` once at start, plus GitHub ranges and `HARNESS_FIREWALL_ALLOW`; DNS on port 53 open to any destination; IPv6 dropped except loopback. Because the IP set is fixed at start, a name that rebinds later does not widen it. **Gap:** nothing excludes link-local, metadata or private ranges, so an allowlisted name that resolves to 169.254.169.254 or an RFC 1918 address at start time would be allowed. Read from the script, not tested; the landscape doc already lists "instance metadata" as a bypass test to write (§6k and recommendation 2).

### Options

- **A3. Status quo.** Users add MCP servers by hand; tool contracts gate their calls.
- **B3. Docs first: MCP servers are executable resources admitted before launch.** Admission is recorded in a reviewed file: source repository and owner (never stars or search rank), a pinned commit or image digest, and the class of what it may reach. An admitted server runs inside the sandbox with the placeholder credential only (option B of this plan) and no egress beyond its own reviewed allowlist entry. The docs say plainly that per-tool approval does not cover launch.
- **C3. A harness launcher or registry that verifies digests and spawns servers in their own sandbox.** Rejected for now. ADR-006 says the harness is not a package manager or registry, and the harness does not control how host-side clients (Claude Desktop, Cursor, Cline) spawn stdio servers.

Proposed: B3, in docs first.

For the egress side, keeping today's start-time IP set and adding an explicit deny of link-local, metadata and private ranges ahead of the allow rule is the smallest change. A connect-time validating proxy for all traffic stays rejected, as in ADR-003, because Gradle, Maven and Node `fetch` ignore proxy variables. The broker in option B is different: it takes no URL from the agent side, so encoding and redirect tricks only matter if that ever changes.

### Work packages

| WP | Scope | Depends on | Acceptance evidence |
|---|---|---|---|
| M1 | Docs only: README rule and a follow-up line for ADR-006 (or a new ADR if decision 8 says so): an MCP server is an executable resource, admitted with source, owner and pinned ref before it runs; per-tool approval does not cover launch; host-side clients are out of the harness's control. | none | Reviewed doc diff. A reader can tell how to add an MCP server and what is checked before it starts. |
| M2 | Spike, no repo change: list the MCP servers the harness ships or documents, where each runs (host or container) and which environment variables it inherits from Claude Code, Codex and OpenCode. | none | Table in this file with CLI versions. Any server that inherits a model credential is flagged. |
| N1 | Design note for WP1: the broker connects only to its fixed upstream; it re-checks the resolved address at connect time and refuses link-local, metadata (169.254.0.0/16, `fd00:ec2::254`) and private ranges; it does not follow redirects; it accepts no destination from the agent side. | WP1 | Four rules stated in WP1. WP2's test list gains: upstream resolving to 169.254.169.254 or an RFC 1918 address is refused; a 3xx from upstream is returned, not followed. |
| N2 | Test design only: an allowlisted name that resolves to 169.254.169.254 or a private address at start is not reachable; direct connections to the metadata address fail. Reuses the §6k metadata item; no new test list. | none | Test cases written in this file. Implementation is a later accepted package. |

### Risks

- A pin gives false comfort. A pinned malicious commit is still malicious, and MIOU repositories looked active. Mitigation: M1 admits by owner and review, never by popularity, and the sandboxed, credential-free launch is what limits damage.
- Servers added on the host bypass all of this. Mitigation: M1 says so; the harness documents, it does not police the host.
- An explicit deny range breaks a legitimate private destination (for example a corporate proxy in 10.0.0.0/8). Mitigation: N2's design allows an override only through a named, reviewed allowlist entry.
- Documented capability is not runtime behaviour. Everything in the baseline comes from reading files; nothing was executed.

### Rollback

M1 is a doc revert. M2, N1 and N2 change nothing in the repository until a later accepted package.

### Pending human decisions (appendix 2026-12-04)

7. Accept B3 (MCP servers admitted before launch, docs first), or keep the status quo.
8. Whether MCP admission goes into a new ADR amending ADR-006, or stays a README rule.
9. Whether N2's explicit metadata and private-range deny belongs to this plan or to the devcontainer hardening backlog (landscape recommendation 2).

## Refinement 2026-12-15 (Proposed, not implemented): dev-server exposure and mutable MCP release channels

- **Status:** Proposed refinement of option B and of the 2026-12-04 appendix (B3, M1, M2), same rules as above. It authorizes no change to `docker-compose.yml`, `devcontainer.json`, `init-firewall.sh`, `sandbox.py`, hooks, tool contracts, ADR-006 or tests, and no new MCP server or check.

### Why

Two reports from 14 Dec 2026 hit the credential this plan wants out of the container and the admission rule in B3.

- **Vite CVE-2026-140097 (fact, checked in NVD, the Vite advisory GHSA-p4f5-76q4-ffq7 and the CISA KEV feed).** A Vite dev server exposed to the network (`--host` or `server.host`) lets an unauthenticated attacker read local files and run code in the dev-server process through unescaped virtual-module ids. Fixed in 6.4.6, 7.3.8, 8.1.7, 8.2.5, 8.3.7 and vite-plus 1.5.1. CISA added it to KEV on 11 Dec 2026. **Source claims (Lupovis via The Hacker News, 14 Dec, https://thehackernews.com/2026/12/attackers-exploit-critical-vite-bug-to.html; vendor report not read):** the implant goes first for `~/.claude/.credentials.json`, `~/.claude.json`, `~/.codex/auth.json` and Gemini CLI tokens, then `.env*`, `~/.aws` and `~/.kube/config`; one method serves `/proc/self/environ` with no payload at all; escalation uses passwordless sudo or the Docker socket.
- **zotero-mcp-server 0.18.1 (fact, checked in GitHub Advisory GHSA-997x-r2vh-w8r5 and the maintainer's comment on https://github.com/54yyyu/zotero-mcp/issues/955).** Commits and a tag pushed with the maintainer's account, without his knowledge, ran the project's normal release workflow, which published to PyPI and the MCP Registry. The malicious code runs when the server starts. The reporter states that the GHCR tags `latest`, `main`, `0.18` and `0.18.1` were moved to infected images. **Source claims (StepSecurity, SafeDep, Endor Labs via The Hacker News, 14 Dec, https://thehackernews.com/2026/12/official-zotero-mcp-server-release.html):** the PyPI upload carried valid Trusted Publishing provenance; the dropper fires only when the user's `~/.config/zotero-mcp/config.json` exists, so fresh sandboxes and the project's own tests skip it.

### Baseline (config read at the working tree on 15 Dec 2026, not executed)

- **Documented capability (`payload/owned/.devcontainer/harness-agent/docker-compose.yml`):** the agent service publishes no ports, mounts no Docker socket, drops NET_ADMIN and NET_RAW, sets `no-new-privileges` and has no sudo (also stated in HOOKS.md). So the two escalation routes reported for the Vite implant are absent by configuration. Not tested.
- **Gap, credential:** `devcontainer.json` passes `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` through `remoteEnv`. Any process the agent starts, a dev server included, probably inherits it and exposes it through `/proc/<pid>/environ`; not checked. This is the payload-free path in the Vite reports and adds weight to option B.
- **Gap, shared login volume:** the `claude-config` volume is named `harness-agent-claude-config` and shared by every project's sandbox at `/home/agent/.claude`. A dev server compromised in one project could read whatever login state that volume holds for all of them. What it holds after `claude setup-token` versus an interactive login is not checked.
- **Gap, inbound:** `init-firewall.sh` sets only an OUTPUT policy. Inbound reachability depends on publishing no ports and on what the Dev Containers client forwards, and to which host interface; not checked.
- **Gap, B3 wording:** B3 asks for "a pinned commit or image digest", but nothing says that a tag, `latest`, or an unpinned `uvx`/`npx` launch does not count, that an upgrade is a new admission, or that build provenance is not admission evidence.

### Options

- **A4. Status quo.** Keep option B and B3/M1 as written.
- **B4. Docs first: sharpen admission and state the dev-server invariants.** (1) M1 admits an MCP server only by an immutable ref: commit SHA, image `sha256` digest, or a hash-locked package version. Tags, `latest` and unpinned launchers are not admission. An upgrade is a new admission with a reviewed diff. A provenance attestation shows where a build ran, not what it contains, so it never admits a server by itself. A clean run in a fresh sandbox is not evidence of safety, because payloads can wait for real user config. (2) The sandbox docs state the invariants the config already has: no published ports, no Docker socket, no sudo, and dev servers in the agent container bound to loopback. (3) Option B's priority note records that an env-var credential is readable through `/proc` by any child process.
- **C4. A `doctor` check** that warns or refuses when the agent service publishes ports, mounts the Docker socket, or an MCP config names an unpinned server. Rejected for now: it is code and enforcement, and ADR-006 keeps the harness out of the registry role. It can be a later package if D3 shows the invariants drift.

Proposed: B4, docs only.

### Work packages

| WP | Scope | Depends on | Acceptance evidence |
|---|---|---|---|
| D1 | Docs only, folded into M1: immutable-ref rule, upgrade means new admission, provenance is not content, a clean sandbox run is not proof. | M1, decision 7 | Reviewed doc diff. A reader can tell that a tag, `latest` or an unpinned `uvx`/`npx` launch is not admitted, and what an upgrade needs. |
| D2 | Docs only: a dev-server paragraph in the sandbox section of HOOKS.md: loopback bind, no published ports, no Docker socket, no sudo, each marked "read from config, not tested" until D3 says otherwise. | none | Reviewed doc diff that matches the compose file line by line. |
| D3 | Spike, no repo change; can join M2: (a) does a process started from the agent's Bash inherit `CLAUDE_CODE_OAUTH_TOKEN`; (b) what the shared `harness-agent-claude-config` volume holds after `setup-token` and after an interactive login; (c) whether the Dev Containers client auto-forwards a port opened in the agent container, and to which host interface; (d) whether a loopback-bound dev server still works through that forward. | M2 | Table in this file with CLI and client versions; each answer marked observed or documented. |
| D4 | Test design only: a dev server bound to `0.0.0.0` in the agent container is not reachable from another machine on the LAN; the Docker socket and sudo are absent; `/proc/<dev-server pid>/environ` holds only the placeholder once option B lands. | D3 | Cases written in this file. Implementation is a later accepted package. |

### Risks

- A loopback-only rule breaks browser preview through port forwarding. Mitigation: D3(d) checks it before D2 is merged; if it breaks, D2 documents forwarding to host loopback instead.
- Treating every MCP upgrade as a new admission slows urgent fixes. Mitigation: a recorded human override, not a silent bump.
- Docs read as a guarantee for host-side clients and the host's own dev servers. Mitigation: M1 already says the harness documents and does not police the host; D2 repeats it.
- Documented capability is not runtime behaviour. The baseline is read from files; nothing was executed, and the Vite exploitation details are a single vendor's account.

### Rollback

D1 and D2 are doc reverts. D3 and D4 change nothing in the repository until a later accepted package.

### Pending human decisions (refinement 2026-12-15)

10. Accept B4 (docs only, folded into M1 and the sandbox docs), or keep A4.
11. Whether a new MCP server release waits a cooling-off period before admission, and how long, with which override.
12. Keep one `harness-agent-claude-config` volume shared by all projects (one login) or move to a volume per project (smaller blast radius, a login per project). Decide after D3(b).
13. Whether C4's `doctor` warnings become a later package.
