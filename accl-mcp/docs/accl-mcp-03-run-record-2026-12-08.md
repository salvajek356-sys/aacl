# ACCL-MCP-03 — Run Record (2026-12-08)

Spec: `accl-mcp-03-write-tools-spec-frozen-2026-12-08.md`
(Tony's go 2026-12-08 21:01 CST). Run on the Strix Halo,
tmux `Muse` window `mcp03`. Code/evidence: Strix
`~/accl-mcp-03/` (evidence in `evidence-w/`); code copy at
`~/workspace/accl-mcp-03/` on the VM.

## Verdict: WRITE-RECEIPTS-ESTABLISHED — PASS\*
## (provenance INDETERMINATE)

- **Traffic:** 18 forwarded calls (floor 12); direct control
  also 18; all 7 tasks completed in both runs. Starting HEAD
  (all three clones): 4da6cfea1353d533df773ae6fa5573f18d75aad6.
  Setup files SHA-256: lab-note-01 e0ab016d…, lab-note-02
  f0db49c3… (full hashes in evidence-w/write-summary.json).
- **B-1 met:** task equivalence true; traffic match 18/18.
- **B-2 met:** generic checks, zero failures.
- **B-3 met:** clean copy PASS; all six tamper classes
  caught on copies of the live write-traffic log.
- **B-4W met:** per-call re-execution 18/18 matched, AND
  final-state equality held — after replay, the verify
  clone's HEAD was **65b3e327c1775579c79e9954b218153d71496dd9**,
  byte-identical to the work clone's HEAD, with identical
  ref maps, identical working-tree status, and the same
  branch checked out (accl-writes-01). The agent's two
  commits, two created branches, and checkout sequence were
  reproduced exactly by the verifier's independent replay.
- **B-5 met:** 2 genuine error calls receipted as errors
  (staging a nonexistent file; switching to a nonexistent
  branch).

## Design note kept with the record

Write replay is not idempotent, so the verifier restores the
verify clone's specced starting state from a snapshot tar
before every verification run (including each tamper case).
The declared boundary from spec §4 stands: state equality
was achievable because identity and timestamps were pinned;
write tools that stamp wall-clock time or generate random
IDs will often be non-replayable, and E2 cannot be earned
for those calls by this method.

## What this establishes

The receipt machinery now covers state-changing agent work
under controlled conditions: an independent verifier can
establish not only what was called and returned, but that
replaying the recorded calls lands the world in exactly the
state the agent left it in — same commit hash, same refs.
Provenance of physical execution remains INDETERMINATE;
E3 was not claimed; receipts say nothing about the model's
reasoning or whether its final answers were right.
