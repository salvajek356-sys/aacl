# ACCL-MCP — receipts for agent tool calls

Part of ACCL (Auditable Computing and Contractual Execution):
an experimental system for independently evaluating whether
computational results and supplied execution artifacts satisfy
explicitly declared contracts, while distinguishing verified
evidence from unsupported execution claims.

ACCL-MCP puts a transport-transparent proxy between an agent
and its MCP tools. Before each `tools/call` is forwarded, the
proxy writes a **contract** (the call, hashed, before it
happens); after the response, it writes a **receipt**. The log
is hash-chained. An independent verifier — which shares no
code with the proxy beyond the canonical-JSON module — checks
the chain, the hashes, the completeness of the record, and
the coherence of each receipt's status against the recorded
traffic, and can **re-execute** recorded calls to earn a
stronger evidence class per call.

Evidence classes: the proxy log is **E1** (cross-checked).
**E2** (corroborated) is earned per call only where verifier
re-execution matches. **E3** (hardware-attested) is defined
in the ACCL specification and is **not** claimed here — it is
not instantiable on current hardware. A passing verdict is
reported **PASS\***: the evidence package satisfies the
implemented checks; the provenance of physical execution
remains **INDETERMINATE**.

Receipts cover tool calls — arguments, results, timing. They
do not cover the model's reasoning, and they do not establish
that the model's final answers are correct.

## The three steps

1. **`01-milestone/` — MCP-RECEIPTS-ESTABLISHED (PASS\*),
   2026-12-06.** A scripted 6-call test set against a
   deterministic reference tool. All five bars passed; all
   six pre-registered tamper classes were caught. Preflight
   finding F-2 — an altered status on the log's tail entry is
   not caught by the hash chain alone — is why the verifier
   carries a status-coherence check.
2. **`02-live-agent/` — LIVE-RECEIPTS-ESTABLISHED (PASS\*),
   2026-12-08.** Both scripted ends replaced with live ones:
   a local model (GPT-OSS 20B) choosing its own calls against
   a real third-party MCP server (`mcp-server-git`,
   read-only tools), investigating this repository. The first
   run was VOID (6 calls against a pre-set floor of 12); the
   battery was amended, the bars were not, and the re-run
   passed at 13 calls with re-execution 13/13 against a
   pristine clone.
3. **`03-write-tools/` — WRITE-RECEIPTS-ESTABLISHED
   (PASS\*), 2026-12-08.** The same rig with the server's
   write tools (branch, checkout, add, commit). Per-call
   replay matched 18/18, and final-state equality held: the
   verifier's replay landed on the identical commit hash
   (65b3e327…), with identical refs and working-tree status.

Frozen specs and run records for all three steps are in
`docs/`. Each step's `evidence/` directory holds the receipt
log, the recorded traffic, the verifier's report, and the
tamper results, so the checks can be re-run against the
recorded artifacts.

## A boundary that travels with this work

State equality in step 3 was achievable because the
environment pins identity and timestamps. Real write tools
that stamp wall-clock times, generate random IDs, or call
external systems will often be non-replayable, and for those
calls E2 cannot be earned by this method. This establishes
the mechanism under controlled conditions; it does not claim
universal write coverage.

## Running it

Step 1 is self-contained: `python3 -m venv .venv`,
`pip install "mcp<2"`, then `run_milestone.py` and
`tests/test_tampers.py` inside `01-milestone/`. Steps 2 and 3
additionally need a local OpenAI-compatible model endpoint
(the runs used Lemonade serving GPT-OSS 20B) and `uvx` for
`mcp-server-git`; see the frozen specs in `docs/` for the
exact setup, including the declared environment (fixed git
identity, seeded files, pinned commit dates) that step 3's
state-equality bar depends on.

## Coda — the rig reads its own record (2026-12-08)

The same evening, the rig was pointed at the Institute's own
site: GPT-OSS drove `mcp-server-fetch` through the proxy
against substrateresearch.org, listing the publications
archive and reading the step-1 demonstration report back.
Six calls, six contracts, six receipts; one malformed URL
the model produced was receipted as an error like any other
call. The frozen verifier over the captured log and traffic:
PASS, zero failures. The model's publications list was
partial — it saw the top of the index page — which is the
doctrine demonstrating itself: the receipts establish what
was fetched and returned, not that the answer was complete.
Harness and evidence in `04-site-capture/`.
