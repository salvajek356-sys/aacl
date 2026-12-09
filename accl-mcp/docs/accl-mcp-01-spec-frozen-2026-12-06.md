# ACCL-MCP-01 — Receipts for Agent Tool Calls at the MCP Layer: SPEC

Status: FROZEN — 2026-12-06. Prepared at Tony's direction
(2026-12-06, LinkedIn chat; decision recorded in MEMORY.md):
Tony asked for a new project that invents something or
advances the frontier and chose this option of four.
Tony froze it as drafted on 2026-12-06 at 20:38 CST in the
Substrate Research chat ("Freeze ACCL-MCP-01 as drafted",
options widget + text). Decisions D-1 to D-4 are DECIDED
as proposed (§9). The draft is preserved unchanged at
accl-mcp-01-spec-draft-2026-12-06.md. Amendments follow
the project rule: a correction is a new version, never a
silent edit. Nothing public, nothing sent. Build is
authorised by this freeze, in the order: preflight (§10)
first, then the §7 milestone build.

Working title: **ACCL-MCP-01**.

## 1. The question

ACCL's flagship question (2026-11-18): can an independent
party establish what an autonomous system was instructed to
execute, what actually executed, where it executed, and
whether the result satisfied the original contract?

Agents now execute through tools, and the tool boundary is
where that question is currently unanswerable. An agent's
own log is self-reported (E0): it says what the agent says
happened. **This project asks: can every MCP tool call carry
an execution contract before it runs and a receipt after it,
issued by a neutral proxy in the path, and can ACCL's
independent verifier check that chain — every contract
matched by exactly one receipt, every result matching its
hash, nothing orphaned, duplicated, or altered?**

## 2. The design (what v0.1 is)

1. **A transport-transparent proxy** between an MCP client
   and an MCP server. Either side connects to the proxy
   exactly as it would connect to the other; neither side is
   modified, wrapped, or reconfigured beyond its endpoint.
2. **Contract before the call.** On intercepting a
   `tools/call`, the proxy issues an execution contract:
   contract ID, tool name, SHA-256 of the canonicalised
   arguments, caller identity as presented, UTC time, target
   server identity as configured. Only then is the call
   forwarded, unaltered.
3. **Receipt after the call.** On the response, the proxy
   issues a receipt bound to the contract ID: SHA-256 of the
   canonicalised result, status (success / error), duration,
   endpoint. Contract and receipt are appended to a
   hash-chained log (each entry binds the previous entry's
   hash, in ACCL's canonical JSON form).
4. **Independent verifier.** A separate program — sharing no
   code path with the proxy — reads the log and the recorded
   traffic and checks the chain (§4). For deterministic
   tools in its registry, it additionally **re-executes** the
   call itself and compares results (§5).

## 3. Claims (the only claims v0.1 may make)

- **C-1 (Chain completeness):** every forwarded call has
  exactly one contract and exactly one receipt; there are no
  orphan contracts, orphan receipts, or duplicates.
- **C-2 (Integrity):** any post-hoc alteration of a recorded
  argument, result, status, or ordering in the log is
  detected by the verifier.
- **C-3 (Re-execution, deterministic tools only):** for a
  tool the verifier can itself run deterministically, the
  recorded result equals the verifier's own result.
- **No other claim is made.** In particular: the proxy
  *detects* tampering after the fact; it does not *prevent*
  a malicious server from returning a wrong result in the
  first place, and a receipt is not evidence the tool's
  answer was *correct* — only that this result is the one
  that came back for this contract (and, under C-3, that an
  independent re-execution agrees).

## 4. Bars (pre-registered; judged on the milestone, §7)

- **B-1 Transparency:** the milestone client and server run
  through the proxy **unmodified**; the proxied result is
  identical to a direct-connection baseline for every test
  call. Any required change to either side fails this bar —
  and triggers Kill Rule 1.
- **B-2 Completeness:** 100% of forwarded calls in the test
  set satisfy C-1 under the verifier. One orphan or duplicate
  fails the bar.
- **B-3 Tamper detection:** the verifier must catch **every**
  planted tamper in the pre-registered tamper set: (i) one
  altered result, (ii) one altered argument hash, (iii) one
  dropped receipt, (iv) one duplicated receipt, (v) two
  swapped log entries, (vi) one altered status. Any miss
  fails the bar — and triggers Kill Rule 2.
- **B-4 Re-execution:** for the milestone deterministic
  tool, the verifier's independent re-execution matches the
  recorded result on 100% of test calls.
- **B-5 Honest failure:** a server error and a refused /
  malformed call each still produce a receipt recording that
  outcome; the chain does not silently end at a failure.

## 5. Evidence discipline (stated up front, not negotiated later)

- The proxy's own contract/receipt log is **E1
  (Cross-checked)** at best: an artifact in the path,
  checked by an independent verifier. It is **not E2 by
  default.**
- **E2 (Corroborated)** is earned per-call, only where the
  verifier independently re-executes a deterministic tool
  and matches the result (C-3 / B-4).
- **E3 is not claimed** — not instantiable here.
- Verdicts stay decoupled and fail-closed, per the three
  locked ACCL architecture decisions (2026-11-18), which
  apply unchanged: independent computation by the verifier;
  no silent wraparound / no tolerated mismatch; all-checks-
  PASS with provenance INDETERMINATE = **PASS\***, and any
  artifact INDETERMINATE = overall **FAIL**.

## 6. Verdicts (pre-registered)

- **MCP-RECEIPTS-ESTABLISHED** — B-1 to B-5 all pass;
  milestone reported PASS* (provenance INDETERMINATE).
- **PARTIAL** — chain checks pass but re-execution (B-4) is
  not achieved; the E2 claim is withdrawn, E1 stands, and
  the gap is named.
- **NOT-ESTABLISHED** — any of B-1, B-2, B-3, or B-5 fails.
- **VOID** — no unmodified client/server pair can be made to
  run through the proxy at all in the milestone environment;
  VOID is a record about the design, not a result.

## 7. First milestone (the whole of v0.1)

One deterministic tool, end to end: a reference MCP server
carrying one deterministic tool (D-2), an unmodified client,
calls through the proxy, receipts issued, verifier confirms
independently — including re-execution — and the §4 tamper
set is planted and judged. Nothing beyond the milestone is
built under this spec.

## 8. Kill rules and scope exclusions

**Kill rules.**
1. **Transparency or redesign.** If the proxy cannot stay
   transport-transparent — either side needs modification to
   use it — the design is wrong. Stop and redesign; do not
   ship a wrapper nobody can adopt.
2. **Tamper miss.** If the verifier misses any planted
   tamper in the §4 set, v0.1 does not ship.
3. **Claim creep.** Any step that requires claiming E2
   without re-execution, or E3 at all, stops the work; the
   claim is withdrawn, not the bar moved.

**Scope exclusions — v0.1 is NOT:**
- Not a check of tool *semantics*: a faithfully receipted
  wrong answer passes C-1/C-2 and is only caught where C-3
  re-execution applies. Stated, not hidden.
- Not prevention, sandboxing, or policy enforcement; the
  proxy observes and records, it does not gate calls.
- Not identity or authorisation: caller identity is
  recorded as presented, never authenticated by v0.1.
- Not non-deterministic tools (no E2 path for them in v0.1),
  not streaming responses, not MCP resources / prompts /
  sampling — `tools/call` only.
- Not multi-server fan-out or multi-proxy chaining: one
  client, one proxy, one server.
- Not a publication, a product, or a Show HN item. The
  milestone record is the deliverable; anything public is
  Tony's separate call.

## 9. Decisions (DECIDED — Tony, 2026-12-06)

- **D-1 — Transport:** stdio first (the milestone
  environment), with streamable HTTP explicitly out of
  v0.1 scope. Decided as written.
- **D-2 — Milestone tool:** a small deterministic reference
  tool under our control (integer arithmetic / hashing over
  canonical inputs), so re-execution (B-4) is possible and
  unambiguous. Decided as written.
- **D-3 — Canonicalisation & hashing:** SHA-256 over ACCL's
  canonical JSON form (sorted keys, fixed separators,
  ASCII), hash-chained log. Decided as written.
- **D-4 — Verdict naming:** §6 names as written
  (ESTABLISHED / PARTIAL / NOT-ESTABLISHED / VOID, reported
  PASS*). Decided as written.

## 10. Freeze checklist

- [x] D-1 to D-4 decided by Tony — 2026-12-06, as proposed.
- [x] Preflight before build: proxy feasibility against a
      stock MCP client/server pair checked read-only, and
      the tamper set (§4, B-3) confirmed plantable in the
      log format — recorded before any build.
      (accl-mcp-01-preflight-record-2026-12-06.md —
      PREFLIGHT PASS, findings F-1..F-4.)
- [x] Tony's freeze sign-off recorded in this chat —
      2026-12-06 20:38 CST, Substrate Research chat.
- [x] Build authorised by this freeze, preflight first.

— End of Frozen Specification — FROZEN 2026-12-06 —
