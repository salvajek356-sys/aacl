#!/usr/bin/env python3
"""ACCL-MCP-02 agent harness.

A stock MCP SDK client connected either directly to
mcp-server-git or through the frozen ACCL-MCP-01 proxy. A live
model (GPT-OSS 20B via Lemonade, OpenAI-compatible API) drives:
it receives the server's read-only git tools and a task, chooses
its own calls, and answers from the results. The harness records
every client-observed call result for the B-1 comparison.

Usage:
  agent_client.py --mode direct|proxied --repo PATH \
      --out client.json [--log L --traffic T]
"""
import argparse
import asyncio
import json
import sys
import urllib.request
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
LEMONADE = "http://127.0.0.1:13305/v1/chat/completions"
MODEL = "gpt-oss-20b-GGUF"
ALLOWED_TOOLS = {"git_log", "git_status", "git_diff", "git_show"}
MAX_ROUNDS = 8

TASKS = [
    ("T1", "First list the 5 most recent commits in this "
           "repository. Then examine each of those 5 commits "
           "in full, using a separate tool call for each "
           "commit, and summarise what each one changed."),
    ("T2", "Do these three things, one tool call for each: "
           "(1) show the most recent commit in full; "
           "(2) show its parent commit in full; (3) show the "
           "diff of the most recent commit against its parent."),
    ("T3", "Walk back through the 4 most recent commits one "
           "at a time. For each commit, use a separate tool "
           "call to show it, and report its hash and its "
           "parent's hash."),
    ("T4", "Show the commit history for the file "
           "src/never_existed.py."),
    ("T5", "Show me the commit "
           "0000000000000000000000000000000000000000."),
    ("T6", "Answer two separate questions, using one tool "
           "call for each: (a) is the working tree clean and "
           "which branch is checked out? (b) what are the 3 "
           "most recent commits?"),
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
    git_cmd = ["uvx", "mcp-server-git", "--repository", repo]
    if mode == "proxied":
        cmd = [sys.executable, str(ROOT / "src" / "proxy.py"),
               "--log", log_path, "--traffic", traffic_path,
               "--server-id", "mcp-server-git@aacl-live",
               "--"] + git_cmd
        params = StdioServerParameters(command=cmd[0],
                                       args=cmd[1:])
    else:
        params = StdioServerParameters(command=git_cmd[0],
                                       args=git_cmd[1:])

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
                "You are investigating a git repository using the "
                "provided tools. The repository path (repo_path) "
                f"is {repo}. Use the tools to answer each task; "
                "when you have enough information, answer in "
                "plain text without further tool calls.")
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
