"""Verify the service repair tool through the stdio MCP entry point."""

import json
from pathlib import Path
import subprocess
import sys

from evodsh.util import digest


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_REPORT = ROOT / "examples/results/service-repair/report.json"


def exchange(state, *requests):
    messages = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        *(
            {"jsonrpc": "2.0", "id": index, "method": method, "params": params}
            for index, (method, params) in enumerate(requests, 1)
        ),
    ]
    process = subprocess.run(
        [sys.executable, str(ROOT / "scripts/evidence_mcp.py"), "--state-dir", str(state)],
        input="".join(json.dumps(message) + "\n" for message in messages),
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
        cwd=state,
    )
    responses = [json.loads(line) for line in process.stdout.splitlines()]
    assert [message["id"] for message in responses] == list(range(len(requests) + 1))
    assert responses[0]["result"]["capabilities"] == {"tools": {}}
    return [message["result"] for message in responses[1:]]


def call(**arguments):
    return "tools/call", {"name": "inspect_service_repair", "arguments": arguments}


def write_report(state, contents):
    path = state / "coding-study" / "report.json"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(contents)
    return path


def payload(result):
    assert result["isError"] is False
    return json.loads(result["content"][0]["text"])


def test_stdio_lists_tool_and_returns_verified_summary_and_task_pair(tmp_path):
    contents = PUBLIC_REPORT.read_bytes()
    path = write_report(tmp_path, contents)
    listing, summary, pair = exchange(tmp_path, ("tools/list", {}), call(), call(taskId="ordered-tags"))
    tools = {tool["name"]: tool for tool in listing["tools"]}
    assert set(tools) == {"inspect_run", "inspect_lab", "inspect_service_repair"}
    assert tools["inspect_service_repair"]["annotations"]["readOnlyHint"]
    assert "required" not in tools["inspect_service_repair"]["inputSchema"]

    summary, pair = payload(summary), payload(pair)
    assert summary["reportVerified"] and pair["reportVerified"]
    assert summary["reportSha256"] == pair["reportSha256"] == json.loads(contents)["reportSha256"]
    assert summary["taskIds"] == ["ordered-tags", "backoff-cap"]
    assert summary["selected"] == "focused"
    assert [(row["parent"], row["candidate"], row["accepted"]) for row in summary["rounds"]] == [
        ("seed", "preflight", True), ("preflight", "focused", True),
    ]
    assert all(row["reason"] and row["proposalReason"] for row in summary["rounds"])
    assert summary["baseline"]["totalTokens"] == 35044
    assert summary["improved"]["totalTokens"] == 27210
    assert pair["taskId"] == "ordered-tags"
    assert [
        (row["passedChecks"], row["checks"], row["modelCalls"], row["totalTokens"])
        for row in (pair["baseline"], pair["improved"])
    ] == [(5, 5, 5, 20221), (5, 5, 4, 15887)]
    assert all(len(row["receiptSha256"]) == 64 for row in (pair["baseline"], pair["improved"]))
    assert path.read_bytes() == contents


def test_stdio_reports_missing_unknown_and_invalid_requests(tmp_path):
    missing, = exchange(tmp_path, call())
    assert missing["isError"] is True
    assert "scripts/import_showcase.py" in missing["content"][0]["text"]

    write_report(tmp_path, PUBLIC_REPORT.read_bytes())
    unknown, invalid, extra, null_id = exchange(
        tmp_path, call(taskId="route-join"), call(taskId="../report"), call(reportPath="report.json"), call(taskId=None)
    )
    for result, message in [
        (unknown, "Unknown held-out taskId"),
        (invalid, "Invalid taskId"),
        (extra, "only taskId"),
        (null_id, "Invalid taskId"),
    ]:
        assert result["isError"] is True
        assert message in result["content"][0]["text"]


def test_stdio_rejects_an_inconsistent_report(tmp_path):
    report = json.loads(PUBLIC_REPORT.read_bytes())
    report["baseline"]["modelCalls"] -= 1
    report["reportSha256"] = digest({key: value for key, value in report.items() if key != "reportSha256"})
    write_report(tmp_path, json.dumps(report).encode())
    summary, pair = exchange(tmp_path, call(), call(taskId="ordered-tags"))
    for result in (summary, pair):
        assert result["isError"] is True
        assert "failed integrity or format validation" in result["content"][0]["text"]
