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
| Reviewer | A fresh session per review, another model than the implementer's | Its own sandbox, one run | None | Reviews the change against the story and the design, without running it; judges its risk; its verdict is a file the dispatcher reads back |
| Challenger | A fresh session per change that needs strong evidence (section 10), a model other than the implementer's | Its own sandbox, one run | None | Looks for what the reviewer missed, without running the code: findings only, ranked; judges risk like a reviewer |
| Verification run | No agent: the project's test commands in a fresh sandbox | Its own sandbox, one run | None | Runs the tests at an exact commit and records the commit, commands, exit codes and output, as evidence for a merge |
| Dispatcher | A small program on the Mac: an MCP server registered with the sbx MCP gateway | The Mac, outside every sandbox | Holds the merger App's key | Starts and stops workers, enforces the rules, relays questions and answers, computes a change's risk class, merges what the policy allows, keeps the journal |

Designer, design reviewer, test writer, implementer, reviewer and challenger are the **workers**: coding agents in their own sandboxes, each started for one task and removed after it.

**Why the lead runs in a sandbox.** It reads issues, documents and the workers' messages, all of which can carry text written to mislead it. In a sandbox it holds only placeholder credentials and the allowlisted network, and it cannot reach the Mac's files, such as the director's cloud credentials. It reaches the Mac only through the dispatcher's tools. Remote Control works from a sandbox once sbx's `claude.remoteControl` is on (seen on sbx v0.54.1).

**Why reviewers get no token.** The proxy puts the agent's token on every request to GitHub that leaves a sandbox, whoever makes it. Code run in a reviewer's sandbox would use the token, for example to push to the branch it reviews. So reviews run without a GitHub credential and write their verdict to a file the dispatcher reads back. Reviewers also do not run the code under review: the verification run does (section 10.4), so that code cannot change a verdict either.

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
5. The implementer adds "notes for later stories" to its pull request; on merge the lead appends them to the feature's `notes.md`, a file of its own so that notes do not change the approved design.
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
8. An agent's pull request merges only through `dispatch_merge`, under the risk policy on the default branch (section 10), or by the director. Neither the lead nor a worker can lower a change's class.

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
| Notes for later stories | `docs/features/NNNN-slug/notes.md` | Implementers, appended by the lead on merge | Reviewer, with the story |
| Decision record | `docs/decisions/NNNN-slug.md` | Lead | Director (pull request) |
| Questions and answers | the journal; the ones that decide something, as above | Workers and lead | As for the file it changes |
| The plan and its progress | the lead's files in the project (for example `docs/plan.md`) and the story's pull requests | Lead | Director, when it changes scope or order (reviewers say whether it does, section 10.3) |

A design is readable by a fresh session in one go. If it is not, the feature is too large and is split.

When the lead's session is restarted, it rebuilds its picture from these files, the journal and GitHub.

## 9. Permissions

One agent GitHub App per developer, as in the sandbox kit, with one narrowed token profile: contents write, pull requests write, issues write, for one repository, for an hour. Earlier designs had a second, read profile; real runs showed it protected little, and the lead needs to open pull requests.

| Run | GitHub token | Network | Sandbox |
|---|---|---|---|
| Lead | the agent token | base | long-lived, ended explicitly |
| Designer, test writer, implementer | the agent token | base, plus registries when it builds | one run |
| Design reviewer, reviewer, challenger | none | base | one run |
| Verification run | none | base, plus registries when it builds | one run |
| Dispatcher (on the Mac) | the merger App's token, minted per merge | the Mac's | none |

The agent token can push branches, open and comment on pull requests and issues. It cannot merge into the default branch or touch tags: the sandbox kit's `main-merge` and `tags` rulesets refuse it (seen: HTTP 405 for a merge through the API). Those rulesets stay. Merging is the director's, or the dispatcher's through a second App, the merger, that `main-merge` lets through (section 10.6). If a project ever requires approving reviews, it must require them from code owners who are people, since the agent token can approve.

**Attribution.** All agents act through one App, so GitHub shows them as one bot. Merge decisions, and the verdicts they rest on, are posted by the dispatcher as the merger App, which no agent can act as: role, harness, story, commit, run, the risk class and its evidence. Other judgements (a design review, an escalation) are quoted by the lead, who says where they came from. If GitHub itself must tell roles apart (for example a required check that only the reviewer may set), that role gets its own App; not before.

## 10. Merging by risk

The director's attention is the scarcest resource in this design. Before a project has real users, the director cannot review every pull request; after it has them, the core of the product is protected mainly by tests that run before a change reaches users (a prelive environment, end-to-end and regression suites). So the director's review is kept for what neither a model nor a test can be trusted to catch: effects that cannot be undone on real people, their data or the project's infrastructure, and the gates themselves. Everything else merges on evidence.

### 10.1 Who decides what

| Who | Decides | Cannot |
|---|---|---|
| Director | The risk policy and the project's phase (both in a file on the default branch); each story's risk, when approving it; every change of the director class | |
| Reviewer, challenger | Whether to raise a change's class: each verdict gives a class and its reasons | Lower a class |
| Lead | When to ask for a merge; sending any change to the director | Lower a class; choose which verdicts count; merge by any other means (the rulesets refuse its token) |
| Dispatcher | The class the rules give; whether the evidence that class needs is there; the merge | Judge what the rules do not say: that is left to the models above, and to the director |

A pull request's class is the strictest of: the rules' class, the story's risk, the lead's request, and every verdict any reviewer or challenger has given on that pull request, at any commit. Approvals expire with a new commit; classes and blocking findings do not. A blocking finding stays open until a later verdict names it as resolved. A reviewer or challenger run that was stopped, failed, or ended without a valid verdict counts as a blocking finding. So a model can raise a class and never lower one, and the lead cannot shop for a calmer verdict.

This keeps judgement where judgement is needed (principle 1): the models see what a path list cannot, such as a three-line change to a fee calculation in a utility file, or a note that states a decision the director never made. And the party that wants the change merged, or that reads text written to mislead it, cannot talk a change below the rules.

### 10.2 The project's phase

The same change carries different risk before and after real users: before, a wrong migration is redone from scratch; after, it changes a real member's data. The policy names the phase, and only the director changes it:

- **prelive**: no real users, no real money, no messages to real people. Everything in the product can be redone.
- **live**: from the first real user on.

### 10.3 Classes

| Class | What falls in it | What it needs to merge |
|---|---|---|
| Director | Always: production credentials or secrets; deploy scripts, infrastructure code, and anything that runs on the Mac or with production credentials (paths the policy lists); the gates themselves (the risk policy, `CODEOWNERS`, the rulesets, `.github/`, the dispatcher's settings, the agents' instruction and settings files, the list of gate test suites); the records of the director's decisions (requirements, designs, stories, decision records), including a change that only marks one approved; a document that states a decision or tells agents what to do; a gate test id on the default branch that is missing at the head. In the live phase also: a migration that runs on real data, a change that moves money or sends messages to real people, and a change to test infrastructure. Also: a story the director marked so, a verdict or the lead that sends it there, an open blocking finding, a question escalated to the director and not answered, a story over its run limits, and a change whose evidence cannot meet the conditions in 10.4 | The director merges |
| Strong evidence | Paths and patterns the policy lists as sensitive (for formosan-serow: sign-in, tenant scoping, the booking and ledger write, money records; in the prelive phase, migrations); a new or changed dependency; in the prelive phase, test infrastructure (runner configuration, setup files, package scripts, the gate suites' helpers); a diff over the policy's size, for the pull request or for the story so far; a story marked sensitive; a change to a story's tests after the test writer's commit; any file the dispatcher cannot read as a plain text diff (see below) | Everything Standard needs, and a challenger on a harness other than the implementer's with no blocking finding |
| Standard | Any other change to code or tests, comments in code included | A reviewer on a harness other than the implementer's approves with no blocking finding; the verification run passes at the head commit; fail-first holds (10.4) |
| Documentation | Plain `.md` files in directories the policy lists, and nothing else | A reviewer approves |

The dispatcher computes the rules' class itself, on its own mirror, from the diff between the head and its merge base with the current default branch, never from GitHub's file list, which is truncated for large pull requests. Paths are matched on old and new names, so a rename out of a sensitive directory still counts; patterns are matched on added and removed lines, so deleting a tenant filter counts. A file without a text diff (binary, too large), a symlink, a submodule or a mode change is Strong evidence at least. The policy is read from the default branch, never from the pull request, so a change cannot alter the rules that judge it.

Whether a document states a decision or tells agents what to do, and whether a change to a plan changes scope or order, cannot be read from paths. Reviewers are asked for it in every verdict, and a yes is the director class.

### 10.4 Evidence the dispatcher produces itself

An agent's report is not evidence: in the second end-to-end run, a reviewer reported its verdict without the test run its brief asked for. Nor is a file an agent writes about its own work. So the dispatcher produces the evidence for a merge itself:

- **Provenance.** When a run that holds a token ends, the dispatcher fetches its branch and records the head SHA. `dispatch_merge` requires that the pull request's head is the SHA the story's last implementer run left, that the test writer's recorded SHA is an ancestor of it, and that nothing was pushed since. Commits from anyone else, the lead included, make the change of the director class.
- **Runs on a commit the dispatcher chose.** A reviewer, challenger or verification run is started by the dispatcher on a pull request and a SHA it fetched itself. A verdict is about that SHA, whatever the verdict file says.
- **Reviewers do not run the code.** Reviewers and challengers read; their network is the base allowlist only. Running the code is the verification run's job, so code under review cannot write or change a verdict.
- **Verification run.** A fresh sandbox without a GitHub token and without an agent, at the head SHA, runs the test commands the policy lists (the story's tests, and the gate suites the phase requires). The exit codes are taken from the host's view of the run, never from a file in the VM.
- **Fail-first.** The story's tests are the files the test writer's recorded commit changed. Each test case id in the story (read from the default branch) must fail at that commit and pass at the head, checked from a test report the host parses. A syntax error or a missing import fails the check, not passes it.
- **Separation.** If the run that would provide a piece of evidence cannot be on a harness other than the implementer's (for example one harness is out of usage), the change is of the director class. Two models of the same family (Sonnet and Opus) are not another harness.

### 10.5 Deploying is separate from merging

Where a project deploys its default branch to users on every merge, an automatic merge is an automatic deploy. In the live phase, the policy therefore states how the project deploys, and the dispatcher merges classes other than Documentation on its own only if a merge reaches a prelive environment, where the gate suites run, before any change reaches users. Promoting to live is the project's business (section 14); it can be automatic too, when the gate suites pass and no change of the director class is in it.

Builds and deploys run agent-written code. Where they run on the Mac, which may hold production credentials, an automatic merge runs that code there at the next deploy. So the policy also states where the build runs, and until it runs in a sandbox, deploy scripts, build scripts and package lifecycle scripts are of the director class (10.3) in either phase.

### 10.6 How the dispatcher merges

A second GitHub App, the **merger**, separate from the agent App: contents write and pull requests write on the project's repository, nothing else (no administration, no workflows, no secrets). Its private key is kept on the Mac in the dispatcher's settings, readable by the director's account only, never mounted in or sent to a sandbox; a token is minted for each merge.

On GitHub:

- The merger is added as a bypass actor to the `main-merge` ruleset, in pull request mode only, and `main-merge` keeps refusing the agent token.
- The `main` ruleset (changes only through a pull request) stays without bypass, and requires code owner review. `CODEOWNERS` names only people: the director, for every path of the director class that paths can express. Neither the merger nor an agent's approval satisfies it, so for those paths GitHub enforces the director class even if the dispatcher computes it wrong. A new push dismisses the director's approval.

When the lead calls `dispatch_merge`, the dispatcher:

1. refuses a pull request whose base is not the default branch;
2. computes the class and checks the evidence (10.3, 10.4);
3. requires the head to contain the current tip of the default branch, so that what was verified is what lands;
4. merges with the expected head SHA, one merge at a time, after checking again that the default branch has not moved; if it has, it starts over;
5. or hands the pull request to the director: it labels it and comments, as the merger App, the class, the reasons, the evidence and the head SHA they are about. When the head moves, it removes the label and marks the comment stale.

Every decision, merged or not, goes into the journal.

### 10.7 Starting in shadow mode, then sampling

- **Shadow mode first.** The policy's `auto_merge` lists the classes the dispatcher may merge on its own; it starts empty. Until then the dispatcher does everything but the merge: it comments its class and what it would have done, and the director merges.
- **Counting agreement without extra work.** The director labels only a disagreement (`class:too-low` or `class:too-high`); a pull request merged without such a label counts as agreement. The journal keeps both.
- **Opening a class.** The director adds a class to `auto_merge` when no pull request in it was labelled `class:too-low` over the number of pull requests the policy names.
- **Sampling.** Once a class is open, the dispatcher draws a share of its automatic merges at random from the journal, for the director to read at the sprint review, tests included. A change that should have been of a stricter class tightens the policy (a path, a pattern, a story's risk), in a pull request of the director class.

### 10.8 What this does not remove

- A change that the rules and every model all place too low merges. Shadow mode measures how often; sampling finds it afterwards; the prelive environment and its tests stand between it and users.
- In the live phase the gate suites are the main protection, and agents write them too. What keeps them honest: the test writer and the implementer run on different harnesses, the tests come from acceptance criteria the director approved, fail-first is checked by the dispatcher per test case, a change to a gate test or the test infrastructure goes to the director, and sampling reads tests as well as code.
- While a run is going, the lead can push to the same branch, and GitHub shows both as the same bot. The provenance check catches a commit the run did not leave at its end, but not one the run built on. The lead is a model too, and section 7 limits what it may decide.
- Between the dispatcher's last check and GitHub's merge, the director can merge something else by hand. The merge then lands on a default branch nobody verified with it; the next verification run of any pull request shows it.
- The dispatcher runs as the director on the Mac and holds a key that can merge. Its code and settings are of the director class.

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
| The merger App as a bypass actor of `main-merge` in pull request mode, on a repository of a personal account, with the agent token still refused | Not seen. If a personal repository does not offer Apps as bypass actors, the fallback is to move the repository to a free organisation |
| The kit's suggested `main` ruleset requiring code owner review, with a `CODEOWNERS` that names only people | To do in the sandbox kit: its `main` ruleset does not require it today |
| The merger App refused when a pull request changes `.github/workflows/` (it has no workflows permission) | Not seen; consistent with the director class either way |

On the conductor's side, the challenger and verification run roles, `dispatch_merge`, the provenance records and a verdict with a commit and a class are to do.

## 12. Added only on evidence

| Machinery | Add it when |
|---|---|
| A deterministic scheduler that also decides the order of work | The lead repeatedly dispatches wrongly or loses track of state |
| Push of worker questions into the lead's session (Claude Code channels) | Waiting up to a minute for the lead to see a question slows the work |
| More than two workers at once | Model usage allows it and the director's review keeps up |
| A separate App per role | GitHub itself must distinguish a role |

## 13. Decisions for the director

1. **A requirement merged before any design.** Recommended: yes; it is half a page and it stops a design round on the wrong thing.
2. **Who approves stories**: with the design (one approval), or each separately. Recommended: with the design; a story that changes later goes through its own pull request.
3. **How many design review rounds before it reaches the director regardless.** Recommended: three.
4. **Limits**: workers at once, runs per story and role. Recommended: two and three.
5. **Paths**: as in section 8, or the project's own (formosan-serow keeps stories in `docs/specs/`). Recommended: configurable per project, defaulting to section 8.
6. **Merging by risk (section 10)**: whether the dispatcher may merge at all, under the classes there. Recommended: yes, starting in shadow mode with `auto_merge` empty.
7. **When a class opens**: after how many pull requests in it with no `class:too-low` label. Recommended: ten for Documentation and Standard, twenty for Strong evidence.
8. **Sampling**: what share of automatic merges the director reads. Recommended: one in five, and at least two per sprint review.
9. **formosan-serow's deploy**: `deploy.sh` deploys the default branch, so before its live phase a merge must reach prelive first and promotion to live become a step of its own (section 10.5). Also, its build and deploy run on the Mac, which holds production credentials. Recommended: before the first real member, split the deploy and move the build into a sandbox. Until then, in the live phase the dispatcher merges only Documentation on its own, and deploy and build scripts are of the director class in either phase (section 10.5).
10. **The merger App** as a second App (recommended); if a personal repository cannot give it a bypass, moving the repository to a free organisation; and only as a last resort, the director's own token on the dispatcher (a token that can do everything the director can).

## 14. Not in scope

- Isolation, tokens and the Mac's hygiene: the sandbox kit.
- Deploying and releasing: each project's own business.
- More than one director, or a team sharing one project.
- Workers talking to each other: every worker talks only to the lead, through the dispatcher.
