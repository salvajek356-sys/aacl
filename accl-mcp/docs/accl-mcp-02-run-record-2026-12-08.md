# ACCL-MCP-02 — Run Record (2026-12-08)

Spec: `accl-mcp-02-live-agent-spec-frozen-2026-12-08.md`
(Tony's go 2026-12-08 20:21 CST). Run on the Strix Halo,
window `mcp02` of tmux session `Muse`. Code and evidence:
Strix `~/accl-mcp-02/` (evidence in `evidence-live/`); a copy
of the code also sits at `~/workspace/accl-mcp-02/` on the VM.

## Verdict: VOID — insufficient evidence (traffic floor)

The proxied battery forwarded **6 tools/call requests**; the
frozen floor was ≥12. Per spec §3 and §6 the run is VOID —
not failed, not passed. The battery under-generated traffic
because GPT-OSS answered nearly every task with a single,
sufficient call.

## What the 6 calls did show (signal, NOT a verdict)

Every bar passed on the calls that occurred:

- **B-1** task equivalence true; client-observed results
  matched the recorded traffic exactly, 6/6.
- **B-2** verifier generic checks: zero failures (chain,
  completeness, arg/result hashes, status coherence,
  ordering all clean on the live log).
- **B-3** all six tamper classes caught on copies of the
  LIVE log/traffic; the untampered copy PASSed.
- **B-4** re-execution 6/6: the verifier's own mcp-server-git,
  against the pristine clone, reproduced every recorded
  result payload exactly (repo-path normalisation as specced).
- **B-5** 2 genuine error calls (T4 nonexistent path, T5 zero
  hash), both receipted with status error.

Repository: salvajek356-sys/aacl @
4da6cfea1353d533df773ae6fa5573f18d75aad6 (both clones).
Direct control: 7 calls, all 5 tasks completed. Proxied:
6 calls, all 5 tasks completed.

## Attempt history (kept, per house discipline)

1. First launch died before the battery on a harness bug
   (StdioServerParameters positional-arg TypeError in
   agent_client.py). Fixed; no judged traffic existed.
2. Second launch is the run recorded above.

## Proposed next step (NOT authorised by this record)

Amendment 1 to the battery only — bars unchanged: tasks that
inherently require multiple calls (show each of the last 5
commits individually; per-file histories for three named
files; a diff between two named commits), targeting ≥18
forwarded calls, then a fresh run judged under the same
frozen bars. Awaits Tony's go.

---

## Amendment 1 run (Tony's go 2026-12-08 20:48 CST)

Amendment 1 was written into the spec (battery only; bars,
floor, kill rules unchanged) and the amended battery ran the
same evening. Run-1 evidence archived on the Strix at
`evidence-live-run1/`; this run's evidence is in
`evidence-live/`.

## Verdict: LIVE-RECEIPTS-ESTABLISHED — PASS\*
## (provenance INDETERMINATE)

- **Traffic:** 13 forwarded calls (floor 12 cleared); direct
  control 14 calls; all 6 tasks completed in both runs.
  Repo aacl @ 4da6cfea1353d533df773ae6fa5573f18d75aad6,
  both clones identical.
- **B-1 met:** task equivalence true; client-observed
  results matched recorded traffic exactly, 13/13.
- **B-2 met:** verifier generic checks, zero failures.
- **B-3 met:** clean copy PASS; all six tampers caught —
  (i) result_hash_C2 + reexecution_live; (ii) args_hash_C2 +
  chain_integrity; (iii) chain_integrity + completeness_C1;
  (iv) chain_integrity + completeness_C1; (v)
  chain_integrity; (vi) chain_integrity + status_coherence
  (the F-2 check, on live traffic).
- **B-4 met:** re-execution 13/13 — the verifier's own
  mcp-server-git against the pristine clone reproduced every
  recorded result payload exactly. E2 earned per call.
- **B-5 met:** 1 genuine error call in this run, receipted
  with status error.

What this establishes: the ACCL-MCP-01 receipt machinery
holds unchanged when both scripted ends are replaced by live
ones — a local model choosing its own calls, and a real
third-party MCP server. What it does not establish: anything
about the model's reasoning or the correctness of its final
answers; provenance of physical execution remains
INDETERMINATE; E3 was not claimed. The proxy log is E1;
E2 attaches per-call via B-4, as specced.
