"""ACCL-MCP-01 stock test client (official Python MCP SDK).

Runs UNMODIFIED in both configurations — direct-to-server
(baseline) and through-proxy. The ONLY difference between the
two runs is the endpoint configuration passed on the command
line (the server command it is told to launch), which spec
ACCL-MCP-01 §2.1 expressly allows.

Usage:
  client.py --out results.json -- <server command...>
"""
import argparse
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# The judged test set: successes, an int32-overflow error, a
# genuine server error (boom), and a malformed call (a is a
# string, not an integer — server-side validation refuses it).
TEST_CALLS = [
    {"op": "add", "a": 2, "b": 40},
    {"op": "mul", "a": -7, "b": 6},
    {"op": "sub", "a": 5, "b": 9},
    {"op": "add", "a": 2147483647, "b": 1},
    {"op": "boom", "a": 1, "b": 1},
    {"op": "add", "a": "not-an-integer", "b": 1},
]


async def run(server_command, out_path):
    params = StdioServerParameters(command=server_command[0],
                                   args=server_command[1:])
    records = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            records.append({"event": "tools/list",
                            "tools": [t.name for t in tools.tools]})
            for args in TEST_CALLS:
                result = await session.call_tool("int_arith", args)
                records.append({
                    "event": "tools/call",
                    "tool": "int_arith",
                    "arguments": args,
                    "result": json.loads(result.model_dump_json()),
                })
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(records, fh, indent=2, sort_keys=True)
    print(f"client: {len(TEST_CALLS)} calls written to {out_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("command", nargs=argparse.REMAINDER)
    ns = ap.parse_args()
    cmd = ns.command[1:] if ns.command[:1] == ["--"] else ns.command
    if not cmd:
        ap.error("missing server command after --")
    asyncio.run(run(cmd, ns.out))


if __name__ == "__main__":
    main()
