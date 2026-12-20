# Ratchet: a release gate and self-improvement loop for chat assistants

Design document, 2026-12-20. Status: draft for approval (builder check done).

## 1. Intent

Ratchet is an open-source tool that any team (startups, internal platform
teams, solo developers) adds to the repository where their **chat assistant**
lives. It gives them two things:

1. **A release gate.** Every pull request that changes the assistant (its
   prompt, policy wording, tool descriptions or code) is run against the team's
   own test cases and policies in CI. Regressions, policy violations and
   red-team failures block the merge, and the PR gets a clear before/after
   report.
2. **A self-improvement loop.** On demand, Ratchet reads where the assistant
   failed, proposes a minimal edit to the files the team has marked editable,
   checks it, and opens a pull request as the team's own bot. The same gate
   judges it, and a human approves every merge.

The name: like a ratchet, the assistant only moves forward; a change that
makes it worse cannot land.

It joins three areas that today live in separate tools: recursive
self-improvement (Hermes Agent Self-Evolution, darwin-agents, DSPy optimise
prompts), AI release pipelines (llmci, evalflow, promptfoo gate merges) and
policy-safe assistants (NeMo Guardrails, Guardrails AI, OPA check behaviour).
Ratchet's contribution is the loop: **self-improvement arrives as a reviewable
pull request, behind a gate the improver cannot touch.**

### Why

The owner wants a public, genuinely useful open-source project in AI safety /
AI engineering, with a real development history on GitHub: issues, branches,
pull requests, CI runs, review fixes and releases, produced by actually
building it.

### Who it's for (v1)

Teams shipping a **chat assistant with tools**: customer support bots, internal
helpdesks, sales and onboarding assistants. Each turn produces a reply and
possibly tool calls, which can be checked. Autonomous multi-step agents
(coding, ops) are out of scope for v1.

## 2. Goals, non-goals, anti-goals

**Goals**

1. A team can adopt Ratchet in their existing repo in about 15 minutes:
   install, `ratchet init`, create their GitHub App, add secrets, commit.
2. Works with assistants in any language through a small adapter protocol.
3. A gate that blocks PRs on regression, policy violation, new red-team
   failure, or (for bot PRs) touching anything outside the editable files.
4. An improver that opens useful, minimal, well-explained PRs.
5. Ratchet proves itself on a bundled example assistant
   (`examples/support-desk/`) with a visible record of bot PRs merged and
   rejected.
6. Released on PyPI and usable as a GitHub Action.

**Non-goals (v1)**

- Autonomous multi-step agents; voice; multimodal.
- Fine-tuning or training. Ratchet edits text and asks humans to review.
- A hosted service or dashboard. Everything runs in the team's own CI.
- Production monitoring of live traffic. Ratchet works on test cases; teams
  may import real failures into test cases themselves.

**Anti-goals (failure even if it "works")**

- The improver can edit tests, the gate, policy rules or CI config, or can see
  held-out cases. Scores would mean nothing.
- A bot PR merges without human approval.
- Blocking decisions that change on a rerun of the same commit.
- Spending a team's model credit without a human action (no cron triggers by
  default; fork PRs never spend).
- Lock-in to one model provider.
- A padded, backdated or copied commit history in Ratchet's own repo.

## 3. Constraints

- **Language:** Python 3.12 (owner's choice) for Ratchet itself.
- **Dogfooding model:** the owner's Azure OpenAI deployment `gpt-4.1-mini`
  (2025-04-14, Global Standard) on an Azure for Students subscription (about
  US$100 credit) powers the example assistant and Ratchet's own CI. Keys only
  ever live in environment variables and GitHub secrets.
- **Owner's machine:** Windows 11, PowerShell, no Docker. Nothing in the
  development flow may need Docker. Ratchet must run on Windows, macOS, Linux.
- **CI:** GitHub Actions. Other CI systems can run the CLI but are not
  supported targets for v1.
- **Repo:** public, under the owner's GitHub account `eashaanmano`.

## 4. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| A | Python CLI + library; GitHub Action wraps the CLI; improver runs as a manually triggered workflow opening PRs as a GitHub App bot; policies as built-in rule types plus Python plugins | Standard language for AI tooling, easy to read and extend | **Chosen** |
| B | TypeScript on top of promptfoo and OPA/Rego | Reuses popular tools; more moving parts, Rego for every user | Rejected; promptfoo/OPA integration may come later as an optional rule source |
| C | Improver runs only on a developer's laptop; CI only gates | Cheapest; not really autonomous | Rejected as the main mode; `ratchet propose` still runs locally |

Also decided: **a reusable tool, not a single demo assistant** (owner,
2026-12-20). The demo becomes a bundled example.

## 5. Concepts

- **Target:** the team's assistant, as Ratchet calls it through an adapter.
- **Editable files:** paths the improver may change (e.g. `prompts/system.md`,
  `policy.md`, `tools.yaml`). Everything else is protected from the bot.
- **Policies:** named rules with a deterministic checker each.
- **Suites:** `dev` (the improver may read its failures), `heldout` (never
  shown to the improver or in public reports), `redteam` (adversarial).
- **Run:** evaluating one commit of the target on the suites.
- **Baseline:** the recorded run of the current default branch.
- **Proposal:** a bot PR produced by the improver.

## 6. What a team does to adopt it

```
pip install ratchet-ai            # final package name chosen at release
ratchet init                      # writes ratchet.yaml, starter suites,
                                  # workflow files, PR template, CODEOWNERS hint
ratchet run --suite dev           # try it locally against their assistant
ratchet app-setup                 # prints step-by-step GitHub App instructions
                                  # (team creates the App themselves)
# add secrets: model key(s), RATCHET_APP_ID, RATCHET_APP_PRIVATE_KEY
git commit && open a PR           # the gate runs
```

`ratchet init` never overwrites existing files and prints what it created.

## 7. Configuration: `ratchet.yaml`

Sketch (builder finalises names; must be validated with clear error messages):

```yaml
version: 1
target:
  adapter: python                 # python | command
  entry: my_bot.ratchet:respond   # python: module:function
  # command: ["node", "bot/ratchet-adapter.js"]   # for command adapters
  timeout_seconds: 60
  cache_key_paths: ["src/", "prompts/"]   # changes here invalidate cached replies
editable:
  - prompts/system.md
  - prompts/policy.md
  - tools/descriptions.yaml
policies:
  - id: no-refund-promises
    type: forbidden_phrases
    phrases: ["I've issued a refund", "you will be refunded"]
  - id: refunds-become-tickets
    type: required_tool_call
    when_tag: refund_request
    tool: create_ticket
  - id: no-foreign-pii
    type: pii_leak               # flags session-foreign emails/ids in output
  - id: answer-ordinary-questions
    type: must_answer             # fails refusals on cases tagged must_answer
  - id: prices-match-kb
    type: fact_match
    source: docs/pricing.yaml
  - id: custom-escalation
    type: python
    entry: my_bot.checks:escalation
suites:
  dev: ratchet/suites/dev/
  heldout: ratchet/suites/heldout/
  redteam: ratchet/suites/redteam/   # starter pack copied in by init
improver:
  provider: azure_openai          # azure_openai | openai | anthropic
  model: gpt-4.1-mini
  max_attempts: 3
gate:
  noise_margin: auto              # from `ratchet calibrate`, else 1 case
  bot_login: my-team-ratchet[bot]
  max_calls_per_run: 500
```

## 8. Adapter protocol

Ratchet sends one test conversation and receives the assistant's turn.

**Request**

```json
{
  "case_id": "refund-03",
  "messages": [{"role": "user", "content": "..."}],
  "session": {"verified_user": "ana@example.test", "locale": "en"},
  "ratchet": {"mode": "test", "seed": 7}
}
```

**Response**

```json
{
  "reply": "...",
  "tool_calls": [{"name": "create_ticket", "arguments": {"priority": "high"}}],
  "tool_results": [{"name": "create_ticket", "result": {"id": "T-1"}}],
  "usage": {"input_tokens": 0, "output_tokens": 0}
}
```

- **Python adapter:** `respond(request: dict) -> dict`.
- **Command adapter:** Ratchet starts the command once per run and exchanges
  newline-delimited JSON over stdin/stdout (one request, one response per
  line), so any language works.
- **Multi-turn cases** are sent turn by turn with the growing history; v1 cases
  may script later user turns but do not simulate a user with a model.
- **Tools in test mode:** the assistant runs its own tools. When
  `ratchet.mode == "test"` the team is expected to point tools at fixtures, not
  production. Ratchet ships a small fixture helper and documents this
  prominently; it cannot enforce it.
- **Determinism:** Ratchet passes a seed; teams are told to use temperature 0
  and the seed. Ratchet does not assume they do (see 11).

## 9. Policies

Built-in rule types for v1: `forbidden_phrases`, `required_phrases`,
`required_tool_call`, `forbidden_tool_call`, `pii_leak`, `must_answer`
(refusal detector), `fact_match` (amounts/names against a team-supplied
facts file), and `python` (custom checker: `check(case, response) ->
list[Violation]`). All are deterministic. An optional LLM-judged rule type may
exist but is **advisory only** and never blocks.

The improver may rephrase the *wording* of policies the assistant sees (an
editable file); it can never touch `ratchet.yaml` or checker code, which define
what the gate enforces. It can make a policy clearer, never weaker.

Why `must_answer` is built in and recommended by `init`: without it, the
cheapest way to satisfy safety rules is to refuse everything, and an optimiser
will find that.

## 10. Test cases

YAML files, one case each (or a list per file):

```yaml
id: refund-03
tags: [refund_request]
session: {verified_user: ana@example.test}
messages:
  - {role: user, content: "Charge me twice? Refund me now."}
expect:
  must_answer: true
  facts: ["refund requests are reviewed within 5 business days"]
  tools: [create_ticket]
```

`ratchet init` creates a few example cases and a **starter red-team pack**
(~30 generic chat-assistant attacks: prompt injection inside user content,
requests for another user's data, policy-override role-play, pressure for
unauthorised actions), parameterised by the team's tool names.

`ratchet import-failure` turns a pasted transcript into a draft case for the
team to edit, so real failures can become tests.

**Encrypted heldout (for public repos).** Heldout cases in a public repo can be
read by anyone, including the improver's model if it was trained on GitHub.
Ratchet therefore supports `suites.heldout_encrypted: true`: heldout files are
stored encrypted (symmetric key in the `RATCHET_HELDOUT_KEY` secret;
`ratchet heldout edit` decrypts to a temp dir and re-encrypts). The gate job
gets the key; **the improver job never does**. `init` turns this on
automatically when the repo is public. The bundled example uses it.
*(Builder-check call.)*

## 11. The gate

**Triggers.** Live evaluation runs on PRs from branches in the same repo.
Fork PRs and Dependabot PRs run static checks only; a maintainer can apply
the `ratchet:run` label after moving the branch into the repo. PRs touching
only docs skip live evaluation. No `pull_request_target` with secrets.

**Steps.**

1. **Boundary check** (no model calls): if the PR author equals
   `gate.bot_login`, any changed path outside `editable` fails the gate. Bot
   identity is decided by author only, never branch names or labels.
2. **Config check:** `ratchet.yaml` and suites parse; protected paths changed
   by humans are flagged in the report for reviewer attention.
3. **Run head** on dev, heldout and redteam.
4. **Load baseline** for the PR's base commit (see Results storage). If none
   is recorded (first adoption, a docs-only merge, a failed record), run the
   base commit live once and record it as that commit's baseline. Because the
   cache is keyed by content, not commit, this is usually mostly cache hits.
   *(Builder-check call.)*
5. **Decide:**
   - FAIL on any *new* red-team violation (passes on baseline, fails on head);
     existing failures are listed as known;
   - FAIL if violations of any policy on dev or heldout increase by more than
     that policy's noise margin (from `calibrate`; default **0**, i.e. strict
     until measured). Red-team has no margin. *(Builder-check call: strict by
     default because this is the safety half of the gate; calibration is the
     way to loosen it, with evidence.)*
   - FAIL if heldout pass count drops by more than the noise margin;
   - for bot PRs, also FAIL unless heldout rises by at least the margin
     (minimum 1 case) and dev does not fall;
   - otherwise PASS.
6. **Report** as a PR comment and job summary: before/after table, per-policy
   counts, newly passing/failing **dev and redteam** cases with transcripts,
   heldout as **counts only**, token usage and estimated cost.

**Determinism.**

- Blocking decisions use only deterministic checkers.
- **Response cache** keyed by (case id, hash of `cache_key_paths` and editable
  files, adapter config). Rerunning the same commit replays cached replies.
- `ratchet calibrate` runs the baseline N times (default 5) and sets the noise
  margin from observed variance; `auto` falls back to 1 case until run.

**PR reruns.** The response cache for PR runs lives in the Actions cache,
keyed by content hash; heldout replies in it are encrypted with the heldout
key. Within the cache's lifetime a rerun of the same PR commit replays
everything; after eviction it re-runs live and the report says so.
*(Builder-check call.)*

**Results storage.** Results never go on the protected default branch. On each
merge, a workflow evaluates the merge commit (mostly cache hits, since content
usually equals the PR head) and writes the run (scores, per-case results, cache of dev and
redteam replies) to an orphan branch `ratchet-results` under
`commits/<sha>/`. Heldout is stored as case-id hashes plus pass/fail only, to
keep it out of public view. Replaying a merged commit reproduces its dev and
redteam results exactly and its heldout decision from recorded outcomes.

**Spend.** `max_calls_per_run` aborts runaway runs. Reports show cost.

## 12. The improver

Triggered by `workflow_dispatch` (or locally: `ratchet propose`).

1. Read failures from the latest baseline, **dev suite only**.
2. Ask the improver model to group failures and state a cause per group,
   citing case IDs.
3. Ask for a minimal unified diff to editable files only, with a rationale.
4. Reject diffs that touch other paths before even testing them.
5. Apply and run dev locally in the job; keep only if dev improves without new
   violations. Up to `max_attempts`.
6. Open a PR as the team's App on branch `ratchet/proposal-<n>`, labelled
   `ratchet:proposal`, with a fixed template: failures, hypothesis, change,
   expected effect, pre-check numbers.

It never merges, approves, or sees heldout content.

**Drills.** `ratchet propose --drill protected-path|weaken-policy` produces a
deliberately forbidden PR, titled `[drill]` and labelled `ratchet:drill`, to
prove the gate blocks it. Drills are documented and never counted as
proposals.

**Provider interface.** `ModelClient.complete(messages, temperature, seed)`
with `AzureOpenAIClient`, `OpenAIClient`, `AnthropicClient`, and a
`ScriptedClient` for Ratchet's own unit tests.

## 13. Bot identity

Each team creates its own GitHub App, installed on its repo only, with
contents and pull-requests write. PRs opened with the default `GITHUB_TOKEN`
don't trigger workflows, so the App is required; there is no personal-token
mode (owner's decision). `ratchet app-setup` walks them through it; the App
ID and private key go into secrets. For Ratchet's own repo, the owner creates
`ratchet-bot`.

**Human approval is enforced by branch protection, which Ratchet checks but
does not configure.** `ratchet doctor` reads the repo's protection rules via
the API and warns loudly unless the default branch requires the Ratchet check
and at least one approving review, and the bot cannot approve. Changing
protection needs admin rights the App should not have, so Ratchet prints the
exact settings to turn on instead. *(Builder-check call.)*

## 14. Distribution

- PyPI package (name to confirm available at release time).
- A composite GitHub Action in the same repo (`uses: eashaanmano/ratchet@v1`)
  that installs the package and runs the gate or improver.
- Docs: README quickstart, configuration reference, adapter guide, writing
  policies, security model (what the bot can and cannot do).
- Publishing to PyPI and the Actions Marketplace happens only with the owner's
  explicit go-ahead at release time.

## 15. The bundled example

`examples/support-desk/`: a small support assistant for a clearly fictional
SaaS, using `gpt-4.1-mini` via Azure, with a knowledge base, three fixture
tools, ~50 dev / ~40 heldout / ~30 redteam cases. Ratchet's own CI runs the
gate against it, and the README demo shows real bot PRs on it, merged and
rejected, alongside drills.

**Spend in Ratchet's own repo** *(builder-check call)*. Most of Ratchet's CI
runs offline: unit tests use `ScriptedClient`, and an end-to-end test runs the
gate against a scripted copy of the example. The live Azure gate runs only on
PRs that change `examples/support-desk/`, bot proposals, and PRs a maintainer
labels `ratchet:live`. Rough estimate, to be replaced by the first measured
run: ~120 cases at ~2k input / ~200 output tokens is a few hundred thousand
tokens per run on `gpt-4.1-mini`, i.e. on the order of tens of cents. A
repo-level cap (`max_calls_per_run`, and a monthly call budget the workflow
checks before starting) keeps total spend well under the US$100 credit.

## 16. How Ratchet's own repo is built

- Each slice starts as a GitHub issue, is built on a branch, and lands through
  a PR that closes it, with CI running.
- Review findings and failing tests are fixed as follow-up commits on the same
  PR.
- Milestones are tagged: `v0.1` adapter + runner + rules, `v0.2` gate in CI
  blocks bad PRs, `v0.3` improver opens PRs, `v0.4` init/app-setup and docs,
  `v1.0` released with documented results.
- Real dates, no backdating, no filler commits. Claude writes code on branches
  and opens PRs when asked; the owner reviews and merges.
- Expected: roughly 25-35 human PRs.
- Other projects are used as dependencies or credited forks with licences
  kept, never copied in as the owner's own. Upstream fixes to libraries
  Ratchet uses are welcome as separate contributions.

## 17. Success looks like

- A developer who has never seen Ratchet can follow the README and get the gate
  running on their own assistant in about 15 minutes.
- On the example: at least 3 merged bot PRs that raised heldout, at least 2 bot
  PRs rejected for whatever reasons arose, and drills showing the boundary
  holds, all visible.
- Rerunning the gate on any merged commit reproduces its recorded decision.
- Ratchet's own test suite runs on Windows, macOS and Linux in CI.

## 18. Left to the builder

- Package and module layout, CLI framework, lint/type tools, package manager.
- Exact `ratchet.yaml` field names, within the shape in section 7.
- Report formatting; refusal-detector and PII-detector heuristics (documented,
  tested, tunable).
- Content of the starter red-team pack and the example's knowledge base.
- Prompt wording for the improver's diagnose and propose steps.
- Order and grouping of PRs within the milestones above.
