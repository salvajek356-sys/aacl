"""ACCL-MCP-01 transparent stdio proxy — Python standard library ONLY.

The client names this proxy as its server command; the proxy
launches the real server as a subprocess. Discipline from the
preflight record (build-binding):
  R-1 responses correlated to requests by JSON-RPC `id`.
  R-2 protocol stdout stays pure — all diagnostics to stderr.
  R-3 original bytes are forwarded; hashes are computed from a
      parsed COPY, never from a re-serialisation.
Only `tools/call` requests/responses are intercepted (contract
before forwarding, receipt after the response); everything else
is relayed verbatim. Contracts and receipts are appended to a
hash-chained log (each entry binds the previous entry's hash;
ACCL canonical JSON + SHA-256). Forwarded traffic is recorded
separately for the independent verifier (spec §2.4).
A canonicalisation failure yields an error receipt (B-5),
never a dropped call and never a broken stream (F-4).
"""
import argparse
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon import CanonError, digest, strict_loads  # noqa: E402

GENESIS = "0" * 64


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Evidence:
    """Append-only hash-chained log + traffic record (lock-held)."""

    def __init__(self, log_path, traffic_path):
        self.lock = threading.Lock()
        self.seq = 0
        self.prev_hash = GENESIS
        self.tseq = 0
        self.log_fh = open(log_path, "w", encoding="utf-8")
        self.traffic_fh = open(traffic_path, "w", encoding="utf-8")

    def append_log(self, entry):
        with self.lock:
            self.seq += 1
            entry = dict(entry)
            entry["seq"] = self.seq
            entry["prev_hash"] = self.prev_hash
            entry["entry_hash"] = digest(
                {k: v for k, v in entry.items()})
            self.prev_hash = entry["entry_hash"]
            self.log_fh.write(json.dumps(entry, sort_keys=True) + "\n")
            self.log_fh.flush()
            return entry

    def append_traffic(self, direction, raw_text, message):
        with self.lock:
            self.tseq += 1
            rec = {"tseq": self.tseq, "direction": direction,
                   "message": message, "raw": raw_text}
            self.traffic_fh.write(json.dumps(rec, sort_keys=True) + "\n")
            self.traffic_fh.flush()

    def close(self):
        self.log_fh.close()
        self.traffic_fh.close()


def parse_copy(raw_bytes):
    """Strict-parse a copy of a wire line. Returns (obj, error)."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, f"not utf-8: {exc}"
    try:
        return strict_loads(text), None
    except CanonError as exc:
        return None, str(exc)


def main():
    ap = argparse.ArgumentParser(description="ACCL-MCP-01 proxy")
    ap.add_argument("--log", required=True)
    ap.add_argument("--traffic", required=True)
    ap.add_argument("--server-id", required=True,
                    help="target server identity as configured")
    ap.add_argument("command", nargs=argparse.REMAINDER)
    ns = ap.parse_args()
    cmd = ns.command[1:] if ns.command[:1] == ["--"] else ns.command
    if not cmd:
        ap.error("missing real server command after --")

    ev = Evidence(ns.log, ns.traffic)
    server = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE)
    state = {"caller": "unknown", "pending": {}, "counter": 0}
    state_lock = threading.Lock()

    def client_to_server():
        try:
            while True:
                line = sys.stdin.buffer.readline()
                if not line:
                    break
                obj, perr = parse_copy(line)
                is_call = (obj is not None and isinstance(obj, dict)
                           and obj.get("method") == "tools/call"
                           and "id" in obj)
                if obj is not None and isinstance(obj, dict) \
                        and obj.get("method") == "initialize":
                    ci = (obj.get("params") or {}).get("clientInfo") or {}
                    if isinstance(ci, dict) and ci.get("name"):
                        state["caller"] = str(ci["name"])
                if is_call:
                    params = obj.get("params") or {}
                    tool = params.get("name")
                    arguments = params.get("arguments")
                    with state_lock:
                        state["counter"] += 1
                        cid = f"contract-{state['counter']:04d}"
                        state["pending"][obj["id"]] = (
                            cid, time.perf_counter())
                    entry = {
                        "type": "contract", "contract_id": cid,
                        "rpc_id": obj["id"], "tool": tool,
                        "caller": state["caller"],
                        "server_id": ns.server_id,
                        "timestamp_utc": utc_now(),
                    }
                    if perr is None:
                        try:
                            entry["args_sha256"] = digest(arguments)
                        except CanonError as exc:
                            entry["args_sha256"] = None
                            entry["canon_error"] = str(exc)
                    else:
                        entry["args_sha256"] = None
                        entry["canon_error"] = perr
                    ev.append_log(entry)  # contract BEFORE forwarding
                # R-3: forward the ORIGINAL bytes, unaltered.
                server.stdin.write(line)
                server.stdin.flush()
                ev.append_traffic(
                    "c2s", line.decode("utf-8", "replace").rstrip("\n"),
                    obj if obj is not None else {"parse_error": perr})
        except (BrokenPipeError, OSError):
            pass
        finally:
            try:
                server.stdin.close()
            except OSError:
                pass

    def server_to_client():
        try:
            while True:
                line = server.stdout.readline()
                if not line:
                    break
                obj, perr = parse_copy(line)
                pending = None
                if obj is not None and isinstance(obj, dict) \
                        and "id" in obj:
                    with state_lock:
                        pending = state["pending"].pop(obj["id"], None)
                if pending is not None:
                    cid, started = pending
                    duration_ms = round(
                        (time.perf_counter() - started) * 1000.0, 3)
                    entry = {
                        "type": "receipt", "contract_id": cid,
                        "rpc_id": obj["id"], "endpoint": ns.server_id,
                        "timestamp_utc": utc_now(),
                        "duration_ms": duration_ms,
                    }
                    if perr is not None:
                        entry["status"] = "error"
                        entry["result_sha256"] = None
                        entry["canon_error"] = perr
                    elif "error" in obj:
                        entry["status"] = "error"
                        try:
                            entry["result_sha256"] = digest(
                                {"error": obj["error"]})
                        except CanonError as exc:
                            entry["result_sha256"] = None
                            entry["canon_error"] = str(exc)
                    else:
                        result = obj.get("result")
                        entry["status"] = (
                            "error" if isinstance(result, dict)
                            and result.get("isError") else "success")
                        try:
                            entry["result_sha256"] = digest(result)
                        except CanonError as exc:
                            # F-4: error receipt, never a dropped call.
                            entry["status"] = "error"
                            entry["result_sha256"] = None
                            entry["canon_error"] = str(exc)
                    ev.append_log(entry)  # receipt AFTER the response
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
                ev.append_traffic(
                    "s2c", line.decode("utf-8", "replace").rstrip("\n"),
                    obj if obj is not None else {"parse_error": perr})
        except (BrokenPipeError, OSError):
            pass

    t_in = threading.Thread(target=client_to_server, daemon=True)
    t_out = threading.Thread(target=server_to_client, daemon=True)
    t_in.start()
    t_out.start()
    t_out.join()
    t_in.join(timeout=5)
    ev.close()
    try:
        server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()
    print("proxy: session complete", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
