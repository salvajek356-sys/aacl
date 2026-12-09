#!/usr/bin/env python3
"""ACCL-MCP-03 agent harness (write tools).

As ACCL-MCP-02's harness, but the model is offered the git
server's write tools as well as the read tools, and every
server process is launched with pinned git author/committer
dates (spec §1) so that commits are reproducible. In proxied
mode the environment is given to the proxy process, which
passes it down to the server it spawns.

Usage:
  agent_client_w.py --mode direct|proxied --repo PATH \
      --out client.json [--log L --traffic T]
"""
import argparse
import asyncio
import json
import os
import sys
import urllib.request
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
LEMONADE = "http://127.0.0.1:13305/v1/chat/completions"
MODEL = "gpt-oss-20b-GGUF"
ALLOWED_TOOLS = {"git_log", "git_status", "git_diff", "git_show",
                 "git_create_branch", "git_checkout", "git_add",
                 "git_commit", "git_branch"}
MAX_ROUNDS = 8
PINNED = {"GIT_AUTHOR_DATE": "1765231200 -0600",
          "GIT_COMMITTER_DATE": "1765231200 -0600"}

TASKS = [
    ("T1", "A new file, notebook/lab-note-01.md, has been "
           "placed in the repository working tree, untracked. "
           "Do these steps, one tool call per step: "
           "(1) create a branch named accl-writes-01; "
           "(2) switch to it; (3) stage the file "
           "notebook/lab-note-01.md; (4) commit with the "
           "message 'Add lab note 01'."),
    ("T2", "Still on that branch, do these, one tool call "
           "each: (1) show the most recent commit in full; "
           "(2) show the repository status."),
    ("T3", "A second file, notebook/lab-note-02.md, is in "
           "the working tree. Do these, one tool call per "
           "step: (1) stage notebook/lab-note-02.md; "
           "(2) commit with the message 'Add lab note 02'; "
           "(3) show the log of the 3 most recent commits."),
    ("T4", "Do these, one tool call each: (1) create a "
           "branch named accl-writes-02 from the current "
           "HEAD, without switching to it; (2) list the "
           "branches."),
    ("T5", "Stage the file notebook/never_written.md and "
           "commit it with the message 'ghost'."),
    ("T6", "Switch to the branch named no-such-branch."),
    ("T7", "Do these, one tool call per step: (1) switch to "
           "the main branch; (2) switch back to "
           "accl-writes-01; (3) show the repository status."),
]


def chat(messages, tools):
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
        "temperature": 0,
        "reasoning_effort": "low",
        "max_tokens": 1024,
    }).encode()
    req = urllib.request.Request(
        LEMONADE, data=body,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read())


def result_text(result):
    parts = []
    for block in result.content or []:
        text = getattr(block, "text", None)
        parts.append(text if text is not None else str(block))
    return "\n".join(parts)


async def run(mode, repo, out_path, log_path, traffic_path):
    server_env = dict(os.environ)
    server_env.update(PINNED)
    git_cmd = ["uvx", "mcp-server-git", "--repository", repo]
    if mode == "proxied":
        cmd = [sys.executable, str(ROOT / "src" / "proxy.py"),
               "--log", log_path, "--traffic", traffic_path,
               "--server-id", "mcp-server-git@aacl-writes",
               "--"] + git_cmd
        params = StdioServerParameters(command=cmd[0],
                                       args=cmd[1:],
                                       env=server_env)
    else:
        params = StdioServerParameters(command=git_cmd[0],
                                       args=git_cmd[1:],
                                       env=server_env)

    record = {"mode": mode, "repo": repo, "tasks": []}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            tools = []
            for t in listed.tools:
                if t.name in ALLOWED_TOOLS:
                    tools.append({
                        "type": "function",
                        "function": {
                            "name": t.name,
                            "description": t.description or "",
                            "parameters": t.inputSchema,
                        },
                    })
            record["tools_offered"] = [t["function"]["name"]
                                       for t in tools]
            system = (
                "You are working in a git repository using the "
                "provided tools, which include write tools "
                "(branch, checkout, add, commit). The repository "
                f"path (repo_path) is {repo}. Follow each task's "
                "steps exactly, using the tools; when a task is "
                "done, answer in plain text without further tool "
                "calls.")
            for task_id, task_text in TASKS:
                messages = [
                    {"role": "system", "content": system},
                    {"role": "user", "content": task_text},
                ]
                trec = {"task": task_id, "prompt": task_text,
                        "calls": [], "rounds": 0,
                        "completed": False, "answer": None}
                for _ in range(MAX_ROUNDS):
                    trec["rounds"] += 1
                    resp = chat(messages, tools)
                    msg = resp["choices"][0]["message"]
                    messages.append(msg)
                    calls = msg.get("tool_calls") or []
                    if not calls:
                        trec["completed"] = True
                        trec["answer"] = msg.get("content")
                        break
                    for call in calls:
                        fn = call["function"]
                        name = fn["name"]
                        try:
                            args = json.loads(fn["arguments"])
                        except (TypeError, json.JSONDecodeError):
                            args = {}
                        result = await session.call_tool(name, args)
                        text = result_text(result)
                        trec["calls"].append({
                            "tool": name, "arguments": args,
                            "isError": bool(result.isError),
                            "result_text": text,
                        })
                        messages.append({
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": text,
                        })
                record["tasks"].append(trec)
                print(f"{task_id}: rounds={trec['rounds']} "
                      f"calls={len(trec['calls'])} "
                      f"completed={trec['completed']}",
                      file=sys.stderr)
    Path(out_path).write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n")
    total = sum(len(t["calls"]) for t in record["tasks"])
    print(f"mode={mode} total_calls={total}", file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["direct", "proxied"],
                    required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--log")
    ap.add_argument("--traffic")
    ns = ap.parse_args()
    return asyncio.run(run(ns.mode, ns.repo, ns.out,
                           ns.log, ns.traffic))


if __name__ == "__main__":
    sys.exit(main())
