"""ACCL-MCP-01 §7 milestone runner.

Runs the stock client twice with the SAME code: once direct to
the reference server (baseline), once through the proxy. Then
runs the independent verifier on the proxied evidence.
Outputs evidence/ + a milestone summary JSON (B-1/B-2/B-4/B-5
inputs). Run with the project venv python (SDK present):

  .venv/bin/python run_milestone.py
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
EV = ROOT / "evidence"
STDLIB_PYTHON = "/usr/bin/python3"  # proxy + verifier: stdlib only


def run(cmd, **kw):
    proc = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if proc.returncode != 0:
        print("FAILED:", " ".join(cmd))
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        raise SystemExit(1)
    return proc


def main():
    EV.mkdir(exist_ok=True)
    py = sys.executable  # venv python: client + server (SDK)
    server_cmd = [py, str(SRC / "server.py")]

    # Baseline: client -> server, direct.
    run([py, str(SRC / "client.py"), "--out",
         str(EV / "client-direct.json"), "--"] + server_cmd)
    # Proxied: client -> proxy -> server. Client code identical;
    # only its endpoint configuration (the command) differs.
    proxy_cmd = [STDLIB_PYTHON, str(SRC / "proxy.py"),
                 "--log", str(EV / "receipt-log.jsonl"),
                 "--traffic", str(EV / "traffic.jsonl"),
                 "--server-id", "accl-mcp-01-reference(stdio)",
                 "--"] + server_cmd
    run([py, str(SRC / "client.py"), "--out",
         str(EV / "client-proxied.json"), "--"] + proxy_cmd)

    direct = json.loads((EV / "client-direct.json").read_text())
    proxied = json.loads((EV / "client-proxied.json").read_text())
    b1_identical = direct == proxied
    calls_direct = [r for r in direct if r["event"] == "tools/call"]
    calls_proxied = [r for r in proxied if r["event"] == "tools/call"]

    # Independent verifier on the proxied evidence.
    proc = subprocess.run(
        [STDLIB_PYTHON, str(SRC / "verifier.py"),
         "--log", str(EV / "receipt-log.jsonl"),
         "--traffic", str(EV / "traffic.jsonl"),
         "--report", str(EV / "verification.json")],
        capture_output=True, text=True)
    verification = json.loads((EV / "verification.json").read_text())

    # B-5: error outcomes are present in the client-observed set
    # AND receipted (receipt count checked by the verifier).
    error_calls = [r for r in calls_proxied
                   if r["result"].get("isError")]
    summary = {
        "B1_results_identical": b1_identical,
        "calls": len(calls_proxied),
        "error_calls_observed": len(error_calls),
        "error_call_kinds": [
            r["arguments"] for r in error_calls],
        "verifier_overall": verification["overall"],
        "verifier_notes": verification["notes"],
        "verifier_failures": verification["failures"],
    }
    (EV / "milestone-summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if b1_identical and verification["overall"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
