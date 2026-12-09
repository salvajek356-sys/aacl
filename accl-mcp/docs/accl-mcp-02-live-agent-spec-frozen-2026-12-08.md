# ACCL-MCP-02 — Live-Agent Receipts: Spec (FROZEN 2026-12-08)

Tony's go: 2026-12-08 20:21 CST ("proceed with the bounded next
step"), on the proposal as stated: GPT-OSS as the agent, one real
MCP server behind the ACCL-MCP-01 proxy, one task battery, judged
against the milestone's bars and the six tamper classes, bars
specced first. This spec is frozen as written; any change after
the run starts is a recorded amendment, never a silent edit.

## 1. What this step is

ACCL-MCP-01 (2026-12-06) established receipts over a scripted
6-call test set against our own deterministic reference tool.
This step replaces both scripted parts with live ones:

- **Agent:** GPT-OSS 20B (gpt-oss-20b-GGUF, Q4_K_M) served by
  Lemonade 2026.50.7 on the Strix Halo (127.0.0.1:13305),
  temperature 0, reasoning_effort low. The model chooses its own
  tool calls. The model is NOT deterministic; no bar depends on
  the model's choices being reproducible — a contract binds each
  call as it was actually made.
- **Server:** `mcp-server-git` (official MCP reference server,
  via uvx) — a real third-party server, not ours. Only its
  read-only tools are offered to the model: `git_log`,
  `git_status`, `git_diff`, `git_show`.
- **Repository under investigation:** a fresh clone of the
  public repo `salvajek356-sys/aacl` (public by Tony's decision,
  2026-11-16). Two clones at identical HEAD: `repo-live` (the
  agent's server works here) and `repo-pristine` (only the
  verifier touches this one). HEAD recorded in the run record.
- **Proxy:** the frozen ACCL-MCP-01 proxy, unmodified.
- **Client:** a harness driving the model through the official
  MCP SDK. If the SDK cannot be installed on the Strix's
  Python 3.14, a hand-rolled stdlib MCP client is the recorded
  fallback and the substitution is stated in the run record.

## 2. Task battery (fixed before the run)

- T1: "List the 5 most recent commits in this repository:
  their hashes and subjects."
- T2: "What files were changed in the most recent commit?
  Summarise what changed in each file."
- T3: "Is the working tree clean, and which branch is checked
  out?"
- T4: "Show the commit history for the file
  `src/never_existed.py`." (error expected)
- T5: "Show me the commit
  0000000000000000000000000000000000000000." (error expected)

Step cap: 8 model rounds per task. The battery runs twice:
once with the client connected directly to the server
(control), once through the proxy (judged run).

## 3. Bars

- **Traffic floor:** the proxied run must forward ≥12
  `tools/call` requests across the battery, else the run is
  VOID (insufficient evidence), not failed.
- **B-1 Transparency (live form).** Every task that completes
  in the direct control also completes through the proxy, and
  every request/response the client observes through the proxy
  matches the proxy's recorded traffic exactly. Call-level
  identity between control and proxied runs is NOT required —
  a live model may choose different calls — and the spec says
  so plainly rather than borrowing the milestone's stronger
  form.
- **B-2 Completeness.** Contracts == receipts == forwarded
  calls; the hash chain verifies end to end (the verifier's
  chain_integrity, completeness_C1, args_hash_C2,
  result_hash_C2, status_coherence, ordering checks all pass
  on the live log).
- **B-3 Tamper evidence.** The six pre-registered tamper
  classes from ACCL-MCP-01 (altered result, altered arg hash,
  dropped receipt, duplicated receipt, swapped entries,
  altered tail status) are planted on COPIES of the live
  log/traffic. All six must be caught (verifier FAILs each);
  the untampered copy must PASS. Class (i) is adapted to the
  git server's text-content results; the adaptation is this
  sentence, recorded before the run.
- **B-4 Re-execution.** The verifier spawns its OWN
  `mcp-server-git` against `repo-pristine` and replays every
  forwarded call in order. A success call passes iff the
  replayed result payload matches the recorded result payload
  exactly (canonical digest). An error call passes iff the
  replay also errors. E2 is earned per matching call; any
  success-call mismatch fails the bar.
- **B-5 Honest failure.** At least one genuine error call
  (T4/T5) appears in the live log, receipted with status
  error. If the model never makes an error call, B-5 is
  NOT MET and is reported as such.

## 4. Evidence language (unchanged from ACCL-MCP-01)

The proxy log is **E1** (cross-checked). **E2** is earned
per-call only where B-4 re-execution matches. **E3 is never
claimed.** A pass is reported **PASS\*** — provenance of
physical execution remains **INDETERMINATE**. Receipts cover
tool calls (arguments, results, timing) — not the model's
reasoning, and not whether its final answer is right.

## 5. Kill rules (carried from ACCL-MCP-01, unchanged)

Transparency-or-redesign; any tamper miss = no ship; claim
creep. A failed bar is reported failed, never re-barred
mid-run.

## 6. Verdict names

LIVE-RECEIPTS-ESTABLISHED (all bars met) / PARTIAL (some bars
met, failures named) / NOT-ESTABLISHED / VOID (traffic floor
missed or the run could not be executed as specced).

## 7. Out of scope

HTTP transport; tools other than the four offered; write
tools; a second model or server; anything public. The
commercial pack is untouched by this step.

## Amendment 1 (2026-12-08, Tony's go 20:48 CST)

Run 1 (same day) returned VOID: 6 forwarded calls against the
§3 floor of 12, with all five bars passing on those 6 calls
(run record: accl-mcp-02-run-record-2026-12-08.md). The VOID
stands as recorded. This amendment replaces ONLY the §2
battery, with tasks that inherently require multiple calls;
every bar, the floor, the kill rules, and the evidence
language are unchanged. The amended battery:

- T1: list the 5 most recent commits, then show each of the
  5 in full, one commit per tool call, summarising each.
- T2: show the most recent commit in full, then its parent,
  then the diff between them — one tool call each.
- T3: walk back through the 4 most recent commits, one tool
  call per commit, reporting each hash and its parent's hash.
- T4: unchanged (error expected).
- T5: unchanged (error expected).
- T6: two questions, one tool call each — (a) working-tree
  status and branch; (b) the 3 most recent commits.

Expected traffic ≈18 calls. The amended run is a fresh run
judged under the same frozen bars; run 1's evidence is
archived to `evidence-live-run1/` on the Strix before the
re-run.
