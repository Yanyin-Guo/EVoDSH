"""Financial accounting and MCP boundary checks; no provider network traffic."""
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from live_gateway import Allowance, price, turn_key
from evidence_mcp import dispatch
from live_gateway import create_server


def test_cached_tokens_are_disjoint_and_unknown_prices_fail():
    assert price("deepseek-flash", {"prompt_tokens": 1000, "prompt_cache_hit_tokens": 400, "completion_tokens": 100}) == Decimal("0.0003024")
    with pytest.raises(ValueError):
        price("unknown", {"prompt_tokens": 1, "completion_tokens": 1})
    with pytest.raises(ValueError):
        price("deepseek-flash", {"prompt_tokens": 2, "completion_tokens": 1, "prompt_cache_hit_tokens": 3})


def test_allowance_survives_restart_and_reserves_uncertain_requests(tmp_path):
    path = tmp_path/"usage.jsonl"
    allowance = Allowance(path, "0.02", 2)
    messages = [{"role": "user", "content": "private prompt must not be persisted"}]
    row = allowance.reserve("deepseek-flash", b"request", messages, 512)
    assert allowance.charged > 0
    recovered = Allowance(path, "0.02", 2)
    assert recovered.charged == allowance.charged
    recovered.finish(row, None, "interrupted")
    assert recovered.charged == allowance.charged
    assert "private prompt" not in path.read_text()
    assert path.stat().st_mode & 0o077 == 0


def test_request_limit_and_money_limit_block_before_sending(tmp_path):
    allowance = Allowance(tmp_path/"a", "0.02", 1)
    row = allowance.reserve("deepseek-flash", b"x", [], 512)
    allowance.finish(row, {"prompt_tokens": 1, "completion_tokens": 1}, "completed")
    with pytest.raises(ValueError, match="exhausted"):
        allowance.reserve("deepseek-flash", b"x", [], 512)
    cheap = Allowance(tmp_path/"b", "0.00001", 4)
    with pytest.raises(ValueError, match="exhausted"):
        cheap.reserve("deepseek-flash", b"x", [], 512)
    assert not cheap.records


def test_tool_followup_groups_with_question_but_next_question_is_new():
    initial = [{"role": "user", "content": "question"}]
    followup = initial+[{"role": "assistant", "tool_calls": []}, {"role": "tool", "content": "result"}]
    assert turn_key(initial) == turn_key(followup)
    assert turn_key(followup+[{"role": "user", "content": "next"}]) != turn_key(initial)


def test_mcp_advertises_readonly_tool_and_rejects_path_escape():
    assert dispatch({"method": "tools/list"}, None)["tools"][0]["annotations"]["readOnlyHint"]
    with pytest.raises(ValueError):
        dispatch({"method": "tools/call", "params": {"name": "inspect_run", "arguments": {"runId": "../secrets"}}}, None)
    result = subprocess.run([sys.executable, "scripts/evidence_mcp.py", "--state-dir", ".evodsh"],
        input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}})+"\n", text=True, capture_output=True, check=True, cwd=ROOT)
    assert json.loads(result.stdout)["result"]["serverInfo"]["name"] == "gyy-evodsh-evidence"


def test_http_gateway_auth_caps_stream_receipts_and_blocks_retries(tmp_path, monkeypatch):
    import http.client
    import io
    import threading
    import urllib.request
    calls = []
    upstream_key = "test-provider-secret"

    def upstream(request, timeout):
        calls.append(json.loads(request.data))
        assert request.get_header("Authorization") == "Bearer "+upstream_key
        return io.BytesIO(b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens":100,"completion_tokens":2,"prompt_cache_hit_tokens":20}}\n\ndata: [DONE]\n\n')

    monkeypatch.setattr(urllib.request, "urlopen", upstream)
    allowance = Allowance(tmp_path/"usage.jsonl", "0.02", 1)
    server = create_server(upstream_key, "test-scoped-token", allowance, [{"id": "deepseek-flash"}], port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def send(body, authenticated=True):
        client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["Authorization"] = "Bearer test-scoped-token"
        client.request("POST", "/v1/chat/completions", json.dumps(body), headers)
        response = client.getresponse()
        result = response.status, response.read()
        client.close()
        return result

    request = {"model": "deepseek-flash", "messages": [{"role": "user", "content": "private input"}], "max_tokens": 9999, "stream": True}
    try:
        assert send(request, False)[0] == 401
        assert not calls
        assert send({**request, "model": "expensive-unknown"})[0] == 429
        assert not calls
        status, output = send(request)
        assert status == 200 and b"[DONE]" in output
        assert calls[0]["max_tokens"] == 512
        assert calls[0]["thinking"] == {"type": "disabled"}
        assert calls[0]["stream_options"] == {"include_usage": True}
        assert next(iter(allowance.records.values()))["status"] == "completed"
        assert allowance.charged == Decimal("0.00002652")
        assert send(request)[0] == 429
        assert len(calls) == 1
        log = allowance.path.read_text()
        assert upstream_key not in log and "test-scoped-token" not in log and "private input" not in log
        # A timeout before response headers must fail promptly, retain its
        # reservation, and never echo the provider's diagnostic or retry.
        def failed_upstream(request, timeout):
            calls.append(json.loads(request.data))
            raise OSError("provider-private-diagnostic")
        monkeypatch.setattr(urllib.request, "urlopen", failed_upstream)
        settled = threading.Event()
        finish = allowance.finish
        def finish_and_notify(*args):
            finish(*args)
            settled.set()
        monkeypatch.setattr(allowance, "finish", finish_and_notify)
        allowance.max_requests = 2
        status, output = send(request)
        assert status == 502 and b"provider-private-diagnostic" not in output
        assert settled.wait(2)
        failed = list(allowance.records.values())[-1]
        assert failed["status"] == "interrupted"
        assert failed["chargedUsd"] == failed["reservationUsd"]
        assert "estimatedUsd" not in failed
        assert send(request)[0] == 429
        assert len(calls) == 2
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
