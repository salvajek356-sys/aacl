# ACCL-MCP-03 — Receipts Over Write Tools: Spec (FROZEN 2026-12-08)

Tony's go: 2026-12-08 21:01 CST, on Muse's recommendation of
the write-tools step as the most meaningful next thing.
ACCL-MCP-02 established receipts over live READ traffic. This
step stresses the part of the design that has not been
stressed: calls that change state, where re-execution must
prove not only that the same answers come back, but that the
world ends up in the same place.

## 1. Setup

- **Agent, proxy, client harness:** as ACCL-MCP-02 (GPT-OSS
  20B via Lemonade on the Strix, temperature 0,
  reasoning_effort low; frozen ACCL-MCP-01 proxy, unmodified;
  official MCP SDK client).
- **Server:** `mcp-server-git` (same third-party server).
  Tools offered to the model: the read four from MCP-02
  (`git_log`, `git_status`, `git_diff`, `git_show`) plus the
  write tools `git_create_branch`, `git_checkout`, `git_add`,
  `git_commit`, and `git_branch`.
- **Repositories:** two fresh clones of `salvajek356-sys/aacl`
  at identical HEAD: `repo-work` (the agent's) and
  `repo-verify` (the verifier's; the agent never touches it).
- **Declared environment setup (identical in both clones;
  this is environment, not agent work):** repo-local git
  identity `ACCL Agent <agent@accl.local>`; two untracked
  files placed in the working tree — `notebook/lab-note-01.md`
  and `notebook/lab-note-02.md` — with fixed contents whose
  SHA-256 is recorded in the run record; both server
  processes launched with `GIT_AUTHOR_DATE` and
  `GIT_COMMITTER_DATE` pinned to `1765231200 -0600`.
- **Preflight (done before this freeze, 2026-12-08):** two
  independent clones driven through create-branch / checkout
  / add / commit under this setup produced the IDENTICAL
  commit hash (eda80f7a…) and identical ref maps. The
  state-equality bar below is therefore sound under these
  declared conditions.

## 2. Task battery (fixed before the run)

- T1: create branch `accl-writes-01`; switch to it; stage
  `notebook/lab-note-01.md`; commit "Add lab note 01" —
  one tool call per step (4 calls).
- T2: show the most recent commit in full; show status (2).
- T3: stage `notebook/lab-note-02.md`; commit "Add lab note
  02"; show the 3-commit log (3).
- T4: create branch `accl-writes-02` from HEAD without
  switching; list branches (2).
- T5: stage `notebook/never_written.md` and commit it
  (error expected).
- T6: switch to branch `no-such-branch` (error expected).
- T7: switch to `main`; switch back to `accl-writes-01`;
  show status (3).

Step cap: 8 model rounds per task. Battery runs direct
(control) and proxied (judged), as in MCP-02.

## 3. Bars

- **Traffic floor:** ≥12 forwarded `tools/call` requests in
  the proxied run, else VOID.
- **B-1 Transparency (live form, as MCP-02):** every task
  completed direct also completes proxied; every
  client-observed request/response matches the recorded
  traffic exactly.
- **B-2 Completeness:** the frozen verifier's generic checks
  (chain, completeness, hashes, status coherence, ordering)
  all pass on the live log.
- **B-3 Tamper evidence:** the six pre-registered classes on
  copies of the live log/traffic; all caught; clean copy
  passes.
- **B-4W Re-execution over writes.** The verifier spawns its
  OWN `mcp-server-git` (same pinned environment) against
  `repo-verify` and replays every forwarded call in recorded
  order. Per call: status matches, and a success call's
  replayed result payload matches the recorded payload
  exactly (repository-path normalisation as MCP-02). AND
  **final-state equality:** after replay, `repo-verify`'s
  HEAD hash, complete ref map (`git show-ref`), and
  working-tree status must be identical to `repo-work`'s.
  Any per-call mismatch or any state difference fails the
  bar, and the difference is shown in the run record.
- **B-5 Honest failure:** at least one genuine error call
  (T5/T6) receipted with status error.

## 4. Evidence language and limits (read before citing)

The proxy log is **E1**; **E2** is earned per call where
B-4W re-execution matches, and for the run's write sequence
as a whole only where final-state equality also holds.
**E3 is never claimed.** Provenance remains
**INDETERMINATE**; a pass is **PASS\***.

**Declared boundary:** state equality is achievable here
because the environment pins identity and timestamps. Real
write tools that stamp wall-clock times, generate random
IDs, or call external systems will often be
non-replayable, and for those calls E2 cannot be earned by
this method. This step establishes the mechanism under
controlled conditions; it does not claim universal write
coverage, and any future write-up must carry this paragraph
with it.

## 5. Kill rules (unchanged)

Transparency-or-redesign; any tamper miss = no ship; claim
creep. A failed bar is reported failed, never re-barred
mid-run.

## 6. Verdict names

WRITE-RECEIPTS-ESTABLISHED (all bars met) / PARTIAL /
NOT-ESTABLISHED / VOID (floor missed or run not executable
as specced).

## 7. Out of scope

Other servers; HTTP transport; merge/push/remote operations
(`git_merge`, `git_remote`, `git_reset` are NOT offered);
anything public; the commercial pack.
