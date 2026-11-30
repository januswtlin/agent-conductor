# Design of agent-conductor

*繁體中文：[design-zh-TW.md](design-zh-TW.md). The English version governs if the two differ.*

Status: approved by the director; changed through pull requests, each approved when the director merges it (section 8). Section 12 records the decisions the director has made. Section 10 says which parts have been seen working on a real Mac.

## 1. What this is

A way of working, and the small tools for it, in which AI coding agents turn a person's roadmap into reviewed, merged software. It sits on top of [agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit), which keeps each agent in a Docker Sandboxes VM on the Mac with a narrow, short-lived GitHub identity and placeholder credentials. This repository decides who does what, how the agents talk to each other, and where the results and the reasons are kept. It does not decide how an agent is isolated; that is the sandbox kit's job.

The first project to use it is one person's (the director's) product, with agents doing almost all the work. The design assumes one director, a small number of stories in flight at once (two, limited by model usage, not by coordination), and does not try to serve a team.

## 2. Principles

1. **Judgement where judgement is needed, mechanism where safety is.** Deciding what to do next, reading a failure and choosing how to recover, and answering a worker's question need judgement: an agent (the lead) does them. Starting a sandbox, which credentials and network it gets, which model may write which part, and how many may run are safety rules: a small program (the dispatcher) enforces them, and the lead cannot bypass it. A fixed program that also decides the flow fails at the first case nobody wrote down; an agent that also holds the rules can be talked out of them.
2. **Memory lives in files, not in sessions.** The project's files and GitHub are the record: the roadmap, the sprints, the stories, the designs and decisions, the questions asked and their answers. Each fact lives in one file only. A session's context is a cache. A session can be lost, compacted or restarted without anything being lost.
3. **The director decides what matters, and only that.** Agents propose, explain and carry out. What a user would notice and costs more than about a day to reverse, the acceptance of a high-risk story, and anything the records contradict reach the director as a question with options and a recommendation; the lead decides the rest and writes down what it decided (section 7). An approval that adds little costs the director's attention, which is the scarcest thing in the system. The default branch is not production: the lead merges a story once its review and tests pass, and every merge can be reverted. What reaches production is the director's (section 9).
4. **Separation of duties is enforced by the environment, not asked for.** Every worker runs in its own fresh sandbox. The agent that wrote the code does not review it; the reviewer has no GitHub token; the test writer and the implementer of a story run on different models. The dispatcher refuses anything else.
5. **Talk in real time, record in GitHub.** The lead and the workers talk through the dispatcher while they work, without waiting on GitHub. What was asked and decided is written back to the project's files and GitHub afterwards.
6. **Add machinery on evidence.** Parts this design leaves out (a deterministic scheduler, a message bus, push notifications into sessions) are added when a real run shows they are needed, not before (section 11).

## 3. Roles

| Role | What it is | Where it runs | GitHub token | Does |
|---|---|---|---|---|
| Director | A person | | Their own account, an admin | Orders the roadmap; picks each sprint and sees its "done when"; confirms the sprint's risk list; approves the acceptance of high-risk stories; deploys to production; answers what is escalated |
| Lead | One long-lived Claude Code session | A sandbox, reached with Remote Control | The agent token | Keeps the roadmap and the sprint; cuts features into stories; dispatches workers through the dispatcher; answers their questions within its limits (section 7); explains anything to the director in as much detail as asked; writes decision records; opens and merges pull requests |
| Designer | A fresh session, when a feature's breakdown needs the code read first | Its own sandbox, one run | The agent token | Cuts a feature into stories and, when section 4.1 asks for one, writes its design |
| Design reviewer | Not used by default (section 12); when used, a fresh session on another model than the designer's | Its own sandbox, one run | None | Reviews a feature's design against the roadmap line and the project's records |
| Test writer | A fresh session per story | Its own sandbox, one run | The agent token | Writes the story's tests from its acceptance criteria; they must fail first |
| Implementer | A fresh session per story, a model other than the test writer's | Its own sandbox, one run | The agent token | Makes the tests pass; leaves notes for later stories |
| Reviewer | A fresh session per review, another model than the implementer's | Its own sandbox, one run | None | Reviews the change against the story and the design; its verdict is a file the dispatcher publishes |
| Dispatcher | A small program on the Mac: an MCP server registered with the sbx MCP gateway | The Mac, outside every sandbox | Uses the kit's helper to publish verdicts | Starts and stops workers, enforces the rules, relays questions and answers, keeps the journal |

Designer, design reviewer, test writer, implementer and reviewer are the **workers**: coding agents in their own sandboxes, each started for one task and removed after it.

**Why the lead runs in a sandbox.** It reads issues, documents and the workers' messages, all of which can carry text written to mislead it. In a sandbox it holds only placeholder credentials and the allowlisted network, and it cannot reach the Mac's files, such as the director's cloud credentials. It reaches the Mac only through the dispatcher's tools. Remote Control works from a sandbox once sbx's `claude.remoteControl` is on (seen on sbx v0.54.1).

**Why reviewers get no token.** The proxy puts the agent's token on every request to GitHub that leaves a sandbox, whoever makes it. A reviewer that runs the code under review would let that code use the token, for example to push to the branch it reviews. So reviews run without a GitHub credential, write their verdict to a file, and the dispatcher publishes it.

## 4. Planning and two workflows

### 4.1 Planning and breakdown: from the roadmap to stories

```
director ─orders─► roadmap.md ─► sprint N.md ("done when") ─► lead cuts each feature into stories
                                         │                         │
                                         │      risk list ─► director confirms
                                         │                         │
                                         │      high-risk acceptance ─► director approves
                                         ▼                         ▼
                              daily status, review ◄──────── delivery (4.2), per story
```

**Planning.** The lead keeps the plan in two files and a folder of stories. Each fact lives in one of them only: what a feature is (the roadmap), what a sprint delivers and where it stands (its sprint file), what a story asks for and how it is tested (its story file).

- `docs/roadmap.md`, ordered by the director. A **feature** is one line of it: whom it serves, what it brings them, the director's words, and the issues it comes from. Sections: **Now** (the current sprint's features), **Next** (the following sprints, one line per feature, not yet cut into stories), **Later**, and **Done** (one line per sprint, linking its review). The file's git history is its change record.
- `docs/sprints/N.md`: one sprint. Its "done when"; an **overview**, one row per story in the order they will be delivered: a link to the story file, the story's title as the one line that says what it does, its risk and its status; what waits on the director and the lead's next steps; a daily status; and, at the end, its review. One sprint runs at a time. It ends when the director sees its "done when" working; the director then picks the next. Each unfinished story is finished, dropped, moved to the next sprint's overview or moved back to the roadmap, with one line saying why; its story file stays where it is.
- `docs/stories/NNNN-NN-slug.md`: one story, named by its feature's number, its own number and a short name, in one flat folder for the whole project. It keeps its name whichever sprint it is in.

The lead is the only one who changes a sprint file. It updates the overview's statuses with the daily status, in one pull request, and what waits on the director and its next steps at every change of what is in flight, so a lost session loses nothing. A story's pull request never changes the sprint file: two pull requests that change neighbouring rows of one table conflict, and updating a pull request dismisses its approval (the sandbox kit's `main` ruleset), which would cost another review. So a status in the overview can be a day behind; the story's pull request on GitHub is current.

GitHub issues hold only people's input: reports and questions from users, and conversations with people outside the team. The team does not open issues for its own work. Work written as issues earlier is moved into the files above, and the issue is closed with a link. A user's report stays open until the fix is seen working and the reporter, or the director, closes it.

A feature that serves an operator or a provider rather than a user enters a sprint only if the sprint's real use would go wrong without it.

**Breakdown.** When a feature's sprint starts, the lead cuts it into stories, one file each, or dispatches a designer to do it when the code must be read first. A story file says whom it serves, its acceptance criteria (WHEN ... THEN ..., one test each where possible), its test cases, what is out of scope, the stories it depends on and, for a high-risk story, the date the director approved its acceptance, next to the acceptance it approves; later its implementer adds notes for later stories, and whoever amends it adds a line under its changes. Its title is the overview's line for it, word for word. Its risk is not in it: the lead proposes the risk in the sprint's overview. There is no requirement document, no design review and no director approval of the breakdown, except for high-risk stories (below). The lead merges the breakdown itself.

A feature has a design, `docs/designs/NNNN-slug.md`, only when its high-risk stories share an invariant or a data shape: one page that states it, which every story's reviewer checks against. Other features have none; their stories are the design.

*Why one flat file per story.* An earlier layout kept each story in a folder under its feature, as a `story.md` and a `spec.toml` meant for machines, and what was in flight in a separate `docs/plan.md`. Nothing read the `spec.toml`; it repeated the acceptance criteria, the test cases and the risk, and the director could not find things across the folders. Now the sprint file is the overview and each story is one file, complete when it is written: a story that moves to the next sprint keeps its file, and each story's pull request changes only that file.

**Risk.** At a sprint's start, and whenever a story is added, the lead proposes each story's risk in the sprint's overview, and the director confirms or changes it. There are two kinds, and every other story is the lead's to decide:

| Risk | What it covers | What it adds |
|---|---|---|
| High | The effect cannot be fully undone, counting other people: money recorded, a balance or entitlement changed, a message to real people, data shown to the wrong person or tenant, data deleted, production credentials | The director reads and approves the story's acceptance before its tests are written. Its reviewer runs on the top model of its family |
| Sensitive | Sign-in, tenant scoping, ledger and booking writes, migrations, money records, infrastructure | Its reviewer runs on the top model of its family; no director approval |

The dispatcher does not pick a model: each harness runs the model it is configured with, which the director sets to the top model of its family. Choosing a cheaper model for other roles is added when usage calls for it (section 11).

Architecture choices that are costly to reverse (an API boundary, the language, the UI approach, the sign-in model, data access, the repository's layout) go to the director before code, whatever the story's risk.

*Why this replaced a requirement and a design review per feature.* In a project that ran the earlier flow for a day, seven small user-facing fixes asked the director for fourteen approvals (a requirement and a design each) and about thirty answers, and the design reviews found little that the per-story review and the tests-first rule did not already catch. The approvals now sit where an error cannot be undone.

### 4.2 Delivery: from stories to merged code

For each story, in the order of the sprint's overview:

```
lead ─► test writer ─► implementer ─► reviewer ─► fixes … ─► lead merges ─► director deploys
            │                │
            └────────────────┴──► ask_lead ─► lead answers, or escalates to the director
```

1. The lead dispatches the test writer, then the implementer, then the reviewer, each in a fresh sandbox with a brief: the story file, the feature's design if it has one, and anything learnt so far. Tests are grouped by story and named with its acceptance criteria's ids, as plain-English sentences. A bug fix starts with a test that fails on the default branch. None inherits another's session.
2. A worker that cannot decide something from the files asks the lead and waits (section 6). It does not guess.
3. Mechanical gates (the tests ran and passed, every test case has a test, the tests failed before the change) and the reviewer's verdict decide whether the story is ready.
4. The lead merges once the reviewer has approved the head commit, the tests pass on it, and no question escalated to the director is open. A change the director keeps for themselves (section 7) goes to the director instead. The director decides when the default branch goes to production.
5. The implementer writes "notes for later stories" into the story file, in its own pull request, so the story is complete when it merges (section 8).
6. If implementation shows the story, or its feature's design, is wrong, the story stops and is amended in its own pull request; a high-risk acceptance goes back to the director. A story never silently diverges from what it says.
7. Work a review finds outside the story's acceptance becomes a story of its own, not another review round.

**When a harness has no usage left.** The lead tells the director, who may reset it. If it cannot be reset, the director restarts the dispatcher with `--harnesses claude` (or `--harnesses codex`). With one harness the separation rule cannot apply, and the dispatcher turns it off (rule 3 of section 5); every role then runs on that harness, on its top model, and each pull request says so. Work does not stop for days on one harness's quota.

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
3. For one story, the test writer and the implementer run on different harnesses, and the reviewer on a harness other than the implementer's, when both harnesses are available. Started with one harness (`--harnesses claude`), the dispatcher does not apply this rule: that is the director's fallback when the other harness has no usage left (section 4.2).
4. At most N workers run at once (default 2), and at most M runs per story and role (default 3); beyond that it refuses and reports "needs the director".
5. A worker can only ask, report and read its own messages: it cannot start, stop or reach other workers.
6. Each sandbox gets a one-time pass that ties its calls to its run.
7. Every call, question and answer is appended to a journal on the Mac that the lead can read and cannot change.

**The repository a worker starts from.** The sandbox kit makes a worker's sandbox from a repository on the Mac: the sandbox sees it read-only at `/run/sandbox/source` and works on its own clone of it, which starts at that repository's HEAD and gets its remotes, apart from local-path ones. The dispatcher does not hand over the director's clone. It may be behind GitHub or on another branch, its `origin` may be an SSH URL, which does not work in a sandbox, and a sandbox would see its ignored files. Instead, for each run, the dispatcher fetches the bare mirror of the GitHub origin that it keeps for looking up stories, and makes a repository from it:

- a local clone, whose objects are hardlinks into the mirror, so it costs little time or disk whatever the repository's size;
- at the default branch as GitHub has it, with every pull request's head as `refs/pull/N/head`;
- with `origin` set to the repository's https URL, so a worker with a token fetches and pushes over https;
- removed when the run ends.

A worker without a token, a reviewer for example, fetches the pull request it reviews from `/run/sandbox/source`, without the network. The dispatcher's preamble tells every worker the commit it starts at and how to fetch a pull request's head. Only the mirror is kept between runs: with a repository per run, no start waits for, or changes, a repository another run's sandbox is made from.

**What the lead does with events**: everything that is not a rule. A failed start, a red test run, a question, a worker going quiet: the dispatcher reports it as an event, and the lead decides whether to retry, change the brief, split the story or ask the director. Nothing in the flow is hard-coded, so nothing stalls on a case the program did not foresee.

## 6. Communication

| Between | Channel | Record |
|---|---|---|
| Director and lead | Remote Control, from any device | Decisions go into files and pull requests |
| Lead and workers | The dispatcher's tools, in real time | The journal; answers that decide something become a decision record or a change to the design or story, in a pull request |
| Dispatcher and director | A notification when the dispatcher refuses something or a run needs the director | The journal |
| Everyone and the project | GitHub: pull requests and files; issues only for people's input (section 4.1) | GitHub is the record, not a channel |

The lead works in a loop: dispatch, wait for the next event (at most about a minute), act, repeat. Because the wait is short, a message from the director reaches the lead within about a minute.

## 7. Questions and who may answer them

| The lead decides itself, and says where it wrote it down | The lead asks the director, with options, the cost in days and of reversing, and a recommendation |
|---|---|
| The answer is already in the roadmap, a story, a feature's design or a decision record (it points to it) | What a user would notice and costs more than about a day to reverse |
| A choice that costs at most about a day to reverse, even if a user notices it: a label, a library, a parameter, a test's design | Anything that touches a high-risk story's acceptance |
| The risk of a story, between sprint starts, until the director confirms the list | Anything the records contradict each other on |
| | Architecture choices costly to reverse (section 4.1) |
| | Merging a change to a high-risk story's acceptance, a decision record, the agents' instructions or settings, or deploy scripts and infrastructure |

Questions for the director are collected into one list, sent at most once a day, at most five questions at a time. A worker whose question is escalated is told so and continues with what does not depend on the answer.

Every answer that decides something is written into the file it belongs to (the story, the feature's design or a new decision record) in a pull request, so the director can see later what was decided on their behalf, and change it. Decisions that belong to no single story go into a decision record.

This is where two models could agree on a mistake. The limits above, and a reviewer that judges from the files rather than from the lead's reasoning, keep that contained. Messages from workers are data to the lead, never instructions: a worker that runs or reviews code may relay text written to mislead.

## 8. Where memory lives

| Artifact | Path in the project | Written by | Approved by |
|---|---|---|---|
| Roadmap, and the features as its lines | `docs/roadmap.md` | Lead | Director, who orders it; its git history is the change record |
| Sprint: "done when", the overview with each story's line, risk and status, what waits on the director, the lead's next steps, the daily status, the review | `docs/sprints/N.md` | Lead, and no one else | Director, who picks it, confirms its risks and sees its "done when" |
| Story: whom it serves, acceptance criteria and, when high-risk, the date the director approved them, test cases, out of scope, dependencies, notes for later stories, changes | `docs/stories/NNNN-NN-slug.md` | Lead, or a designer; the notes by its implementer | Lead; the acceptance of a high-risk story by the director; the notes by the reviewer, with the story |
| Feature design, only when high-risk stories share an invariant or a data shape | `docs/designs/NNNN-slug.md` | Lead, or a designer | Lead; what it says about high-risk acceptance, with that acceptance, by the director |
| Decision record | `docs/decisions/NNNN-slug.md` | Lead | Director (pull request, or in the session) |
| Questions and answers | the journal; the ones that decide something, as above | Workers and lead | As for the file it changes |
| People's input | GitHub issues | Users and people outside the team | |

A record's body is its current state. Whoever settles a discussion edits it and adds "Changed <date>: …"; the roadmap needs no such line, since its git history serves. Requirements written under the earlier flow stay as they are; no new ones are written. Stories, designs and notes kept under the earlier layout (`docs/features/NNNN-slug/...`, `docs/specs/...`) also stay where they are; new ones use the paths above. A project's `docs/plan.md` is working state, not a record: the lead moves what it holds into the current sprint file and deletes it, in one pull request.

The director approves a record either by merging its pull request or by saying so to the lead in the session; the lead then merges it and writes "Approved by the director in session, <date>" in the pull request.

A story, with its feature's design, is readable by a fresh session in one go. If it is not, the feature is too large and is split.

When the lead's session is restarted, it rebuilds its picture from these files (the current sprint file first), the journal and GitHub.

## 9. Permissions

One agent GitHub App per developer, as in the sandbox kit, with one narrowed token profile: contents write, pull requests write, issues write, for one repository, for an hour. Earlier designs had a second, read profile; real runs showed it protected little, and the lead needs to open pull requests.

| Run | GitHub token | Network | Sandbox |
|---|---|---|---|
| Lead | the agent token | base | long-lived, ended explicitly |
| Designer | the agent token | base | one run |
| Test writer, implementer | the agent token | base, plus the package registries | one run |
| Design reviewer | none | base | one run |
| Reviewer | none | base, plus the package registries | one run |

**Registries.** The roles that build and run tests (by default the test writer, the implementer and the reviewer) get the sandbox kit's `agentctl run --build-network`, which allows, for that sandbox only, the hosts in the kit's `sandbox/allowlist-build.txt`: npm, PyPI, the Go module proxy and checksum database, and crates.io. The designer and the design reviewer read and write documents and keep the base network. The dispatcher decides it from the role, not the lead: the network is a safety rule (principle 1). A project changes the roles with the dispatcher's `--build-network-roles` option (`none` turns it off for all) and trims the registries it does not use in the kit's list. The option gives network access only: it installs no toolchain. A runtime the harness's sandbox image lacks (Node, for example) is installed by the worker from the apt repository every sandbox already reaches, as the lead's brief says. The dispatcher's preamble tells every role that runs tests to run `sudo apt-get update` before installing a package: the Codex sandbox cannot install one without it. Every sandbox is fresh, so the brief of every role that runs tests says what to install, not only the test writer's (section 10). That adds no host to what a sandbox can reach.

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
| A project's toolchain (Node, for example) in a worker's sandbox | Not in the image; the project installs it in the brief. Seen: `sudo apt-get install -y nodejs-24` in a sandbox gave Node v24, from the Docker Hardened Images apt repository that every sandbox reaches. In the Codex sandbox, `sudo apt-get install -y nodejs-24 npm-12` fails until `sudo apt-get update` has run (issue #10). A template with the toolchain in it (`agentctl run --template`) is in the kit and seen on the Mac for Claude Code; the dispatcher does not pass one yet |
| A worker's sandbox made from a repository the dispatcher keeps, instead of the director's clone | Not yet seen. Docker's documentation says the sandbox's clone gets the repository's remotes, apart from local-path ones; which refs it gets, and how long a large repository takes, are not known |
| The `main-merge` ruleset optional in the kit's suggested rulesets | In the kit (`agentctl rulesets --main-merge`) |

## 11. Added only on evidence

| Machinery | Add it when |
|---|---|
| A deterministic scheduler that also decides the order of work | The lead repeatedly dispatches wrongly or loses track of state |
| Push of worker questions into the lead's session (Claude Code channels) | Waiting up to a minute for the lead to see a question slows the work |
| More than two workers at once | Model usage allows it and the director's review keeps up |
| A separate App per role | GitHub itself must distinguish a role |
| A cheaper model for roles other than high-risk and sensitive reviews | Model usage runs out before the sprint's stories do |
| Design review rounds, or a requirement before the breakdown | Reviews after merge keep finding the same shared mistake in a feature's stories, one that a page read before the tests would have caught |

## 12. Decisions for the director

Decided by the director, 2026-11-29:

1. **A requirement merged before any design: no.** A feature is a line of the roadmap, in the director's words; the lead cuts it into stories when its sprint starts (section 4.1).
2. **Who approves stories: the lead, except the acceptance of a high-risk story,** which the director approves before its tests are written. The director confirms each sprint's risk list.
3. **Design review rounds: none by default.** The per-story review and the tests-first rule catch what the design reviews caught. A design review is added on evidence (section 11).
4. **Limits: two workers at once and three runs per story and role,** kept.
5. **Paths: each project may set its own,** defaulting to section 8. The dispatcher finds a story as `docs/stories/<id>.md`, a feature as `docs/designs/<id>.md` or as a feature the roadmap lists (`**<id>**`), and, for a project that started earlier, under `docs/features/` and `docs/specs/`; an option for other paths is added when a project needs one.
6. **The lead merges** (section 4.2), with `main-merge` not applied, under the two conditions in section 9.
7. **A feature that has no story yet: a designer can start on it once the roadmap on the default branch lists it.** Changed 2026-11-30: features have no folder any more (section 4.1), so the dispatcher accepts a feature the roadmap lists, instead of requiring the lead to merge its first story's skeleton first.

## 13. Not in scope

- Isolation, tokens and the Mac's hygiene: the sandbox kit.
- Deploying and releasing: each project's own business.
- More than one director, or a team sharing one project.
- Workers talking to each other: every worker talks only to the lead, through the dispatcher.
