#!/usr/bin/env python3
"""Launch a bounded live experiment; the provider key never reaches DSH."""
import argparse
import getpass
import json
import os
import secrets
import subprocess
import threading
from pathlib import Path

from live_gateway import Allowance, create_server, upstream_json

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--max-usd", default="0.02")
    parser.add_argument("--max-requests", type=int, default=4)
    args = parser.parse_args()
    key = getpass.getpass("DeepSeek API key (hidden, memory only): ")
    if not key.strip():
        raise SystemExit("No API key supplied")
    try:
        models = upstream_json(key, "/models").get("data", [])
        balance = upstream_json(key, "/user/balance")
    except Exception:
        raise SystemExit("Discovery failed; no paid model call made. Check key/network.") from None
    print(json.dumps({"models": [m["id"] for m in models],
                      "balanceAvailable": balance.get("is_available"), "paidCalls": 0}))
    if args.discover_only:
        return
    if not balance.get("is_available") or not any(m["id"] == "deepseek-flash" for m in models):
        raise SystemExit("No available balance or verified Flash route; no paid request sent")
    token = secrets.token_urlsafe(32)
    allowance = Allowance(ROOT/".evodsh/live/usage.jsonl", args.max_usd, args.max_requests)
    (ROOT/".evodsh/live/status.json").write_text(json.dumps({"limitUsd": str(allowance.limit), "maxRequests": allowance.max_requests, "outputCap": 512}))
    server = create_server(key, token, allowance, models)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if k not in {"DEEPSEEK_API_KEY", "DEEPSEEK_AUTH_TOKEN"}}
    env["EVODSH_GATEWAY_TOKEN"] = token
    log_path = ROOT/".evodsh/live/web.log"
    print(f"Budget gateway ready: max ${allowance.limit} USD, {allowance.max_requests} calls, 512 output tokens/call")
    print("Open the latest local login link in .evodsh/live/web.log (keep this owner link private).")
    with log_path.open("a") as log:
        log_path.chmod(0o600)
        child = subprocess.Popen(["node", "scripts/dsh-local.mjs", "web", "--patch", "profiles/evodsh-web.cordis.yml",
                                  "--patch", "profiles/live-demo.cordis.yml", "--host", "127.0.0.1", "--port", "5080", "--no-open"],
                                 cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            child.wait()
        except KeyboardInterrupt:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
        finally:
            server.shutdown()
            print(json.dumps({"calls": len(allowance.records), "allowanceChargedUsd": str(allowance.charged)}))


if __name__ == "__main__":
    main()
