# ACCL-MCP-01 — §7 Milestone Run Record

Status: RUN COMPLETE — 2026-12-06. Built and judged under
the frozen ACCL-MCP-01 spec (frozen 2026-12-06, 20:38 CST),
in the freeze's order: preflight
first (`accl-mcp-01-preflight-record-2026-12-06.md`, PASS
with findings F-1..F-4), then this build. Frozen spec:
`accl-mcp-01-spec-frozen-2026-12-06.md` (its §10 preflight
checklist item is now checked, citing the preflight record —
the only edit made to the frozen spec, a checklist record,
not a text change). Nothing public, nothing sent.

**Verdict: MCP-RECEIPTS-ESTABLISHED — reported PASS\*
(provenance INDETERMINATE). All five bars pass.**

## Environment

- Machine: this VM, Linux 7.0.0-44-generic x86_64
- Python 3.12.3 (system and venv)
- Official Python MCP SDK: **mcp 1.30.0** (pydantic 2.14.4),
  installed per preflight P-1 into a project venv
  (a `.venv` in the build directory) because the system Python
  is externally managed (PEP 668) and refused a system-wide
  install. Note, recorded honestly: an unpinned
  `pip install mcp` first resolved mcp 2.3.0, whose SDK API
  renames FastMCP; the build pinned `mcp<2` and used 1.30.0.
  The SDK is used ONLY for the stock client and the
  reference server (P-1). The proxy and verifier run on
  `/usr/bin/python3`, standard library only (P-2).
- Build home: a fresh working directory (P-3 — no
  /tmp preflight probe files reused); its contents are the
  `accl-mcp/01-milestone/` folder of this repository.

## What was built (§7, nothing beyond it)

- **Reference server** (`src/server.py`, SDK): one
  deterministic tool `int_arith` (D-2) — add/sub/mul over
  canonical integer inputs, strict signed-int32; overflow is
  REJECTED as an error outcome, never wraparound (ACCL
  locked decision). Op `boom` raises a deterministic server
  error for the B-5 test.
- **Stock client** (`src/client.py`, SDK): the test driver,
  run UNMODIFIED in both configurations; only its endpoint
  configuration (the command it launches) differs. Test set:
  6 calls — add 2+40, mul −7×6, sub 5−9, an int32-overflow
  add, the `boom` server error, and a malformed call
  (non-integer argument, refused by server validation).
- **Proxy** (`src/proxy.py`, stdlib only, NOT SDK-based):
  stdio seat — client names the proxy as its server command,
  proxy launches the real server. Forwards ORIGINAL BYTES
  (R-3; hashes from a strictly parsed copy), protocol stdout
  kept pure (R-2), responses correlated by JSON-RPC `id`
  (R-1). Only `tools/call` is intercepted: contract before
  forwarding (contract ID, tool, SHA-256 of canonicalised
  arguments, caller as presented — recorded as `mcp`, the
  SDK client's presented clientInfo name — UTC time, server
  identity as configured); receipt after the response
  (bound contract ID, SHA-256 of the canonicalised full
  JSON-RPC result object, status, duration, endpoint).
  Hash-chained log (`evidence/receipt-log.jsonl`, 12 entries:
  6 contracts + 6 receipts); forwarded traffic recorded
  separately (`evidence/traffic.jsonl`, spec §2.4).
  Strict parsing (F-4): duplicate members / NaN / Infinity
  rejected; a canonicalisation failure would produce an
  error receipt, never a dropped call (no such case arose
  in the judged test set).
- **Independent verifier** (`src/verifier.py`, stdlib only):
  shares no code path with the proxy beyond `src/canon.py`
  (ACCL canonical JSON + SHA-256 + strict parsing — the
  sharing ACCL's architecture decisions allow). Named
  checks: chain_integrity, completeness_C1, args_hash_C2,
  result_hash_C2, **status_coherence** (F-2, build-binding:
  receipt status cross-checked against the recorded
  traffic's JSON-RPC error / `isError` and against result
  presence — implemented as an explicit named check),
  ordering, and reexecution_B4 (the verifier re-implements
  the int32 arithmetic itself, from the tool's contract).

## Per-bar results (§4)

- **B-1 Transparency — PASS.** Proxied client-observed
  results are identical to the direct-connection baseline
  for every test call (6/6; `client-direct.json` ==
  `client-proxied.json`, full record equality). Client and
  server code unmodified; only the client's endpoint
  command differed. Kill Rule 1 not triggered.
- **B-2 Completeness — PASS.** 6 forwarded calls, 6
  contracts, 6 receipts; verifier completeness_C1 found no
  orphan, no duplicate (100%).
- **B-3 Tamper detection — PASS, 6/6 caught** (planted on
  copies in `tests/tamper-work/`; the judged originals were
  never altered; an untampered copy PASSes). Catch map:
  - (i) altered result → **result_hash_C2** (recomputed
    hash mismatch) and **reexecution_B4** (verifier computed
    42, recorded 43). Two independent catches.
  - (ii) altered argument hash → **args_hash_C2**
    (recomputed hash mismatch) and **chain_integrity**
    (entry hash mismatch). Two independent catches.
  - (iii) dropped receipt → **completeness_C1** (contract
    with no receipt; 5 receipts for 6 calls) and
    **chain_integrity** (seq / prev-hash break).
  - (iv) duplicated receipt → **completeness_C1** (2
    receipts for one contract; 7 for 6 calls) and
    **chain_integrity**.
  - (v) two swapped entries → **chain_integrity** (prev-hash
    binding fails at both swap points).
  - (vi) altered status, planted on the **TAIL receipt**
    (the F-2 case) → **status_coherence** (receipt status
    'success' vs recorded traffic status 'error' on
    contract-0006) and **chain_integrity** (tail entry's own
    hash mismatch). The F-2 named check fired as required.
  Kill Rule 2 not triggered.
- **B-4 Re-execution — PASS.** The verifier's independent
  arithmetic matched the recorded result on 6/6 test calls
  (100%), successes and error outcomes alike.
- **B-5 Honest failure — PASS.** Three error calls each
  produced a receipt recording status `error`, and the chain
  continued past them: the int32-overflow add
  (contract-0004), the `boom` server error (contract-0005),
  and the malformed non-integer call (contract-0006). The
  chain does not silently end at a failure (12/12 entries,
  verifier PASS on the full log).

## Verdict and evidence language (§5, §6)

All of B-1..B-5 pass → **MCP-RECEIPTS-ESTABLISHED**,
reported **PASS\***: every implemented check passes and
provenance remains INDETERMINATE. The contract/receipt log
is **E1 (Cross-checked)**. **E2 (Corroborated)** is earned
per-call for all 6 milestone calls, only via B-4
re-execution by the independent verifier. **E3 is not
claimed.** No kill rule triggered; Kill Rule 3 (claim
creep) was not approached — no claim beyond C-1..C-3 is
made anywhere in this record.

## Honesty notes

- **Single-artifact tamper assumption (from the preflight,
  carried at full size):** every B-3 catch assumes the
  tamper alters ONE artifact. An attacker who rewrites the
  log AND the recorded traffic consistently defeats the
  log↔traffic cross-checks; only B-4 re-execution speaks to
  that case (and it covers the milestone tool's calls).
  This is inside the spec's stated limits — the log is E1,
  detection is post-hoc, provenance is INDETERMINATE — and
  the milestone does not overclaim past it.
- The proxy *detects* post-hoc alteration; it does not
  prevent a malicious server returning a wrong result in
  the first place, and no receipt here is evidence a tool's
  answer was correct beyond what B-4 re-execution checks
  for this one deterministic tool (spec §3).
- Caller identity is recorded as presented (`mcp`), never
  authenticated (spec §8).
- Number spelling (F-3): the integer-only milestone makes
  the `2` vs `2.0` canonicalisation distinction moot; no
  float-carrying tool was added.
- The SDK version note in Environment above: the milestone
  pair ran on mcp 1.30.0, not the initially resolved 2.3.0.
  Recorded so the record says what actually ran.

## Deliverables

- Code + tamper tests: `accl-mcp/01-milestone/` in this
  repository (`src/`, `run_milestone.py`,
  `tests/test_tampers.py`, README with
  stranger-runnable instructions)
- Evidence: `accl-mcp/01-milestone/evidence/` (client
  direct/proxied results, receipt log, traffic record,
  verification report, milestone summary, tamper results)
- This run record; frozen spec §10 checklist updated
  (preflight item checked, checklist record only).

— End of Run Record — 2026-12-06 —
