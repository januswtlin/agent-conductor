# Design of agent-conductor

*繁體中文：[design-zh-TW.md](design-zh-TW.md). The English version governs if the two differ.*

Status: proposed, for the director's approval. Section 13 lists the decisions it needs. Section 11 says which parts have been seen working on a real Mac.

## 1. What this is

A way of working, and the small tools for it, in which AI coding agents turn a person's requirements into reviewed, merged software. It sits on top of [agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit), which keeps each agent in a Docker Sandboxes VM on the Mac with a narrow, short-lived GitHub identity and placeholder credentials. This repository decides who does what, how the agents talk to each other, and where the results and the reasons are kept. It does not decide how an agent is isolated; that is the sandbox kit's job.

The first project to use it is one person's (the director's) product, with agents doing almost all the work. The design assumes one director, a small number of stories in flight at once (two, limited by model usage, not by coordination), and does not try to serve a team.

## 2. Principles

1. **Judgement where judgement is needed, mechanism where safety is.** Deciding what to do next, reading a failure and choosing how to recover, and answering a worker's question need judgement: an agent (the lead) does them. Starting a sandbox, which credentials and network it gets, which model may write which part, and how many may run are safety rules: a small program (the dispatcher) enforces them, and the lead cannot bypass it. A fixed program that also decides the flow fails at the first case nobody wrote down; an agent that also holds the rules can be talked out of them.
2. **Memory lives in files, not in sessions.** The project's files and GitHub are the record: requirements, designs, stories, decisions, the questions asked and their answers. A session's context is a cache. A session can be lost, compacted or restarted without anything being lost.
3. **The director decides, and the director's attention is the scarcest resource.** Agents propose, explain and carry out. Anything costly to reverse, or that a user would notice, reaches the director as a question with options and a recommendation. The director approves requirements, designs and stories, and sets how much risk may merge without them. A change merges without the director only within that policy, on evidence the dispatcher checks itself (section 10); the rest waits for the director.
4. **Separation of duties is enforced by the environment, not asked for.** Every worker runs in its own fresh sandbox. The agent that wrote the code does not review it; the reviewer has no GitHub token; the test writer and the implementer of a story run on different models. The dispatcher refuses anything else.
5. **Talk in real time, record in GitHub.** The lead and the workers talk through the dispatcher while they work, without waiting on GitHub. What was asked and decided is written back to the project's files and GitHub afterwards.
6. **Add machinery on evidence.** Parts this design leaves out (a deterministic scheduler, a message bus, push notifications into sessions) are added when a real run shows they are needed, not before (section 12).

## 3. Roles

| Role | What it is | Where it runs | GitHub token | Does |
|---|---|---|---|---|
| Director | A person | | Their own account, an admin | Approves requirements, designs and stories; sets the risk policy; merges what the policy reserves for them; answers what is escalated |
| Lead | One long-lived Claude Code session | A sandbox, reached with Remote Control | The agent token | Keeps the plan; dispatches workers through the dispatcher; answers their questions within its limits (section 7); explains anything to the director in as much detail as asked; writes decision records; opens pull requests |
| Designer | A fresh session per design round | Its own sandbox, one run | The agent token | Writes and revises a feature design and its stories |
| Design reviewer | A fresh session per round, another model than the designer's | Its own sandbox, one run | None | Reviews a design against the requirement and the project's records |
| Test writer | A fresh session per story | Its own sandbox, one run | The agent token | Writes the story's tests from its acceptance criteria; they must fail first |
| Implementer | A fresh session per story, a model other than the test writer's | Its own sandbox, one run | The agent token | Makes the tests pass; leaves notes for later stories |
| Reviewer | A fresh session per review, another model than the implementer's | Its own sandbox, one run | None | Reviews the change against the story and the design; judges its risk; its verdict is a file the dispatcher publishes |
| Challenger | A fresh session per change that needs strong evidence (section 10), a model other than the implementer's | Its own sandbox, one run | None | Looks for what the reviewer missed: findings only, ranked; judges risk like a reviewer |
| Verification run | No agent: the project's test commands in a fresh sandbox | Its own sandbox, one run | None | Runs the tests at an exact commit and records the commit, commands, exit codes and output, as evidence for a merge |
| Dispatcher | A small program on the Mac: an MCP server registered with the sbx MCP gateway | The Mac, outside every sandbox | Holds the merger App's key; uses the kit's helper to publish verdicts | Starts and stops workers, enforces the rules, relays questions and answers, computes a change's risk class, merges what the policy allows, keeps the journal |

Designer, design reviewer, test writer, implementer, reviewer and challenger are the **workers**: coding agents in their own sandboxes, each started for one task and removed after it.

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
lead ─► test writer ─► implementer ─► reviewer (─► challenger) ─► fixes … ─► lead asks to merge ─► dispatcher merges, or the director
            │                │
            └────────────────┴──► ask_lead ─► lead answers, or escalates to the director
```

1. The lead dispatches the test writer, then the implementer, then the reviewer, each in a fresh sandbox with a brief: the story, the design, and anything learnt so far. None inherits another's session.
2. A worker that cannot decide something from the files asks the lead and waits (section 6). It does not guess.
3. Mechanical gates (the tests ran and passed, every test case has a test, the tests failed before the change) and the reviewer's verdict decide whether the story is ready.
4. The lead asks the dispatcher to merge. The dispatcher computes the change's risk class (section 10), checks the evidence that class needs, and merges it, or hands it to the director with the reasons.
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
| `dispatch_merge(pr, to_director)` | Asks to merge a pull request. Returns the risk class, the reasons and the evidence still missing; merges when the policy allows it; with `to_director`, hands it to the director whatever the class |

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
8. A pull request merges only through `dispatch_merge`, under the risk policy on the default branch (section 10). Neither the lead nor a worker can lower a change's class.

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
| Designer, test writer, implementer | the agent token | base, plus registries when it builds | one run |
| Design reviewer, reviewer, challenger | none | base, plus registries when it runs tests | one run |
| Verification run | none | base, plus registries when it builds | one run |
| Dispatcher (on the Mac) | the merger App's token, minted per merge | the Mac's | none |

The agent token can push branches, open and comment on pull requests and issues. It cannot merge into the default branch or touch tags: the sandbox kit's `main-merge` and `tags` rulesets refuse it (seen: HTTP 405 for a merge through the API). Those rulesets stay. Merging is the director's, or the dispatcher's through a second App, the merger, that `main-merge` lets through (section 10.6). If a project ever requires approving reviews, it must require them from code owners who are people, since the agent token can approve.

**Attribution.** All agents act through one App, so GitHub shows them as one bot. Judgements that matter (a verdict, a design review, an escalation, a merge decision) are posted by the dispatcher as the merger App, which no agent can act as: role, model, story, commit, run, and for a merge the risk class and its evidence. If GitHub itself must tell roles apart (for example a required check that only the reviewer may set), that role gets its own App; not before.

## 10. Merging by risk

The director's attention is the scarcest resource in this design. Before a project has real users, the director cannot review every pull request; after it has them, the core of the product is protected mainly by tests that run before a change reaches users (a prelive environment, end-to-end and regression suites). So the director's review is kept for what neither a model nor a test can be trusted to catch: effects that cannot be undone on real people and their data, and the gates themselves. Everything else merges on evidence.

### 10.1 Who decides what

| Who | Decides | Cannot |
|---|---|---|
| Director | The risk policy and the project's phase (both in a file on the default branch); each story's risk, when approving it; every change of the director class | |
| Reviewer, challenger | The class of a change, within the policy: each verdict gives a class and its reasons | Move a change out of a class the rules give it |
| Lead | When to ask for a merge; sending any change to the director | Lower a class; merge by any other means (the rulesets refuse its token) |
| Dispatcher | The class the rules give; whether the evidence that class needs is there; the merge | Judge what the rules do not say: that is left to the models above, and to the director |

A change's class is the strictest of: the rules' class, the story's risk, each verdict's class, and the lead's request. A model can raise a class and never lower one. This keeps judgement where judgement is needed (principle 1): the models see what a path list cannot, such as a three-line change to a fee calculation in a utility file, or a documentation change that rewrites an approved decision. And the party that wants the change merged, or that reads text written to mislead it, cannot talk a change below the rules.

### 10.2 The project's phase

The same change carries different risk before and after real users: before, a wrong migration is redone from scratch; after, it changes a real member's data. The policy names the phase, and only the director changes it:

- **prelive**: no real users, no real money, no messages to real people. Everything can be redone.
- **live**: from the first real user on.

### 10.3 Classes

| Class | What falls in it | What it needs to merge |
|---|---|---|
| Director | Always: production credentials or secrets; the gates themselves (the risk policy, the rulesets, the workflows, the dispatcher's settings, the agents' instruction files, the list of gate test suites); the records of the director's decisions (requirements, designs, stories, decision records), including a change that only marks one approved. In the live phase also: a migration that runs on real data, a change that moves money or sends messages to real people, and a change that removes or weakens a gate test (an end-to-end or regression test listed in the policy). Also: a story the director marked so, a verdict or the lead that sends it there, an unresolved blocking finding, a question escalated to the director and not answered, and a story over its run limits | The director merges |
| Strong evidence | Paths and patterns the policy lists as sensitive (for formosan-serow: sign-in, tenant scoping, the booking and ledger write, money records; in the prelive phase, migrations); a new or changed dependency; a diff over the policy's size; a story marked sensitive; a change to a story's tests after the test writer's commit | Everything Standard needs, and a challenger on a model other than the implementer's with no blocking finding |
| Standard | Any other change to code or tests | A reviewer on a model other than the implementer's approves with no blocking finding; the verification run passes at the head commit; the story's tests failed at the test writer's commit (fail-first) |
| Documentation | Only documents that record no decision of the director's (guides, notes, comments) | A reviewer approves |

The dispatcher works out the rules' class from the pull request's diff against the default branch: the files, their size, and patterns in the added lines that the policy lists. It reads the policy from the default branch, never from the pull request, so a change cannot alter the rules that judge it, and a change to the policy is itself of the director class.

### 10.4 Evidence the dispatcher produces itself

An agent's report is not evidence: in the second end-to-end run, a reviewer reported its verdict without the test run its brief asked for. So for a merge the dispatcher produces the evidence itself:

- **Verification run.** A fresh sandbox without a GitHub token, at the pull request's head commit, runs the test commands the policy lists (the story's tests, and the gate suites the phase requires). The runner records the commit, each command, its exit code and the end of its output.
- **Fail-first.** The same run at the test writer's commit: the story's tests must fail there.
- **Verdicts tied to the commit.** A reviewer's or challenger's verdict names the commit it reviewed and its class with reasons; one about an older commit does not count.
- **The commit at merge.** The dispatcher merges only the commit its evidence is about (GitHub's merge with the expected head SHA); if the branch has moved, it starts over.

### 10.5 Deploying is separate from merging

Where a project deploys its default branch to users on every merge, an automatic merge is an automatic deploy. In the live phase, the policy therefore states how the project deploys, and the dispatcher merges classes other than Documentation on its own only if a merge reaches a prelive environment, where the gate suites run, before any change reaches users. Promoting to live is the project's business (section 14); it can be automatic too, when the gate suites pass and no change of the director class is in it.

### 10.6 How the dispatcher merges

A second GitHub App, the **merger**, separate from the agent App: contents write and pull requests write on the project's repository. Its private key is kept on the Mac in the dispatcher's settings, readable by the director's account only, never mounted in or sent to a sandbox. It is added as a bypass actor to the `main-merge` ruleset, which keeps refusing the agent token. The `main` ruleset (changes only through a pull request) stays without bypass, so the merger too can only merge a pull request. Where a project requires code owner approval for some paths, those paths still need a person's approval, a second lock on the director class.

When the lead calls `dispatch_merge`, the dispatcher computes the class, checks the evidence, and then either merges with a token minted for that merge, or hands the pull request to the director: it labels it, comments the class, the reasons and the evidence as the merger App, and notifies the director. Every decision, merged or not, goes into the journal.

### 10.7 Starting in shadow mode, then sampling

- **Shadow mode first.** The policy's `auto_merge` lists the classes the dispatcher may merge on its own; it starts empty. Until then the dispatcher does everything but the merge: it comments what it would have done, and the director merges. The journal records both, so the agreement between the dispatcher and the director can be counted.
- **Opening a class.** The director adds a class to `auto_merge` when the dispatcher has not called a change lower than the director would have, over the number of pull requests the policy names.
- **Sampling.** Once a class is open, the dispatcher picks a share of its automatic merges, at random, for the director to read at the sprint review, tests included. A change that should have been of a stricter class tightens the policy (a path, a pattern, a story's risk), in a pull request of the director class.

### 10.8 What this does not remove

- A change that the rules and every model all place too low merges. Shadow mode measures how often; sampling finds it afterwards; the prelive environment and its tests stand between it and users.
- In the live phase the gate suites are the main protection, and agents write them too. What keeps them honest: the test writer and the implementer run on different models, the tests come from acceptance criteria the director approved, fail-first is checked by the dispatcher, a change that weakens a gate test goes to the director, and sampling reads tests as well as code.
- The dispatcher runs as the director on the Mac and now holds a key that can merge. Its code and settings are of the director class, and the merger App can do nothing else: no administration, no workflows, no secrets.

## 11. What this needs from agent-sandbox-kit

| Needed | Status |
|---|---|
| A fresh sandbox per run, placeholder credentials, allowlisted network | Seen working on a Mac (sbx v0.54.1) |
| A token that stays valid in runs longer than an hour | Seen: a push after 70 minutes succeeded |
| Claude Code and Codex logged in in every new sandbox, unattended | Seen |
| Remote Control from a sandbox | Seen, with sbx's `claude.remoteControl` on (`AGENT_REMOTE_CONTROL=1 agentctl setup`) |
| A program on the Mac reachable from a sandbox through the sbx MCP gateway, able to start another sandbox | Seen in an experiment (`experiments/mcp-gateway/`) |
| One token profile that can open pull requests | Done in the sandbox kit; seen: the lead opened pull requests |
| `agentctl run` attaching the dispatcher to the sandboxes it starts (`--mcp`) | Seen: Claude Code and Codex workers called the dispatcher's tools in the second end-to-end run |
| A run with no GitHub token | Seen: a reviewer ran with `--no-token` through the dispatcher |
| A run's result handed back to the host (the verdict file, the last message) | Seen: the reviewer's `verdict.json` reached the lead |
| A long-lived run that is ended explicitly, for the lead | Seen: an interactive `agentctl run` in a terminal window left open |
| A run that executes fixed commands with no agent, for the verification run (section 10.4) | To do |
| A token minted on the host for a second App, the merger, never passed to a sandbox | To do: the kit's token helper with a second key |

## 12. Added only on evidence

| Machinery | Add it when |
|---|---|
| A deterministic scheduler that also decides the order of work | The lead repeatedly dispatches wrongly or loses track of state |
| Push of worker questions into the lead's session (Claude Code channels) | Waiting up to a minute for the lead to see a question slows the work |
| More than two workers at once | Model usage allows it and the director's review keeps up |
| A separate App per role | GitHub itself must distinguish a role (the merger App, section 10.6, is not a role: it is the dispatcher's own) |

## 13. Decisions for the director

1. **A requirement merged before any design.** Recommended: yes; it is half a page and it stops a design round on the wrong thing.
2. **Who approves stories**: with the design (one approval), or each separately. Recommended: with the design; a story that changes later goes through its own pull request.
3. **How many design review rounds before it reaches the director regardless.** Recommended: three.
4. **Limits**: workers at once, runs per story and role. Recommended: two and three.
5. **Paths**: as in section 8, or the project's own (formosan-serow keeps stories in `docs/specs/`). Recommended: configurable per project, defaulting to section 8.
6. **Merging by risk (section 10)**: whether the dispatcher may merge at all, under the classes there. Recommended: yes, starting in shadow mode with `auto_merge` empty.
7. **When a class opens**: after how many pull requests without the dispatcher placing a change lower than the director would have. Recommended: ten for Documentation and Standard, twenty for Strong evidence.
8. **Sampling**: what share of automatic merges the director reads. Recommended: one in five, and at least two per sprint review.
9. **A challenger on every Strong evidence change**, or once per sprint on the increment as formosan-serow does today. Recommended: on every such change; it is the price of not asking the director.
10. **formosan-serow's deploy**: `deploy.sh` deploys the default branch, so before its live phase a merge must reach prelive first and promotion to live become a step of its own (section 10.5). Recommended: do this before the first real member. Until it is done, in the live phase the dispatcher merges only Documentation on its own (section 10.5).
11. **The merger App** as a second App (recommended), or the director's own token on the dispatcher (simpler, but a token that can do everything the director can).

## 14. Not in scope

- Isolation, tokens and the Mac's hygiene: the sandbox kit.
- Deploying and releasing: each project's own business.
- More than one director, or a team sharing one project.
- Workers talking to each other: every worker talks only to the lead, through the dispatcher.
