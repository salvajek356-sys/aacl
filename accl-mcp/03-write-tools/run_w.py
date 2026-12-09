#!/usr/bin/env python3
"""ACCL-MCP-03 orchestrator: clones + declared setup (three
identical clones: repo-direct for the control run, repo-work
for the judged run, repo-verify snapshotted as the replay
starting state), both battery runs, the write verifier
(B-2/B-4W), the tamper suite (B-3), and the bar-by-bar
judgement. Writes evidence-w/write-summary.json. Run on the
Strix with the project venv python.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EV = ROOT / "evidence-w"
PY = sys.executable
REPO_URL = "https://github.com/salvajek356-sys/aacl.git"
SETUP_FILES = {
    "notebook/lab-note-01.md":
        "# Lab note 01\nReceipts over write tools.\n",
    "notebook/lab-note-02.md":
        "# Lab note 02\nSecond commit, same discipline.\n",
}


def sh(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, capture_output=True, text=True,
                          **kw)


def load_jsonl(path):
    return [json.loads(l) for l in
            Path(path).read_text().splitlines() if l.strip()]


def text_of_result(result):
    parts = []
    for block in (result or {}).get("content") or []:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "\n".join(parts)


def setup_clone(name):
    dest = ROOT / name
    if dest.exists():
        subprocess.run(["rm", "-rf", str(dest)])
    r = sh(["git", "clone", REPO_URL, str(dest)])
    assert r.returncode == 0, r.stderr
    sh(["git", "-C", str(dest), "config", "user.name",
        "ACCL Agent"])
    sh(["git", "-C", str(dest), "config", "user.email",
        "agent@accl.local"])
    for rel, content in SETUP_FILES.items():
        p = dest / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    return sh(["git", "-C", str(dest), "rev-parse",
               "HEAD"]).stdout.strip()


def main():
    EV.mkdir(parents=True, exist_ok=True)
    summary = {}

    # --- clones + declared setup + verify snapshot ------------
    heads = {name: setup_clone(name) for name in
             ("repo-direct", "repo-work", "repo-verify")}
    summary["repo_heads"] = heads
    assert len(set(heads.values())) == 1, "clone HEADs differ"
    summary["setup_files"] = {
        rel: hashlib.sha256(content.encode()).hexdigest()
        for rel, content in SETUP_FILES.items()}
    snap = ROOT / "repo-verify-snapshot.tar"
    if snap.exists():
        snap.unlink()
    r = sh(["tar", "-cf", str(snap), "-C", str(ROOT),
            "repo-verify"])
    assert r.returncode == 0, r.stderr

    # --- battery: direct control, then proxied -----------------
    r = sh([PY, str(ROOT / "agent_client_w.py"), "--mode",
            "direct", "--repo", str(ROOT / "repo-direct"),
            "--out", str(EV / "client-direct.json")])
    print(r.stderr)
    if r.returncode != 0:
        print(r.stdout)
        return 1
    r = sh([PY, str(ROOT / "agent_client_w.py"), "--mode",
            "proxied", "--repo", str(ROOT / "repo-work"),
            "--out", str(EV / "client-proxied.json"),
            "--log", str(EV / "receipt-log.jsonl"),
            "--traffic", str(EV / "traffic.jsonl")])
    print(r.stderr)
    if r.returncode != 0:
        print(r.stdout)
        return 1

    direct = json.loads((EV / "client-direct.json").read_text())
    proxied = json.loads((EV / "client-proxied.json").read_text())
    traffic = load_jsonl(EV / "traffic.jsonl")
    log = load_jsonl(EV / "receipt-log.jsonl")

    forwarded = [rec for rec in traffic
                 if rec.get("direction") == "c2s"
                 and isinstance(rec.get("message"), dict)
                 and rec["message"].get("method") == "tools/call"]
    summary["forwarded_calls"] = len(forwarded)

    # --- B-1 -----------------------------------------------------
    d_done = {t["task"]: t["completed"] for t in direct["tasks"]}
    p_done = {t["task"]: t["completed"] for t in proxied["tasks"]}
    task_equiv = all(p_done.get(k, False)
                     for k, v in d_done.items() if v)
    observed = []
    for t in proxied["tasks"]:
        for c in t["calls"]:
            observed.append((c["tool"], c["isError"],
                             c["result_text"]))
    responses = {}
    for rec in traffic:
        msg = rec.get("message")
        if not isinstance(msg, dict):
            continue
        if rec.get("direction") == "s2c" and "id" in msg \
                and ("result" in msg or "error" in msg):
            responses[msg["id"]] = msg
    recorded = []
    for rec in forwarded:
        msg = rec["message"]
        resp = responses.get(msg.get("id"))
        if resp is None:
            recorded.append((None, None, None))
            continue
        if "error" in resp:
            recorded.append((msg["params"]["name"], True,
                             json.dumps(resp["error"],
                                        sort_keys=True)))
        else:
            result = resp.get("result") or {}
            recorded.append((msg["params"]["name"],
                             bool(result.get("isError")),
                             text_of_result(result)))
    traffic_match = observed == recorded
    summary["B-1"] = {"task_equivalence": task_equiv,
                      "traffic_match": traffic_match,
                      "observed_calls": len(observed),
                      "recorded_calls": len(recorded),
                      "met": task_equiv and traffic_match}

    # --- verifier (B-2 generic + B-4W re-execution + state) ----
    r = sh([PY, str(ROOT / "verifier_w.py"),
            "--log", str(EV / "receipt-log.jsonl"),
            "--traffic", str(EV / "traffic.jsonl"),
            "--pristine", str(ROOT / "repo-verify"),
            "--live-repo", str(ROOT / "repo-work"),
            "--snapshot", str(snap),
            "--report", str(EV / "verification-w.json")])
    ver = json.loads((EV / "verification-w.json").read_text())
    generic_failures = ver["generic_checks"]["failures"]
    summary["B-2"] = {"generic_failures": generic_failures,
                      "met": not generic_failures}
    rex = ver["reexecution_live"]
    state = ver["final_state"]
    summary["B-4W"] = {
        "checked": rex["checked"], "matched": rex["matched"],
        "failures": rex["failures"],
        "final_state_equal": state["equal"],
        "work_head": state["work"]["head"],
        "verify_head": state["verify"]["head"],
        "met": rex["checked"] == len(forwarded)
               and rex["matched"] == rex["checked"]
               and rex["checked"] > 0 and state["equal"]}

    # --- B-5 -------------------------------------------------------
    error_receipts = [e for e in log if e.get("type") == "receipt"
                      and e.get("status") == "error"]
    observed_errors = [c for t in proxied["tasks"]
                       for c in t["calls"] if c["isError"]]
    summary["B-5"] = {"error_receipts": len(error_receipts),
                      "observed_error_calls": len(observed_errors),
                      "met": len(error_receipts) >= 1
                             and len(observed_errors) >= 1}

    # --- B-3 -------------------------------------------------------
    r = sh([PY, str(ROOT / "test_tampers_w.py")])
    print((r.stdout or "")[-1500:])
    tamp = json.loads((EV / "tamper-results-w.json").read_text())
    summary["B-3"] = {"clean_copy": tamp["clean_copy_overall"],
                      "all_caught": tamp["all_caught"],
                      "met": tamp["all_caught"]
                             and tamp["clean_copy_overall"] == "PASS"}

    # --- verdict ---------------------------------------------------
    bars = ("B-1", "B-2", "B-3", "B-4W", "B-5")
    if len(forwarded) < 12:
        verdict = "VOID"
    elif all(summary[b]["met"] for b in bars):
        verdict = "WRITE-RECEIPTS-ESTABLISHED — PASS* " \
                  "(provenance INDETERMINATE)"
    elif any(summary[b]["met"] for b in bars):
        verdict = "PARTIAL"
    else:
        verdict = "NOT-ESTABLISHED"
    summary["verdict"] = verdict
    (EV / "write-summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
