"""ACCL-MCP-01 reference MCP server (official Python MCP SDK).

One deterministic tool, D-2: integer arithmetic over canonical
inputs, strict signed-int32 semantics. Overflow is REJECTED
(ACCL locked architecture decision) — it surfaces as a tool
error, never wraparound. The `boom` op raises deterministically
so the B-5 honest-failure test has a genuine server error.
This file is used UNMODIFIED in both direct and proxied runs.
"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("accl-mcp-01-reference")

INT32_MIN = -2147483648
INT32_MAX = 2147483647


@mcp.tool()
def int_arith(op: str, a: int, b: int) -> int:
    """Deterministic integer arithmetic with int32 semantics.

    op in {add, sub, mul}; op == 'boom' raises a deterministic
    server error. Inputs and results outside signed int32 are
    rejected (overflow is an error outcome, never wraparound).
    """
    if op == "boom":
        raise RuntimeError("deterministic server error (boom)")
    for v in (a, b):
        if v < INT32_MIN or v > INT32_MAX:
            raise OverflowError("input outside signed int32 range")
    if op == "add":
        result = a + b
    elif op == "sub":
        result = a - b
    elif op == "mul":
        result = a * b
    else:
        raise ValueError(f"unknown op: {op}")
    if result < INT32_MIN or result > INT32_MAX:
        raise OverflowError("int32 overflow rejected")
    return result


if __name__ == "__main__":
    mcp.run()
