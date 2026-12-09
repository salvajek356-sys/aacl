#!/usr/bin/env python3
"""One-off live capture (Tony's request, 2026-12-08): GPT-OSS
drives the official mcp-server-fetch, through the frozen
ACCL-MCP-01 proxy, against substrateresearch.org itself.
Records the client-observed exchange; the proxy writes the
contract/receipt log and traffic as usual.

Usage: agent_fetch.py --out capture.json --log L --traffic T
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
MAX_ROUNDS = 6

TASKS = [
    ("S1", "Fetch https://substrateresearch.org/publications/ "
           "and list the titles of the publications you find "
           "there."),
    ("S2", "Fetch https://substrateresearch.org/publications/"
           "the-record-that-survives-tampering/ and tell me: "
           "what does the report claim was established, and "
           "what limits does it state?"),
]


def chat(messages, tools):
    body = json.dumps({
        "model": MODEL, "messages": messages, "tools": tools,
        "tool_choice": "auto", "temperature": 0,
        "reasoning_effort": "low", "max_tokens": 1024,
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


async def run(out_path, log_path, traffic_path):
    cmd = [sys.executable, str(ROOT / "src" / "proxy.py"),
           "--log", log_path, "--traffic", traffic_path,
           "--server-id", "mcp-server-fetch@substrateresearch",
           "--", "uvx", "mcp-server-fetch"]
    params = StdioServerParameters(command=cmd[0], args=cmd[1:])
    record = {"tasks": []}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            tools = [{
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": t.inputSchema,
                },
            } for t in listed.tools if t.name == "fetch"]
            record["tools_offered"] = [t["function"]["name"]
                                        for t in tools]
            system = (
                "You can fetch web pages with the fetch tool. "
                "Use it to answer each task; when you have the "
                "page, answer in plain text without further "
                "tool calls.")
            for task_id, task_text in TASKS:
                messages = [
                    {"role": "system", "content": system},
                    {"role": "user", "content": task_text},
                ]
                trec = {"task": task_id, "prompt": task_text,
                        "calls": [], "completed": False,
                        "answer": None}
                for _ in range(MAX_ROUNDS):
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
                        try:
                            args = json.loads(fn["arguments"])
                        except (TypeError, json.JSONDecodeError):
                            args = {}
                        result = await session.call_tool(
                            fn["name"], args)
                        text = result_text(result)
                        trec["calls"].append({
                            "tool": fn["name"],
                            "arguments": args,
                            "isError": bool(result.isError),
                            "result_chars": len(text),
                            "result_head": text[:300],
                        })
                        messages.append({
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": text,
                        })
                record["tasks"].append(trec)
                print(f"{task_id}: calls={len(trec['calls'])} "
                      f"completed={trec['completed']}",
                      file=sys.stderr)
    Path(out_path).write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--traffic", required=True)
    ns = ap.parse_args()
    return asyncio.run(run(ns.out, ns.log, ns.traffic))


if __name__ == "__main__":
    sys.exit(main())
