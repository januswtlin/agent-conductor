# The dispatcher

*繁體中文：[README-zh-TW.md](README-zh-TW.md). The English version governs if the two differ.*

The dispatcher of [the design](../docs/design.md), section 5: an MCP server on the Mac that starts workers in fresh sandboxes for a lead running in a sandbox, enforces the rules the lead cannot bypass, and relays questions and answers. `dispatcher.py`, Python standard library only. `lead-guide.md` is what the lead reads at the start of a session (the `dispatch_guide` tool).

Status: seen working on a Mac in two end-to-end runs: a designer, then a test writer, an implementer on Codex and a reviewer without a token, with questions answered and a verdict read back. A story or feature id must be on the project's default branch: a story file `docs/stories/<id>.md`, a feature design `docs/designs/<id>.md`, a feature the roadmap lists as `**<id>**`, or a folder of the earlier layout (`docs/features/…`, `docs/specs/…`). The dispatcher looks in a bare mirror of the GitHub origin that it keeps in its state directory, never in the project's own clone; the first lookup clones it and can take a minute. Workers starting from a repository made per run from that mirror (below) is not yet seen on a Mac. Not yet done: publishing a reviewer's verdict from the host with a header the agent cannot forge (design section 9); for now the lead reads the verdict with `dispatch_result`.

## How it fits together

- It is registered twice with the sbx MCP gateway: `conductor-lead` (the lead's tools) is attached only to the lead's sandbox, `conductor-worker` (asking and reporting) to every worker's sandbox.
- Its state is files under `~/.local/state/agent-conductor/<project hash>/`, changed under a lock: runs, questions and answers, messages from the lead, the event queue, the prompts, and an append-only `journal.jsonl` of every call and refusal.
- Each worker is run by a detached runner process that calls `agentctl run HARNESS --prompt-file … --json --mcp conductor-worker [--no-token] [--build-network]` and records the result, so a worker outlives the server that started it.
- The runner does not call it in the project's own clone, which may be behind GitHub, have an SSH origin that does not work in a sandbox, or hold ignored files a sandbox would see. It fetches the mirror and makes a repository for the run under `checkouts/<run>/` in the state directory: a local clone whose objects are hardlinks into the mirror, at the default branch, with every pull request's head as `refs/pull/N/head` and the https URL as `origin`. The sandbox is made from it, and it is removed when the run ends. A worker without a token reads a pull request with `git fetch /run/sandbox/source refs/pull/N/head`, which needs no network; the prompt says so, and names the commit the run starts at. `--no-token` goes to the reviewer and the design reviewer; `--build-network` (the package registries in the kit's `sandbox/allowlist-build.txt`) to the test writer, the implementer and the reviewer, so they can install dependencies and run the tests. It opens the registries only; a runtime the sandbox's image lacks, such as Node, is installed by the worker with apt (for example `sudo apt-get install -y nodejs-24 npm-12`) when the brief says so. The prompt of every role that runs tests tells it to run `sudo apt-get update` first: the Codex sandbox cannot install a package without it. Design section 9 says what it exposes.
- It runs on the Mac with your permissions, outside every sandbox. Everything a lead or a worker sends is data: it is stored and shown, and reaches a command line only as the contents of the prompt file.

## Setup on the Mac

Replace `REPO` with the project's clone and `CONDUCTOR` with this repository's clone. The dispatcher reads only `REPO`'s GitHub origin; workers never start from `REPO` itself. First, the sandbox kit with Remote Control on:

```bash
AGENT_REMOTE_CONTROL=1 agentctl setup
```

Register the two servers:

```bash
sbx mcp add conductor-lead --command /usr/bin/python3 --args "-I,CONDUCTOR/dispatcher/dispatcher.py,--role,lead,--project,REPO"
```

```bash
sbx mcp add conductor-worker --command /usr/bin/python3 --args "-I,CONDUCTOR/dispatcher/dispatcher.py,--role,worker,--project,REPO"
```

Start the lead in a terminal window and leave the window open for as long as the lead should live; closing it ends the lead and removes its sandbox:

```bash
cd REPO && agentctl run --agent --mcp conductor-lead --label lead
```

In the lead's Claude Code, run `/model opus` if you want the lead on Opus, then `/remote-control`, and ask it to read its guide with the `dispatch_guide` tool. From then on, talk to it from your phone.

Options for the servers (add them to `--args`): `--harnesses claude,codex` (default both; with one, the separation rule cannot apply), `--max-workers 2`, `--max-runs 3`, `--build-network-roles test-writer,implementer,reviewer` (the default; `none` gives no role the registries). When one harness has no usage left and cannot be reset, register `conductor-lead` again with `--harnesses claude` (or `codex`) in its `--args` and restart the lead; the options matter only to that server, which starts the workers; the separation rule is then off, and each pull request says so.

## Tests

```bash
make test
```
