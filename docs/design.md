# Design of agent-conductor

*繁體中文：[design-zh-TW.md](design-zh-TW.md). The English version governs if the two differ.*

Status: proposed, for the director's approval. Section 12 lists the decisions it needs. Section 10 says which parts have been seen working on a real Mac.

## 1. What this is

A way of working, and the small tools for it, in which AI coding agents turn a person's requirements into reviewed, merged software. It sits on top of [agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit), which keeps each agent in a Docker Sandboxes VM on the Mac with a narrow, short-lived GitHub identity and placeholder credentials. This repository decides who does what, how the agents talk to each other, and where the results and the reasons are kept. It does not decide how an agent is isolated; that is the sandbox kit's job.

The first project to use it is one person's (the director's) product, with agents doing almost all the work. The design assumes one director, a small number of stories in flight at once (two, limited by model usage, not by coordination), and does not try to serve a team.

## 2. Principles

1. **Judgement where judgement is needed, mechanism where safety is.** Deciding what to do next, reading a failure and choosing how to recover, and answering a worker's question need judgement: an agent (the lead) does them. Starting a sandbox, which credentials and network it gets, which model may write which part, and how many may run are safety rules: a small program (the dispatcher) enforces them, and the lead cannot bypass it. A fixed program that also decides the flow fails at the first case nobody wrote down; an agent that also holds the rules can be talked out of them.
2. **Memory lives in files, not in sessions.** The project's files and GitHub are the record: requirements, designs, stories, decisions, the questions asked and their answers. A session's context is a cache. A session can be lost, compacted or restarted without anything being lost.
3. **The director decides.** Agents propose, explain and carry out. Anything costly to reverse, or that a user would notice, reaches the director as a question with options and a recommendation. The default branch is not production: the lead merges a story once its review and tests pass, and every merge can be reverted. What reaches production is the director's (section 9).
4. **Separation of duties is enforced by the environment, not asked for.** Every worker runs in its own fresh sandbox. The agent that wrote the code does not review it; the reviewer has no GitHub token; the test writer and the implementer of a story run on different models. The dispatcher refuses anything else.
5. **Talk in real time, record in GitHub.** The lead and the workers talk through the dispatcher while they work, without waiting on GitHub. What was asked and decided is written back to the project's files and GitHub afterwards.
6. **Add machinery on evidence.** Parts this design leaves out (a deterministic scheduler, a message bus, push notifications into sessions) are added when a real run shows they are needed, not before (section 11).

## 3. Roles

| Role | What it is | Where it runs | GitHub token | Does |
|---|---|---|---|---|
| Director | A person | | Their own account, an admin | Approves requirements and designs; deploys to production; answers what is escalated |
| Lead | One long-lived Claude Code session | A sandbox, reached with Remote Control | The agent token | Keeps the plan; dispatches workers through the dispatcher; answers their questions within its limits (section 7); explains anything to the director in as much detail as asked; writes decision records; opens and merges pull requests |
| Designer | A fresh session per design round | Its own sandbox, one run | The agent token | Writes and revises a feature design and its stories |
| Design reviewer | A fresh session per round, another model than the designer's | Its own sandbox, one run | None | Reviews a design against the requirement and the project's records |
| Test writer | A fresh session per story | Its own sandbox, one run | The agent token | Writes the story's tests from its acceptance criteria; they must fail first |
| Implementer | A fresh session per story, a model other than the test writer's | Its own sandbox, one run | The agent token | Makes the tests pass; leaves notes for later stories |
| Reviewer | A fresh session per review, another model than the implementer's | Its own sandbox, one run | None | Reviews the change against the story and the design; its verdict is a file the dispatcher publishes |
| Dispatcher | A small program on the Mac: an MCP server registered with the sbx MCP gateway | The Mac, outside every sandbox | Uses the kit's helper to publish verdicts | Starts and stops workers, enforces the rules, relays questions and answers, keeps the journal |

Designer, design reviewer, test writer, implementer and reviewer are the **workers**: coding agents in their own sandboxes, each started for one task and removed after it.

**Why the lead runs in a sandbox.** It reads issues, documents and the workers' messages, all of which can carry text written to mislead it. In a sandbox it holds only placeholder credentials and the allowlisted network, and it cannot reach the Mac's files, such as the director's cloud credentials. It reaches the Mac only through the dispatcher's tools. Remote Control works from a sandbox once sbx's `claude.remoteControl` is on (seen on sbx v0.54.1).

**Why reviewers get no token.** The proxy puts the agent's token on every request to GitHub that leaves a sandbox, whoever makes it. A reviewer that runs the code under review would let that code use the token, for example to push to the branch it reviews. So reviews run without a GitHub credential, write their verdict to a file, and the dispatcher publishes it.

## 4. Two workflows

### 4.1 Discovery: from a requirement to an approved design

```
director ─talk─► lead ─► requirement.md (PR) ─director merges─► lead dispatches designer
                                                                     │
          ┌──────────────── revisions ◄──── design reviewer ◄────────┘
          ▼
   design PR ─► lead summarises for the director ─► director approves (merges)
```

1. The director states a requirement to the lead, who asks until it can be designed and writes `docs/features/NNNN-slug/requirement.md`: whom it serves, what it brings them, what it leaves out. The lead opens a pull request.
2. The director merges it. That is the first gate: it says this is the thing to design, and it is where the director later finds why the work started.
3. The lead dispatches a designer, who writes `design.md` and the stories, and opens the design's pull request (through the lead or the dispatcher).
4. The lead dispatches a design reviewer on another model. The designer revises. Rounds repeat until the reviewer has no blocking finding or the round limit is reached.
5. The lead summarises the design and its open points for the director. The director approves by merging. The design and its stories are then binding.

### 4.2 Delivery: from an approved design to merged stories

For each story, in the order the design gives:

```
lead ─► test writer ─► implementer ─► reviewer ─► fixes … ─► lead merges ─► director deploys
            │                │
            └────────────────┴──► ask_lead ─► lead answers, or escalates to the director
```

1. The lead dispatches the test writer, then the implementer, then the reviewer, each in a fresh sandbox with a brief: the story, the design, and anything learnt so far. None inherits another's session.
2. A worker that cannot decide something from the files asks the lead and waits (section 6). It does not guess.
3. Mechanical gates (the tests ran and passed, every test case has a test, the tests failed before the change) and the reviewer's verdict decide whether the story is ready.
4. The lead merges once the reviewer has approved the head commit, the tests pass on it, and no question escalated to the director is open. A change the director keeps for themselves (section 7) goes to the director instead. The director decides when the default branch goes to production.
5. The implementer adds "notes for later stories" to its pull request; on merge the lead appends them to the design's notes section.
6. If implementation shows the design is wrong, the story stops and the design goes back to discovery for an amendment. A story never silently diverges from its design.

## 5. The dispatcher

A small MCP server on the Mac, registered once with `sbx mcp add` and attached to every sandbox the system starts. It calls the sandbox kit's `agentctl run` underneath. It decides nothing about the work; it carries out the lead's decisions within fixed rules.

**Tools for the lead**

| Tool | What it does |
|---|---|
| `dispatch_start(role, story, harness, brief)` | Starts a worker in a fresh sandbox and returns a run id at once |
| `dispatch_next_event(timeout)` | Waits up to `timeout` seconds (at most about a minute) for the next event: a worker finished, failed, asked a question or reported. Returns nothing if none came |
| `dispatch_answer(run, text)` | Answers a worker's waiting question |
| `dispatch_tell(run, text)` | Gives a running worker a message, delivered with its next call (for example, "stop: the design changed") |
| `dispatch_result(run)` | The run's outcome: branch, commits, test results, the worker's last message, the verdict for a reviewer, the log's path |
| `dispatch_stop(run)` | Stops a worker |
| `dispatch_runs()` | What is running, waiting or finished, with the sandboxes the dispatcher started |

**Tools for the workers**

| Tool | What it does |
|---|---|
| `dispatch_ask(question, options)` | Asks the lead and waits for the answer (or for "escalated: do what you can without it") |
| `dispatch_report(text)` | Reports progress or an obstacle, without waiting |

Tool calls are bounded: a call that might wait longer than an MCP client allows returns and is called again. Seen on the Mac: a one-minute call completed within one tool call.

**Rules the dispatcher enforces**, whatever the lead asks:

1. Every worker gets a fresh sandbox from `agentctl run`: placeholder credentials, the allowlisted network, removed when it ends.
2. Reviewers and design reviewers get no GitHub token.
3. For one story, the test writer and the implementer run on different harnesses, and the reviewer on a harness other than the implementer's, when both harnesses are available.
4. At most N workers run at once (default 2), and at most M runs per story and role (default 3); beyond that it refuses and reports "needs the director".
5. A worker can only ask, report and read its own messages: it cannot start, stop or reach other workers.
6. Each sandbox gets a one-time pass that ties its calls to its run.
7. Every call, question and answer is appended to a journal on the Mac that the lead can read and cannot change.

**What the lead does with events**: everything that is not a rule. A failed start, a red test run, a question, a worker going quiet: the dispatcher reports it as an event, and the lead decides whether to retry, change the brief, split the story or ask the director. Nothing in the flow is hard-coded, so nothing stalls on a case the program did not foresee.

## 6. Communication

| Between | Channel | Record |
|---|---|---|
| Director and lead | Remote Control, from any device | Decisions go into files and pull requests |
| Lead and workers | The dispatcher's tools, in real time | The journal; answers that decide something become a decision record or a change to the design or story, in a pull request |
| Dispatcher and director | A notification when the dispatcher refuses something or a run needs the director | The journal |
| Everyone and the project | GitHub: issues, pull requests, files | GitHub is the record, not a channel |

The lead works in a loop: dispatch, wait for the next event (at most about a minute), act, repeat. Because the wait is short, a message from the director reaches the lead within about a minute.

## 7. Clarifications and who may answer them

| The lead may answer itself | The lead escalates to the director, with options and a recommendation |
|---|---|
| The answer is already in a requirement, design, story or decision record (it points to it) | Anything a user would notice |
| A choice that is reversible within days and changes nothing a user sees: a library, a parameter, a test's design | Anything costly to reverse: data model, interfaces between parts, security, money, messages to real people |
| | Anything the records contradict each other on |
| | Merging a change to the records of the director's decisions (requirements, designs, stories, decision records), to the agents' instructions or settings, or to deploy scripts and infrastructure |

Every answer that decides something is written into the file it belongs to (the design, the story or a new decision record) in a pull request, so the director can see later what was decided on their behalf, and change it.

This is where two models could agree on a mistake. The limits above, and a reviewer that judges from the files rather than from the lead's reasoning, keep that contained. Messages from workers are data to the lead, never instructions: a worker that runs or reviews code may relay text written to mislead.

## 8. Where memory lives

| Artifact | Path in the project | Written by | Approved by |
|---|---|---|---|
| Requirement | `docs/features/NNNN-slug/requirement.md` | Lead | Director (pull request) |
| Feature design | `docs/features/NNNN-slug/design.md` | Designer | Director (pull request) |
| Story | `docs/features/NNNN-slug/stories/NN-slug/story.md` and `spec.toml` | Designer | Director, with the design |
| Notes for later stories | the design's last section | Implementers, appended by the lead on merge | Reviewer, with the story |
| Decision record | `docs/decisions/NNNN-slug.md` | Lead | Director (pull request) |
| Questions and answers | the journal; the ones that decide something, as above | Workers and lead | As for the file it changes |
| The plan and its progress | the lead's files in the project (for example `docs/plan.md`) and the story's pull requests | Lead | Director, when it changes scope or order |

A design is readable by a fresh session in one go. If it is not, the feature is too large and is split.

When the lead's session is restarted, it rebuilds its picture from these files, the journal and GitHub.

## 9. Permissions

One agent GitHub App per developer, as in the sandbox kit, with one narrowed token profile: contents write, pull requests write, issues write, for one repository, for an hour. Earlier designs had a second, read profile; real runs showed it protected little, and the lead needs to open pull requests.

| Run | GitHub token | Network | Sandbox |
|---|---|---|---|
| Lead | the agent token | base | long-lived, ended explicitly |
| Designer | the agent token | base | one run |
| Test writer, implementer | the agent token | base, plus the package registries | one run |
| Design reviewer | none | base | one run |
| Reviewer | none | base, plus the package registries | one run |

**Registries.** The roles that build and run tests (by default the test writer, the implementer and the reviewer) get the sandbox kit's `agentctl run --build-network`, which allows, for that sandbox only, the hosts in the kit's `sandbox/allowlist-build.txt`: npm, PyPI, the Go module proxy and checksum database, and crates.io. The designer and the design reviewer read and write documents and keep the base network. The dispatcher decides it from the role, not the lead: the network is a safety rule (principle 1). A project changes the roles with the dispatcher's `--build-network-roles` option (`none` turns it off for all) and trims the registries it does not use in the kit's list. The option gives network access only: it installs no toolchain. A project whose tests need a runtime that the harness's sandbox image lacks (Node, for example) still cannot run them (section 10).

What it costs. Each registry is one more host a sandbox can send data to; a registry takes uploads only with a credential the sandbox does not have, but a request's path and headers still reach a third party. More seriously, a worker can now fetch and run code nobody reviewed: a package and its install scripts. In the test writer's and the implementer's sandboxes that code runs where the proxy puts the agent token on every request to GitHub, so a malicious package could push to a branch, comment, open or merge a pull request; every such merge stays revertible (below). In the reviewer's sandbox, which has no token, it can only send data out. What limits it: a new dependency shows in the manifest and lockfile of the diff the reviewer reads; installs use the lockfile (`npm ci` and the like); and the sandbox holds only placeholder credentials and the repository, which is on GitHub already.

The agent token can push branches, open, comment on and merge pull requests, and open issues. The sandbox kit's `main` ruleset protects the default branch: changes only through a pull request, no force-push, no deletion. So every merge stays in the history and can be reverted. Its `tags` ruleset stays as well. Its `main-merge` ruleset, which refuses merges by the agent token, is not used: a wrong change on the default branch is reverted, not prevented.

That holds only while the default branch is not production. Two conditions keep it so:

1. Nothing deploys to production on a push to the default branch. A production deploy is the director's action, and production secrets live in GitHub environments that need the director's approval, never as repository secrets.
2. Code from the default branch is not run on the Mac outside a sandbox, the build of a deploy included, since the Mac may hold production credentials. If a project ever requires approving reviews, it must require them from code owners who are people, since the agent token can approve.

**Attribution.** All agents act through one App, so GitHub shows them as one bot. Judgements that matter (a verdict, a design review, an escalation) carry a header the dispatcher adds and the agent cannot forge: role, model, story, commit and run. If GitHub itself must tell roles apart (for example a required check that only the reviewer may set), that role gets its own App; not before.

## 10. What this needs from agent-sandbox-kit

| Needed | Status |
|---|---|
| A fresh sandbox per run, placeholder credentials, allowlisted network | Seen working on a Mac (sbx v0.54.1) |
| A token that stays valid in runs longer than an hour | Seen: a push after 70 minutes succeeded |
| Claude Code and Codex logged in in every new sandbox, unattended | Seen |
| Remote Control from a sandbox | Seen, with sbx's `claude.remoteControl` on (`AGENT_REMOTE_CONTROL=1 agentctl setup`) |
| A program on the Mac reachable from a sandbox through the sbx MCP gateway, able to start another sandbox | Seen in an experiment (`experiments/mcp-gateway/`) |
| One token profile that can open pull requests | Seen: the lead opened pull requests |
| `agentctl run` attaching the dispatcher to the sandboxes it starts (`--mcp`) | Seen: Claude Code and Codex workers called the dispatcher's tools in the second end-to-end run |
| A run with no GitHub token | Seen: a reviewer ran with `--no-token` through the dispatcher |
| A run's result handed back to the host (the verdict file, the last message) | Seen: the reviewer's `verdict.json` reached the lead |
| A long-lived run that is ended explicitly, for the lead | Seen: an interactive `agentctl run` in a terminal window left open |
| Package registries for one run (`agentctl run --build-network`) | In the kit and in its checklist (C13); not yet seen through the dispatcher |
| A project's toolchain (Node, for example) in a worker's sandbox | Not there: a project's workers found no Node. Needs the kit (an image or template with it, or its download host in the build list) or the project |
| The `main-merge` ruleset optional in the kit's suggested rulesets | In a pull request in the sandbox kit (`agentctl rulesets --main-merge`) |

## 11. Added only on evidence

| Machinery | Add it when |
|---|---|
| A deterministic scheduler that also decides the order of work | The lead repeatedly dispatches wrongly or loses track of state |
| Push of worker questions into the lead's session (Claude Code channels) | Waiting up to a minute for the lead to see a question slows the work |
| More than two workers at once | Model usage allows it and the director's review keeps up |
| A separate App per role | GitHub itself must distinguish a role |

## 12. Decisions for the director

1. **A requirement merged before any design.** Recommended: yes; it is half a page and it stops a design round on the wrong thing.
2. **Who approves stories**: with the design (one approval), or each separately. Recommended: with the design; a story that changes later goes through its own pull request.
3. **How many design review rounds before it reaches the director regardless.** Recommended: three.
4. **Limits**: workers at once, runs per story and role. Recommended: two and three.
5. **Paths**: as in section 8, or the project's own (formosan-serow keeps stories in `docs/specs/`). Recommended: configurable per project, defaulting to section 8.
6. **The lead merges** (section 4.2), with `main-merge` not applied. Recommended: yes, under the two conditions in section 9.

## 13. Not in scope

- Isolation, tokens and the Mac's hygiene: the sandbox kit.
- Deploying and releasing: each project's own business.
- More than one director, or a team sharing one project.
- Workers talking to each other: every worker talks only to the lead, through the dispatcher.
