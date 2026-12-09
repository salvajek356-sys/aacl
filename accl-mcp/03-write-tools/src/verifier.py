"""ACCL-MCP-01 independent verifier — Python standard library only.

Shares NO code path with the proxy beyond canon.py (canonical
JSON + SHA-256 + strict parsing — the sharing ACCL's
architecture decisions allow). The deterministic tool's
arithmetic is re-implemented HERE, independently (C-3 / B-4).

Named checks:
  chain_integrity      every entry's hash recomputes; every
                       prev_hash binds its predecessor; seq is
                       1..N in order.
  completeness_C1      exactly one contract and exactly one
                       receipt per forwarded tools/call in the
                       recorded traffic; no orphans/duplicates.
  args_hash_C2         each contract's args_sha256 recomputes
                       from the recorded request arguments.
  result_hash_C2       each receipt's result_sha256 recomputes
                       from the recorded response payload.
  status_coherence     F-2 (BUILD-BINDING, named check): each
                       receipt's status is cross-checked against
                       the recorded traffic — JSON-RPC error /
                       result.isError — and against result
                       presence. This is the check that catches
                       an altered status, including on the tail
                       entry, where the hash chain alone cannot.
  ordering             each receipt follows its contract.
  reexecution_B4       the verifier's own arithmetic result
                       matches the recorded result on every call.

Usage: verifier.py --log LOG --traffic TRAFFIC [--report OUT]
Exit 0 = PASS (all checks), 1 = FAIL (fail-closed).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import CanonError, digest, strict_loads  # noqa: E402

GENESIS = "0" * 64
INT32_MIN = -2147483648
INT32_MAX = 2147483647


# --- independent re-implementation of the milestone tool -----
def verifier_int_arith(arguments):
    """Returns ('success', value) or ('error', reason). Written
    from the tool's contract, not from the server's code."""
    if not isinstance(arguments, dict):
        return ("error", "arguments not an object")
    op = arguments.get("op")
    a = arguments.get("a")
    b = arguments.get("b")
    if op == "boom":
        return ("error", "server error (boom)")
    if type(a) is not int or type(b) is not int:
        return ("error", "non-integer input refused")
    if not (INT32_MIN <= a <= INT32_MAX and INT32_MIN <= b <= INT32_MAX):
        return ("error", "input outside int32")
    if op == "add":
        value = a + b
    elif op == "sub":
        value = a - b
    elif op == "mul":
        value = a * b
    else:
        return ("error", f"unknown op: {op}")
    if not (INT32_MIN <= value <= INT32_MAX):
        return ("error", "int32 overflow rejected")
    return ("success", value)


def load_jsonl(path):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(strict_loads(line))
    return rows


def recorded_outcome(response):
    """('error', None) or ('success', value) from a recorded
    JSON-RPC response message."""
    if not isinstance(response, dict) or "error" in response:
        return ("error", None)
    result = response.get("result")
    if not isinstance(result, dict) or result.get("isError"):
        return ("error", None)
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and "result" in structured:
        return ("success", structured["result"])
    for block in result.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "text":
            try:
                return ("success", int(block.get("text")))
            except (TypeError, ValueError):
                return ("error", None)
    return ("error", None)


def expected_status(response):
    if not isinstance(response, dict) or "error" in response:
        return "error"
    result = response.get("result")
    if isinstance(result, dict) and result.get("isError"):
        return "error"
    return "success"


def result_payload(response):
    if isinstance(response, dict) and "error" in response:
        return {"error": response["error"]}
    return response.get("result") if isinstance(response, dict) else None


def verify(log_path, traffic_path):
    failures = {name: [] for name in (
        "chain_integrity", "completeness_C1", "args_hash_C2",
        "result_hash_C2", "status_coherence", "ordering",
        "reexecution_B4")}
    notes = {}

    try:
        entries = load_jsonl(log_path)
        traffic = load_jsonl(traffic_path)
    except CanonError as exc:
        return {"overall": "FAIL",
                "failures": {"load": [str(exc)]}, "notes": notes}

    # --- chain_integrity --------------------------------------
    prev = GENESIS
    for i, entry in enumerate(entries, start=1):
        if entry.get("seq") != i:
            failures["chain_integrity"].append(
                f"entry {i}: seq is {entry.get('seq')}")
        if entry.get("prev_hash") != prev:
            failures["chain_integrity"].append(
                f"entry {i}: prev_hash does not bind predecessor")
        body = {k: v for k, v in entry.items() if k != "entry_hash"}
        try:
            recomputed = digest(body)
        except CanonError as exc:
            failures["chain_integrity"].append(
                f"entry {i}: cannot recompute hash: {exc}")
            recomputed = None
        if recomputed != entry.get("entry_hash"):
            failures["chain_integrity"].append(
                f"entry {i}: entry_hash mismatch (stored "
                f"{entry.get('entry_hash')}, recomputed {recomputed})")
        prev = entry.get("entry_hash")

    # --- traffic index ----------------------------------------
    requests = {}   # rpc id -> request message
    responses = {}  # rpc id -> response message
    call_order = []
    for rec in traffic:
        msg = rec.get("message")
        if not isinstance(msg, dict):
            continue
        if rec.get("direction") == "c2s" \
                and msg.get("method") == "tools/call" and "id" in msg:
            requests[msg["id"]] = msg
            call_order.append(msg["id"])
        elif rec.get("direction") == "s2c" and "id" in msg \
                and ("result" in msg or "error" in msg):
            responses[msg["id"]] = msg

    contracts = [e for e in entries if e.get("type") == "contract"]
    receipts = [e for e in entries if e.get("type") == "receipt"]
    notes["forwarded_calls"] = len(call_order)
    notes["contracts"] = len(contracts)
    notes["receipts"] = len(receipts)

    by_contract_c = {}
    for c in contracts:
        by_contract_c.setdefault(c.get("contract_id"), []).append(c)
    by_contract_r = {}
    for r in receipts:
        by_contract_r.setdefault(r.get("contract_id"), []).append(r)

    # --- completeness_C1 --------------------------------------
    if len(contracts) != len(call_order):
        failures["completeness_C1"].append(
            f"{len(contracts)} contracts for {len(call_order)} "
            f"forwarded calls")
    if len(receipts) != len(call_order):
        failures["completeness_C1"].append(
            f"{len(receipts)} receipts for {len(call_order)} "
            f"forwarded calls")
    for cid, group in by_contract_c.items():
        if len(group) != 1:
            failures["completeness_C1"].append(
                f"contract {cid}: {len(group)} contract entries")
    for cid, group in by_contract_r.items():
        if len(group) != 1:
            failures["completeness_C1"].append(
                f"contract {cid}: {len(group)} receipts")
        if cid not in by_contract_c:
            failures["completeness_C1"].append(
                f"receipt for unknown contract {cid} (orphan)")
    for cid in by_contract_c:
        if cid not in by_contract_r:
            failures["completeness_C1"].append(
                f"contract {cid} has no receipt (orphan)")
    contract_by_rpc = {}
    for c in contracts:
        if c.get("rpc_id") not in requests:
            failures["completeness_C1"].append(
                f"contract {c.get('contract_id')} rpc_id "
                f"{c.get('rpc_id')} not in recorded traffic")
        contract_by_rpc[c.get("rpc_id")] = c

    # --- per-call checks --------------------------------------
    seq_of = {e.get("contract_id"): e.get("seq") for e in contracts}
    reexec_checked = 0
    reexec_matched = 0
    for rpc_id in call_order:
        req = requests[rpc_id]
        resp = responses.get(rpc_id)
        contract = contract_by_rpc.get(rpc_id)
        if resp is None:
            failures["completeness_C1"].append(
                f"rpc {rpc_id}: no recorded response")
            continue
        if contract is None:
            continue  # already reported under completeness
        cid = contract.get("contract_id")
        receipt_group = by_contract_r.get(cid) or []
        receipt = receipt_group[0] if receipt_group else None

        params = req.get("params") or {}
        arguments = params.get("arguments")
        # args_hash_C2
        if contract.get("canon_error") is None:
            try:
                want = digest(arguments)
            except CanonError as exc:
                want = f"canon-error:{exc}"
            if contract.get("args_sha256") != want:
                failures["args_hash_C2"].append(
                    f"{cid}: args_sha256 mismatch (contract "
                    f"{contract.get('args_sha256')}, recomputed {want})")
        if receipt is None:
            continue  # already reported under completeness

        # ordering
        if not (seq_of.get(cid) is not None
                and receipt.get("seq", 0) > seq_of[cid]):
            failures["ordering"].append(
                f"{cid}: receipt does not follow its contract")

        # result_hash_C2
        if receipt.get("canon_error") is None:
            try:
                want = digest(result_payload(resp))
            except CanonError as exc:
                want = f"canon-error:{exc}"
            if receipt.get("result_sha256") != want:
                failures["result_hash_C2"].append(
                    f"{cid}: result_sha256 mismatch (receipt "
                    f"{receipt.get('result_sha256')}, recomputed {want})")

        # status_coherence (F-2 named check)
        want_status = expected_status(resp)
        if receipt.get("status") != want_status:
            failures["status_coherence"].append(
                f"{cid}: receipt status {receipt.get('status')!r} "
                f"!= recorded traffic status {want_status!r}")
        if receipt.get("status") == "success" \
                and receipt.get("result_sha256") is None \
                and receipt.get("canon_error") is None:
            failures["status_coherence"].append(
                f"{cid}: success receipt carries no result hash")
        if receipt.get("status") == "error" \
                and want_status == "success":
            failures["status_coherence"].append(
                f"{cid}: error receipt over a success response")

        # reexecution_B4 (milestone tool only)
        if params.get("name") == "int_arith":
            reexec_checked += 1
            exp = verifier_int_arith(arguments)
            got = recorded_outcome(resp)
            if exp[0] == got[0] and (exp[0] == "error"
                                     or exp[1] == got[1]):
                reexec_matched += 1
            else:
                failures["reexecution_B4"].append(
                    f"{cid}: verifier computed {exp}, recorded {got}")
    notes["reexec_checked"] = reexec_checked
    notes["reexec_matched"] = reexec_matched

    failed = {k: v for k, v in failures.items() if v}
    return {"overall": "PASS" if not failed else "FAIL",
            "failures": failed, "notes": notes,
            "checks_run": sorted(failures.keys())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--traffic", required=True)
    ap.add_argument("--report")
    ns = ap.parse_args()
    report = verify(ns.log, ns.traffic)
    text = json.dumps(report, indent=2, sort_keys=True)
    if ns.report:
        Path(ns.report).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["overall"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
