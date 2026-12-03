"""Small loopback-only DeepSeek experiment gateway. No credentials on disk.

This is a conservative experiment allowance, not a replacement for provider billing.
Upstream errors or missing usage consume the reservation; never automatically retry.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PRICE_DATE = "2026-12-02"
PRICE_SOURCE = "https://api-docs.deepseek.com/quick_start/pricing/"
# USD / million tokens, peak list price (conservative even off peak).
PRICES = {"deepseek-flash": (Decimal("0.3"), Decimal("0.006"), Decimal("1.2"))}


def price(model, usage):
    if model not in PRICES:
        raise ValueError("No verified price for this model")
    prompt = int(usage["prompt_tokens"])
    output = int(usage["completion_tokens"])
    hit = int(usage.get("prompt_cache_hit_tokens", 0))
    if min(prompt, output, hit) < 0 or hit > prompt:
        raise ValueError("Invalid provider usage")
    miss_price, hit_price, output_price = PRICES[model]
    return ((prompt-hit)*miss_price + hit*hit_price + output*output_price) / 1_000_000


def turn_key(messages):
    # Preserve the prefix through the last user message: tool-follow-up calls
    # then group with their answer. No prompt text is retained in the receipt.
    last = max((i for i, m in enumerate(messages) if m.get("role") == "user"), default=-1)
    raw = json.dumps(messages[:last+1], sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()[:20]


class Allowance:
    def __init__(self, ledger: Path, limit="0.02", max_requests=4):
        self.path, self.limit, self.max_requests = ledger, Decimal(limit), max_requests
        self.lock = threading.Lock()
        self.records = {}
        ledger.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if ledger.exists():
            for line in ledger.read_text().splitlines():
                row = json.loads(line)
                self.records[row["id"]] = row

    @property
    def charged(self):
        return sum((Decimal(str(r["chargedUsd"])) for r in self.records.values()), Decimal(0))

    def append(self, row):
        with self.path.open("a", encoding="utf-8") as f:
            self.path.chmod(0o600)
            f.write(json.dumps(row, ensure_ascii=False)+"\n")
            f.flush()
            import os
            os.fsync(f.fileno())
        self.records[row["id"]] = row

    def reserve(self, model, body, messages, output_cap):
        # Byte-based allowance plus ample protocol overhead. Only text/tool JSON
        # is accepted, with no remote images or paid search products.
        reservation = (Decimal(len(body)+8192)*PRICES[model][0]+output_cap*PRICES[model][2])/1_000_000
        with self.lock:
            if len(self.records) >= self.max_requests or self.charged+reservation > self.limit:
                raise ValueError("EvoDSH experiment allowance exhausted; no upstream request sent")
            row = dict(id=secrets.token_hex(12), turn=turn_key(messages), model=model,
                       timestamp=time.time(), status="reserved", chargedUsd=str(reservation),
                       reservationUsd=str(reservation), priceDate=PRICE_DATE,
                       priceSource=PRICE_SOURCE, currency="USD", pricing="peak-list-estimate")
            self.append(row)
            return row

    def finish(self, row, usage, status):
        with self.lock:
            row = {**row, "status": status}
            if usage is not None:
                try:
                    amount = price(row["model"], usage)
                    # A schema mismatch must never silently lower the allowance.
                    if amount > Decimal(row["reservationUsd"]):
                        row["status"] = "price-over-reservation"
                    row.update(usage=usage, estimatedUsd=str(amount), chargedUsd=str(amount))
                except (ValueError, KeyError, TypeError):
                    row["status"] = "usage-unknown"
            self.append(row)


def upstream_json(key, path):
    req = urllib.request.Request("https://api.deepseek.com"+path,
                                 headers={"Authorization": "Bearer "+key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def create_server(key, token, allowance, models, port=5081):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass  # never record request headers, prompts, credentials or URLs

        def reply(self, status, value):
            data = json.dumps(value).encode()
            self.response_started = True
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def authenticated(self):
            return secrets.compare_digest(self.headers.get("Authorization", ""), "Bearer "+token)

        def do_GET(self):
            if not self.authenticated():
                return self.reply(401, {"error": {"message": "Unauthorized"}})
            if self.path == "/v1/models":
                return self.reply(200, {"object": "list", "data": models})
            return self.reply(404, {"error": {"message": "Unknown gateway route"}})

        def do_POST(self):
            self.response_started = False
            if not self.authenticated():
                return self.reply(401, {"error": {"message": "Unauthorized"}})
            if self.path != "/v1/chat/completions":
                return self.reply(404, {"error": {"message": "Unknown gateway route"}})
            row, usage, status = None, None, "usage-unknown"
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 48_000:
                    raise ValueError("Experiment requests must be at most 48KB")
                request = json.loads(self.rfile.read(size))
                model = request.get("model")
                if model not in PRICES or model not in {m["id"] for m in models}:
                    raise ValueError("Model not in the verified low-cost allowlist")
                messages = request["messages"]
                if not isinstance(messages, list):
                    raise ValueError("messages must be an array")
                # Reject multimodal/paid provider tools rather than under-price them.
                if any(isinstance(m.get("content"), list) and any(p.get("type") != "text" for p in m["content"]) for m in messages):
                    raise ValueError("This experiment gateway accepts text only")
                if any(t.get("type") != "function" for t in request.get("tools", [])):
                    raise ValueError("Only local function tools are allowed")
                cap = min(512, max(1, int(request.get("max_tokens", request.get("max_completion_tokens", 512)))))
                request.pop("max_completion_tokens", None)
                request.update(max_tokens=cap, thinking={"type": "disabled"})
                request.pop("reasoning_effort", None)
                if request.get("stream"):
                    request["stream_options"] = {"include_usage": True}
                raw = json.dumps(request, ensure_ascii=False).encode()
                row = allowance.reserve(model, raw, messages, cap)
                req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=raw,
                    headers={"Authorization": "Bearer "+key, "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=90) as response:
                    if request.get("stream"):
                        self.send_response(200)
                        self.response_started = True
                        self.send_header("Content-Type", "text/event-stream")
                        self.send_header("Cache-Control", "no-cache")
                        self.send_header("Connection", "close")
                        self.end_headers()
                        self.close_connection = True
                        complete = False
                        for line in response:
                            if line.startswith(b"data: "):
                                payload = line[6:].strip()
                                if payload == b"[DONE]":
                                    complete = True
                                else:
                                    item = json.loads(payload)
                                    if item.get("model"):
                                        row["servedModel"] = item["model"]
                                    if item.get("usage"):
                                        usage = item["usage"]
                            self.wfile.write(line)
                            self.wfile.flush()
                        status = "completed" if complete and usage else "usage-unknown"
                    else:
                        data = json.load(response)
                        if data.get("model"):
                            row["servedModel"] = data["model"]
                        usage = data.get("usage")
                        status = "completed" if usage else "usage-unknown"
                        self.reply(200, data)
            except urllib.error.HTTPError as error:
                # Do not echo the provider body: it may contain sensitive context.
                status = "upstream-error"
                if not self.response_started:
                    self.reply(error.code, {"error": {"message": "Upstream rejected the request; retries disabled"}})
                else:
                    self.close_connection = True
            except (ValueError, KeyError, TypeError) as error:
                if row is None:
                    self.reply(429, {"error": {"message": str(error)}})
                elif not self.response_started:
                    self.reply(502, {"error": {"message": "Upstream returned invalid usage or stream data"}})
                else:
                    self.close_connection = True
            except Exception:
                status = "interrupted"
                if not self.response_started:
                    self.reply(502, {"error": {"message": "Gateway request failed"}})
                else:
                    self.close_connection = True
            finally:
                if row:
                    allowance.finish(row, usage, status)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
