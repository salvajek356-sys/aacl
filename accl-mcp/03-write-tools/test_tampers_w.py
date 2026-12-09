#!/usr/bin/env python3
"""ACCL-MCP-02 B-3 tamper harness — the ACCL-MCP-01 six classes
planted on copies of the LIVE log/traffic. Class (i) is adapted
to the git server's text-content results (spec §3, recorded
before the run). The judged originals are never altered.
Exit 0 iff the clean copy PASSes and every tamper is caught.
"""
import copy
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EV = ROOT / "evidence-w"
TMP = ROOT / "tests-w" / "tamper-work"
PY = sys.executable


def load_jsonl(path):
    return [json.loads(l) for l in
            Path(path).read_text().splitlines() if l.strip()]


def write_jsonl(path, rows):
    Path(path).write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def run_verifier(log_path, traffic_path, tag):
    report_path = TMP / f"{tag}-report.json"
    subprocess.run(
        [PY, str(ROOT / "verifier_w.py"),
         "--log", str(log_path), "--traffic", str(traffic_path),
         "--pristine", str(ROOT / "repo-verify"),
         "--live-repo", str(ROOT / "repo-work"),
         "--snapshot", str(ROOT / "repo-verify-snapshot.tar"),
         "--report", str(report_path)],
        capture_output=True, text=True)
    return json.loads(report_path.read_text())


def caught_by(report):
    names = set(report["generic_checks"]["failures"].keys())
    if report["reexecution_live"]["failures"]:
        names.add("reexecution_live")
    return sorted(names)


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    orig_log = load_jsonl(EV / "receipt-log.jsonl")
    orig_traffic = load_jsonl(EV / "traffic.jsonl")

    write_jsonl(TMP / "clean-log.jsonl", orig_log)
    write_jsonl(TMP / "clean-traffic.jsonl", orig_traffic)
    clean = run_verifier(TMP / "clean-log.jsonl",
                         TMP / "clean-traffic.jsonl", "clean")

    tampers = {}

    def case(name, mutate_log=None, mutate_traffic=None):
        log = copy.deepcopy(orig_log)
        traffic = copy.deepcopy(orig_traffic)
        if mutate_log:
            mutate_log(log)
        if mutate_traffic:
            mutate_traffic(traffic)
        write_jsonl(TMP / f"{name}-log.jsonl", log)
        write_jsonl(TMP / f"{name}-traffic.jsonl", traffic)
        report = run_verifier(TMP / f"{name}-log.jsonl",
                              TMP / f"{name}-traffic.jsonl", name)
        tampers[name] = {
            "verifier_overall": report["overall"],
            "caught": report["overall"] == "FAIL",
            "caught_by": caught_by(report),
        }

    def alter_result(traffic):
        for rec in traffic:
            msg = rec.get("message") or {}
            res = msg.get("result") if isinstance(msg, dict) \
                else None
            if isinstance(res, dict) and not res.get("isError"):
                for block in res.get("content") or []:
                    if block.get("type") == "text" \
                            and block.get("text"):
                        block["text"] += "\nTAMPERED-LINE"
                        return
        raise AssertionError("no success response to alter")

    def alter_arg_hash(log):
        for e in log:
            if e["type"] == "contract":
                e["args_sha256"] = "f" * 64
                return

    def drop_receipt(log):
        for i, e in enumerate(log):
            if e["type"] == "receipt":
                del log[i]
                return

    def dup_receipt(log):
        for i, e in enumerate(log):
            if e["type"] == "receipt":
                log.insert(i + 1, copy.deepcopy(e))
                return

    def swap_entries(log):
        log[0], log[1] = log[1], log[0]

    def alter_status_tail(log):
        receipts = [e for e in log if e["type"] == "receipt"]
        tail = receipts[-1]
        assert log[-1] is tail, "tail entry is not last receipt"
        tail["status"] = ("success" if tail["status"] == "error"
                          else "error")

    case("i-altered-result", mutate_traffic=alter_result)
    case("ii-altered-arg-hash", mutate_log=alter_arg_hash)
    case("iii-dropped-receipt", mutate_log=drop_receipt)
    case("iv-duplicated-receipt", mutate_log=dup_receipt)
    case("v-swapped-entries", mutate_log=swap_entries)
    case("vi-altered-status-tail", mutate_log=alter_status_tail)

    results = {"clean_copy_overall": clean["overall"],
               "tampers": tampers,
               "all_caught": all(t["caught"]
                                 for t in tampers.values())}
    (EV / "tamper-results-w.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(json.dumps(results, indent=2, sort_keys=True))
    return 0 if results["all_caught"] \
        and clean["overall"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
