# ACCL-MCP-01 — Receipts for Agent Tool Calls at the MCP Layer

v0.1 first milestone (spec §7), built and judged 2026-12-06 under
a spec frozen the same day. Frozen spec:
[`../docs/accl-mcp-01-spec-frozen-2026-12-06.md`](../docs/accl-mcp-01-spec-frozen-2026-12-06.md)

A stdlib-only transparent stdio proxy sits between a stock MCP
client and a stock MCP server. Before each `tools/call` is
forwarded it issues an execution contract; after the response, a
receipt bound to that contract. Both go into a hash-chained log.
An independent verifier (no shared code path with the proxy beyond
canonical-JSON/SHA-256 primitives) checks the chain, recomputes
every hash, cross-checks receipt status against the recorded
traffic, and **re-executes** the deterministic tool itself.

## Run it end to end

```bash
cd accl-mcp/01-milestone
python3 -m venv .venv
.venv/bin/python -m pip install 'mcp<2'   # recorded: mcp 1.30.0
.venv/bin/python run_milestone.py         # baseline + proxied + verify
.venv/bin/python tests/test_tampers.py    # B-3: six planted tampers
```

`run_milestone.py` runs the same client code twice — direct to
the server, then through the proxy (only the endpoint command
differs) — and runs the verifier on the proxied evidence.
Outputs land in `evidence/`:

- `client-direct.json` / `client-proxied.json` — client-observed
  results in both configurations (B-1 compares them)
- `receipt-log.jsonl` — the hash-chained contract/receipt log
- `traffic.jsonl` — the proxy's verbatim record of forwarded
  requests/responses (the verifier's cross-check source)
- `verification.json` — verifier report on the judged evidence
- `milestone-summary.json`, `tamper-results.json` — judged numbers

Verify any log/traffic pair yourself:

```bash
/usr/bin/python3 src/verifier.py --log evidence/receipt-log.jsonl \
    --traffic evidence/traffic.jsonl
```

Exit 0 = PASS, 1 = FAIL (fail-closed).

## Layout

- `src/server.py` — reference MCP server (official SDK), one
  deterministic tool `int_arith`, strict int32, overflow rejected;
  op `boom` raises a deterministic server error
- `src/client.py` — stock SDK test client / driver (6 test calls:
  3 successes, overflow error, server error, malformed call)
- `src/proxy.py` — the transparent proxy (stdlib only, NOT SDK)
- `src/verifier.py` — the independent verifier (stdlib only)
- `src/canon.py` — the only shared module: ACCL canonical JSON +
  SHA-256 + strict parsing

## Evidence language (spec §5)

The proxy log is **E1** (cross-checked). **E2** is earned per-call
only where the verifier's re-execution matches (B-4). **E3 is
never claimed.** A PASS is reported **PASS\*** — provenance of
physical execution remains INDETERMINATE.
