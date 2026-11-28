# Design of agent-conductor

*繁體中文：[design-zh-TW.md](design-zh-TW.md). The English version governs if the two differ.*

Status: proposed, for the director's approval. Nothing described here is built yet. Section 11
lists the decisions it needs.

## 1. What this is

A way of working, and later the tools for it, in which AI coding agents turn a person's
requirements into reviewed, merged software. It sits on top of
[agent-sandbox-kit](https://github.com/januswtlin/agent-sandbox-kit), which keeps each agent in a
sandbox on the Mac with a narrow, short-lived GitHub identity. This repository decides who does
what, in which order, and where the results and the reasons are kept. It does not decide how an
agent is isolated; that is the sandbox kit's job.

The first project to use it is one person's (the director's) product, with agents doing almost all
the work. The design assumes one director and does not try to serve a team.

## 2. Principles

1. **Agents may be probabilistic; what manages them is deterministic.** Dispatching work, moving a
   story from one state to the next, deciding whether checks passed and sending notifications are
   done by programs, not by an agent following a prompt.
2. **Memory lives in files, not in sessions.** The project's files and GitHub are the record:
   designs, stories, decisions, clarifications. A session's context is a cache that speeds things
   up. A session can be lost, compacted or restarted at any time without anything being lost.
3. **The director decides.** Agents propose, explain and carry out. Anything costly to reverse, or
   that a user would notice, reaches the director as a question with options and a recommendation.
   No agent answers another agent's question on the director's behalf outside the limits of
   section 6.
4. **Separation of duties is enforced by the environment, not asked for.** The agent that wrote the
   code does not review it, and the reviewer cannot change it: they run in different sandboxes with
   different permissions.
5. **Exploration and delivery are different work.** Working out what to build is interactive and
   iterative; building something already agreed is procedural. They get different workflows
   (section 4) and different kinds of session.

## 3. Roles

| Role | What it is | Lifetime | GitHub token (sandbox kit profile) | Does |
|---|---|---|---|---|
| Director | A person | | Their own account | Decides; approves designs and merges |
| Tech lead and PM | One Claude Code session | Long-lived sandbox, resumable, reached with Remote Control | Write: may push branches and open pull requests, never merge | Watches progress; explains anything to the director in as much detail as asked; answers questions within its limits (section 6); drafts designs' review summaries and decision records; escalates the rest |
| Designer | A fresh session per design round | One run | Write | Writes and revises a feature design |
| Design reviewer | A fresh session per round, another model where possible | One run, no token | None | Reviews a design against the requirement and the project's records; findings are published from outside the sandbox |
| Test writer | A fresh session per story | One run | Write | Writes the story's tests from its acceptance criteria; they must fail first |
| Implementer | A fresh session per story, a model other than the test writer's where possible | One run | Write | Makes the tests pass; leaves notes for later stories |
| Reviewer | A fresh session per review, another model than the implementer's where possible | One run, no token | None | Reviews the change against the story and the design; its verdict is published from outside the sandbox |
| Conductor | A program on the director's Mac | A process | Its own GitHub App | Dispatches runs, opens pull requests, tracks state, escalates, notifies |

There is no separate product owner and no lead that designs: the designer designs, the tech lead
and PM is the director's counterpart for questions and explanations.

**Why reviewers get no token.** The sandbox kit's proxy puts the agent's token on every request to
GitHub that leaves the sandbox, whoever makes it. A reviewer that runs the code under review would
let that code use the token, for example to approve its own pull request. So reviews run without
any GitHub credential, write their verdict to a file, and a program on the host publishes it
(section 7).

## 4. Two workflows

### 4.1 Discovery: from a requirement to an approved design

```
requirement ─► designer drafts the design ─► design reviewer ─► revisions ...
                                    ▲                               │
                                    └───────── director ◄───────────┘
                                         approves, or asks for another round
```

1. The director states a requirement to the tech lead and PM, who records it as the start of a
   feature (section 5) and asks clarifying questions until it can be designed.
2. A designer writes the feature design (template: `templates/feature-design.md`) on a branch and
   opens a pull request. The design also proposes how the feature splits into stories.
3. A design reviewer reviews it. The designer revises. Rounds repeat until the reviewer has no
   blocking finding or the tech lead and PM judges the remaining findings to be the director's call.
4. The tech lead and PM summarises the design and the open points for the director.
5. The director approves the pull request. That approval is what makes the design binding.

Discovery is driven by the director and the tech lead and PM, not by the conductor: it is a
conversation with a deliverable at the end, and its pace is the director's.

### 4.2 Delivery: from an approved design to merged stories

For each story of an approved design, in the order the design gives:

```
story ─► test writer ─► implementer ─► reviewer ─► fixes ... ─► director merges
              │              │
              └──────────────┴──► clarification (section 6) when something is unclear
```

1. The story's files (templates: `templates/story.md`, `templates/spec.toml`) are part of the
   approved design's pull request or follow it in one of their own.
2. The conductor dispatches the test writer, then the implementer, then the reviewer, each in a
   fresh sandbox, each reading the approved design, the story and the code. None inherits another's
   session.
3. Mechanical gates (tests ran and passed, every test case has a test, the tests failed before the
   change) and the reviewer's verdict are required checks.
4. The director merges. Automatic merging for low-risk changes can come later, once the gates have
   agreed with the director's own judgement for a while.
5. The implementer adds "notes for later stories" to its pull request: anything the next story's
   implementer should know (a library's quirk, an edge case found). On merge they are appended to
   the design's notes section.
6. If implementation shows the design itself is wrong, the story stops and the design goes back to
   discovery for an amendment. A story never silently diverges from its design.

## 5. Where memory lives

| Artifact | Path in the project | Written by | Approved by |
|---|---|---|---|
| Feature design | `docs/features/NNNN-slug/design.md` | Designer | Director (pull request) |
| Notes for later stories | the design's last section | Implementers, appended on merge | Reviewer, with the story |
| Story | `docs/features/NNNN-slug/stories/NN-slug/story.md` and `spec.toml` | Designer | Director, with the design |
| Decision record | `docs/decisions/NNNN-slug.md` | Tech lead and PM | Director (pull request) |
| Clarification | the story's issue, then written back into the design, story or a decision record | Whoever asks; whoever answers | As for the file it changes |
| Runtime state | one GitHub issue per story: labels and markers the conductor writes | Conductor | None |

A design is long-lived and readable by a fresh session in one go. If it is not (as a rough guide, if
reading it and the code it points to leaves an agent little room to work), the feature is too
large and is split into two designs.

The tech lead and PM's session keeps its own context between conversations, but whatever it
knows that matters must be in these files. When it is restarted, it rebuilds its picture from them.

## 6. Clarifications and who may answer them

When a designer, test writer or implementer finds something it cannot decide from the files, it
does not guess. It writes a clarification on the story's issue in a fixed form (the question, what
it found, the options it sees, what each would mean for the user) and stops. The conductor marks
the story as waiting.

The tech lead and PM picks it up and either answers or escalates:

| May answer itself | Escalates to the director, with options and a recommendation |
|---|---|
| The answer is already in a design, story or decision record (it points to it) | Anything a user would notice |
| A choice that is reversible within days and changes nothing a user sees: a library, a parameter, a test's design | Anything costly to reverse: data model, interfaces between parts, security, money, messages to real people |
| | Anything the records contradict each other on |

Every answer is written into the file it belongs to (the design, the story or a new decision
record) in a pull request, so the director can see later what was decided on their behalf, and can
change it. The story resumes once that pull request is merged.

This is where two models could agree on a mistake. The limits above, and a reviewer that judges
from the files rather than from the tech lead and PM's reasoning, are what keep that contained.

## 7. Notifications and attribution

**Notifications are sent by the conductor.** When a story is escalated, stuck or ready to merge,
the conductor sends the director a message (email, Slack or another channel through a webhook). It
does not depend on an agent remembering to. The tech lead and PM is where the director goes to ask
what a notification means.

**Every judgement says who made it.** All agents act through one GitHub App, so GitHub shows every
comment as the same bot. Judgements that matter (a reviewer's verdict, a design review, an
escalation) are therefore written to a file by the agent and published by a program on the host,
which adds a header the agent cannot forge: role, model, story, commit and run. Other comments carry
the same header by convention. If GitHub itself must distinguish a role (for example to require
that a check comes from the reviewer and nobody else), that role gets its own App; not before.

## 8. Permissions

One agent GitHub App per developer, as in the sandbox kit, with each run's token narrowed:

| Run | Token | Network | Sandbox |
|---|---|---|---|
| Tech lead and PM | write | base | long-lived |
| Designer, test writer, implementer | write | base, plus registries when it builds | one run |
| Design reviewer, reviewer | none | base, plus registries when it runs tests | one run |

"Write" can push branches and comment, and cannot open, review or merge pull requests: opening
them is the conductor's job (through its own App), merging is the director's. GitHub rulesets on
the default branch and on tags hold that line whatever a token can do.

## 9. What this needs from agent-sandbox-kit

| Needed | Status |
|---|---|
| A fresh sandbox per run, with a narrowed token | Done; not yet seen on a real Mac |
| A token that stays valid in runs longer than an hour | Fixed in agent-sandbox-kit#1, under review |
| A run with no GitHub token | To do |
| Files written in the sandbox handed back to the host when the run ends | To do |
| A long-lived run that is ended explicitly, for the tech lead and PM | To do |
| Claude Code's Remote Control working from inside a sandbox | Checklist A27, not yet tried |

## 10. What carries over from agent-dev-kit, and what changes

The earlier repository (`januswtlin/agent-dev-kit`, commit `e7a2e61`) has working, tested code for
much of the delivery side: the conductor's scheduling, the gates that check test cases against test
results and that tests fail before the change, risk tiers. It is not reused as it is:

- **Design moves up.** There, every story had its own design stage. Here, one design produces
  several stories, and design is a discovery workflow, not a delivery stage.
- **The product owner agent goes.** Requirements reach the designer through the director and the
  tech lead and PM.
- **Reviewers run without a token**, and their verdicts are published from the host.
- **Clarifications** become a first-class state with a fixed form, instead of a generic
  `needs-human` label.

Its code is taken over piece by piece, each with its tests, once the sandbox kit runs on a real
Mac.

## 11. Decisions for the director

1. **One tech lead and PM session per project**, rather than one per feature. Recommended: one per
   project, since it is the director's single counterpart and its memory is in the files anyway.
2. **Who approves stories**: with the design (one approval), or each story separately.
   Recommended: with the design; a story that changes later goes through its own pull request.
3. **How many design review rounds before it reaches the director regardless.** Recommended: three.
4. **The notification channel**: email, Slack, LINE or another. It decides only the webhook.
5. **Design and story paths** as in section 5, or the project's own (formosan-serow keeps stories
   in `docs/specs/`). Recommended: configurable per project, defaulting to section 5.

## 12. Not in scope

- Isolation, tokens and the Mac's hygiene: the sandbox kit.
- Deploying and releasing: each project's own business.
- More than one director, or a team sharing one project.
- Agents talking to each other directly (a message bus, A2A): every handoff goes through files and
  GitHub, and the director is in the loop of every question that matters.
