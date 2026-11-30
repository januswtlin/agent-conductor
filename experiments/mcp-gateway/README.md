# Experiment: a lead in a sandbox dispatching through the sbx MCP gateway

*繁體中文：[README-zh-TW.md](README-zh-TW.md). The English version governs if the two differ.*

**Concluded.** Seen working on the Mac: an agent in a sandbox called this server through the gateway, and it started another sandbox (design, section 10). The dispatcher in `dispatcher/` is built on it. What follows is kept as the record of the experiment.

A throwaway experiment. It tests one question: can an agent inside a Docker Sandboxes VM call a program on the Mac through the sbx MCP gateway, and through it start another sandbox? If it can, a lead that runs in a sandbox can dispatch workers without leaving its sandbox.

`dispatch_probe.py` is a stdio MCP server with two tools. `ping` echoes a message with the host's time. `run_check` runs `agentctl check` in one repository fixed when the server is registered. The gateway runs the server on the Mac, outside every sandbox, with your permissions, so no argument from the caller reaches a command line. Each call is logged to `dispatch_probe.log` next to the script.

## Steps

Replace `~/dev/...` with your own paths. The sbx options below come from Docker's documentation and guides and have not been tried yet; check them against `--help` first.

1. Get the script on the Mac:

   ```bash
   git clone -b claude/mcp-gateway-experiment https://github.com/januswtlin/agent-conductor.git ~/dev/januswtlin/agent-conductor
   ```

2. Read how `sbx mcp` registers and loads a server:

   ```bash
   sbx mcp --help
   ```

   ```bash
   sbx mcp add --help
   ```

3. Register the server with absolute paths (the gateway may not have your shell's PATH). The `--args` format, comma-separated, is from a Docker workshop page; adjust it to what `--help` says:

   ```bash
   sbx mcp add dispatch-probe --command /usr/bin/python3 --args "-I,$HOME/dev/januswtlin/agent-conductor/experiments/mcp-gateway/dispatch_probe.py,--repo,$HOME/dev/januswtlin/sandbox-playground,--agentctl,$HOME/.local/bin/agentctl"
   ```

4. Start a plain sandbox with the server attached, in the throwaway repository. This uses `sbx run` directly, not `agentctl run`, so it has no GitHub token and is not removed automatically:

   ```bash
   cd ~/dev/januswtlin/sandbox-playground && sbx run claude --static-mcp dispatch-probe
   ```

5. In Claude Code, ask: "Call the ping tool of dispatch-probe with the message hello". Expect `pong from the host at ...`.

6. Then ask: "Call the run_check tool of dispatch-probe". Expect, after a minute or so, `agentctl check exited 0` and the check's lines. Meanwhile, in another terminal, `sbx ls` should show a second sandbox `ag-...-check-...` appear and go.

7. Clean up: leave Claude Code, then remove the sandbox `sbx run` made (its name is in `sbx ls`), and unregister the server:

   ```bash
   sbx ls
   ```

   ```bash
   sbx rm --force NAME
   ```

   ```bash
   sbx mcp rm dispatch-probe
   ```

## What to record

| Step | Question | Result |
|---|---|---|
| 5 | Does the agent see the tool, and does `ping` answer? | |
| 6 | Can a call from inside one sandbox start another sandbox on the Mac? | |
| 6 | How long does the call take, and does the agent wait for it (MCP tool timeouts)? | |
| any | Did anything fail with a PATH, permission or "unknown flag" error? Paste it | |
| any | What does `dispatch_probe.log` show? | |
