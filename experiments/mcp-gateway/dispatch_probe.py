#!/usr/bin/env python3
"""A throwaway MCP server to test one question: can an agent inside a Docker
Sandboxes VM call a program on the Mac through the sbx MCP gateway, and through it
start another sandbox?

It speaks MCP over stdio (newline-delimited JSON-RPC 2.0), Python standard library
only. Register it on the Mac with `sbx mcp add`; the gateway runs it on the host,
outside every sandbox, with your permissions. So it does as little as possible:

  ping(message)   echoes the message with the host's time.
  run_check()     runs `agentctl check` in the one repository named at registration
                  (--repo), and returns its exit code and the last lines of output.
                  No argument from the caller reaches the command line.

Every call is appended to a log file next to this script (dispatch_probe.log).
This is an experiment, not the product: see README.md.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

LOG = Path(__file__).resolve().with_name("dispatch_probe.log")
SERVER = {"name": "dispatch-probe", "version": "0.1.0"}

TOOLS = [
    {
        "name": "ping",
        "description": "Reply with the message and the host's time, to show the host is reachable.",
        "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": []},
    },
    {
        "name": "run_check",
        "description": "On the host, start a fresh sandbox with `agentctl check` for the configured repository "
                       "and return its result. Takes a minute or so.",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
]


def log(event: str, detail: str = "") -> None:
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    with LOG.open("a") as out:
        out.write(f"{stamp} {event} {detail}\n")


def ping(args: dict) -> str:
    message = str(args.get("message", ""))[:200]
    return f"pong from the host at {datetime.datetime.now().isoformat(timespec='seconds')}: {message}"


def run_check(repo: Path, agentctl: str) -> str:
    if not repo.is_dir():
        return f"not a directory on the host: {repo}"
    try:
        # The gateway may start this server with a short PATH; agentctl needs sbx and python3.
        path = os.pathsep.join([os.environ.get("PATH", ""), "/opt/homebrew/bin", "/usr/local/bin",
                                str(Path.home() / ".local/bin"), "/usr/bin", "/bin"])
        run = subprocess.run([agentctl, "check"], cwd=repo, capture_output=True, text=True, timeout=600,
                             env=dict(os.environ, PATH=path))
    except subprocess.TimeoutExpired:
        return "agentctl check did not finish within 10 minutes"
    lines = (run.stdout + run.stderr).strip().splitlines()
    return f"agentctl check exited {run.returncode}\n" + "\n".join(lines[-40:])


def handle(request: dict, repo: Path, agentctl: str) -> dict | None:
    method, rid = request.get("method"), request.get("id")
    if rid is None:                       # a notification, such as notifications/initialized
        return None
    if method == "initialize":
        version = request.get("params", {}).get("protocolVersion", "2025-06-18")
        result = {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": SERVER}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = request.get("params", {})
        name, args = params.get("name"), params.get("arguments") or {}
        log("call", name or "")
        if name == "ping":
            text = ping(args)
        elif name == "run_check":
            text = run_check(repo, agentctl)
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": f"unknown tool: {name}"}}
        log("done", name)
        result = {"content": [{"type": "text", "text": text}], "isError": False}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True, help="the repository run_check uses, on the host")
    parser.add_argument("--agentctl", default=shutil.which("agentctl") or str(Path.home() / ".local/bin/agentctl"))
    args = parser.parse_args(argv)
    repo = Path(args.repo).expanduser()
    log("start", f"repo={repo} agentctl={args.agentctl}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            continue
        response = handle(request, repo, args.agentctl)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    log("stop")
    return 0


if __name__ == "__main__":
    sys.exit(main())
