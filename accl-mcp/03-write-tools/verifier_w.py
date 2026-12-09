#!/usr/bin/env python3
"""ACCL-MCP-03 write verifier (B-4W).

Runs the frozen ACCL-MCP-01 verifier's generic checks unchanged
(chain, completeness, hashes, status coherence, ordering), then
B-4W: re-execution of the recorded call sequence — writes
included — against the verifier's own mcp-server-git process
(pinned git dates, as specced) working in the verify clone,
which the agent's session never touched. A success call passes
iff the replayed result payload matches the recorded one
exactly after the declared repository-path normalisation; an
error call passes iff the replay also errors. After the
replay, FINAL-STATE equality is checked with plain git reads
on both clones: HEAD hash, the complete ref map, and the
working-tree status must be identical.

The replay target is restored fresh from a snapshot tar of
the verify clone's specced starting state before every
verification run — write replay is not idempotent, so each
run starts from the same state the agent started from.

Usage: verifier_w.py --log L --traffic T --pristine DIR \
           --live-repo DIR --snapshot TAR [--report OUT]
Exit 0 = PASS (generic + re-execution + state), 1 = FAIL.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

PINNED = {"GIT_AUTHOR_DATE": "1765231200 -0600",
          "GIT_COMMITTER_DATE": "1765231200 -0600"}

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from canon import digest, strict_loads  # noqa: E402
import verifier as milestone_verifier  # noqa: E402


def normalize(value, live_repo, pristine_repo):
    if isinstance(value, str):
        return (value.replace(pristine_repo, "<REPO>")
                     .replace(live_repo, "<REPO>"))
    if isinstance(value, list):
        return [normalize(v, live_repo, pristine_repo)
                for v in value]
    if isinstance(value, dict):
        return {k: normalize(v, live_repo, pristine_repo)
                for k, v in value.items()}
    return value


def outcome_of(response):
    if not isinstance(response, dict) or "error" in response:
        payload = {"error": response.get("error")} \
            if isinstance(response, dict) else None
        return "error", payload
    result = response.get("result")
    if isinstance(result, dict) and result.get("isError"):
        return "error", result
    return "success", result


class ReplayClient:
    """Minimal stdio JSON-RPC client for the verifier's own
    server process. Stdlib only."""

    def __init__(self, cmd):
        env = dict(os.environ)
        env.update(PINNED)
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            env=env)
        self.next_id = 0

    def request(self, method, params):
        self.next_id += 1
        rid = self.next_id
        msg = {"jsonrpc": "2.0", "id": rid, "method": method,
               "params": params}
        self.proc.stdin.write(
            (json.dumps(msg) + "\n").encode())
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("server closed the stream")
            obj = json.loads(line)
            if obj.get("id") == rid:
                return obj

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        self.proc.stdin.flush()

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def restore_snapshot(snapshot_tar, replay_dir):
    """Restore the verify clone's specced starting state from
    the snapshot tar into <parent>/repo-verify (removing any
    previous replay state first) and return its path."""
    import shutil, tarfile
    parent = Path(replay_dir).parent
    target = parent / "repo-verify"
    if target.exists():
        shutil.rmtree(target)
    parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(snapshot_tar) as tf:
        tf.extractall(parent)
    return str(target)


def reexecute(traffic_path, live_repo, pristine_repo):
    traffic = [strict_loads(l) for l in
               Path(traffic_path).read_text().splitlines()
               if l.strip()]
    calls = []      # (rpc_id, name, arguments)
    responses = {}  # rpc_id -> recorded response message
    for rec in traffic:
        msg = rec.get("message")
        if not isinstance(msg, dict):
            continue
        if rec.get("direction") == "c2s" \
                and msg.get("method") == "tools/call" \
                and "id" in msg:
            params = msg.get("params") or {}
            calls.append((msg["id"], params.get("name"),
                          params.get("arguments") or {}))
        elif rec.get("direction") == "s2c" and "id" in msg \
                and ("result" in msg or "error" in msg):
            responses[msg["id"]] = msg

    client = ReplayClient(
        ["uvx", "mcp-server-git", "--repository", pristine_repo])
    checked = matched = 0
    failures = []
    per_call = []
    try:
        client.request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "accl-verifier-live",
                           "version": "0.1"},
        })
        client.notify("notifications/initialized")
        for rpc_id, name, args in calls:
            replay_args = dict(args)
            if replay_args.get("repo_path") == live_repo:
                replay_args["repo_path"] = pristine_repo
            resp = client.request(
                "tools/call",
                {"name": name, "arguments": replay_args})
            recorded = responses.get(rpc_id)
            checked += 1
            rec_status, rec_payload = outcome_of(recorded)
            new_status, new_payload = outcome_of(resp)
            ok = rec_status == new_status
            if ok and rec_status == "success":
                want = digest(normalize(
                    rec_payload, live_repo, pristine_repo))
                got = digest(normalize(
                    new_payload, live_repo, pristine_repo))
                ok = want == got
            per_call.append({"rpc_id": rpc_id, "tool": name,
                             "recorded": rec_status,
                             "replayed": new_status,
                             "match": ok})
            if ok:
                matched += 1
            else:
                failures.append(
                    f"rpc {rpc_id} ({name}): recorded "
                    f"{rec_status} vs replayed {new_status}, "
                    f"payload match={ok}")
    finally:
        client.close()
    return {"checked": checked, "matched": matched,
            "failures": failures, "per_call": per_call}


def repo_state(repo):
    def git(*args):
        r = subprocess.run(["git", "-C", repo, *args],
                           capture_output=True, text=True)
        return r.stdout
    return {"head": git("rev-parse", "HEAD").strip(),
            "refs": git("show-ref").strip(),
            "status": git("status", "--porcelain").strip(),
            "branch": git("branch", "--show-current").strip()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--traffic", required=True)
    ap.add_argument("--pristine", required=True)
    ap.add_argument("--live-repo", required=True)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--report")
    ns = ap.parse_args()

    generic = milestone_verifier.verify(ns.log, ns.traffic)
    replay_repo = restore_snapshot(
        ns.snapshot, str(Path(ns.pristine).parent / "repo-replay"))
    live = reexecute(ns.traffic, ns.live_repo, replay_repo)
    live_ok = not live["failures"] and live["checked"] > 0
    state_work = repo_state(ns.live_repo)
    state_verify = repo_state(replay_repo)
    state_equal = state_work == state_verify
    overall = "PASS" if (generic["overall"] == "PASS"
                         and live_ok and state_equal) else "FAIL"
    report = {
        "overall": overall,
        "generic_checks": generic,
        "reexecution_live": {
            "checked": live["checked"],
            "matched": live["matched"],
            "failures": live["failures"],
            "per_call": live["per_call"],
        },
        "final_state": {
            "equal": state_equal,
            "work": state_work,
            "verify": state_verify,
        },
        "notes": {
            "milestone_reexecution_B4": "inapplicable here "
                "(0 int_arith calls); B-4W for this run is "
                "reexecution_live + final_state",
            "normalisation": "repository path string replaced "
                "by <REPO> on both sides before digesting",
        },
    }
    text = json.dumps(report, indent=2, sort_keys=True)
    if ns.report:
        Path(ns.report).write_text(text + "\n")
    print(text)
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
