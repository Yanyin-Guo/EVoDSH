#!/usr/bin/env python3
"""Read-only MCP stdio adapter for verified EvoDSH evidence. No model/network calls."""
import argparse
import json
import re
import sys
from pathlib import Path

from dashboard_data import Console
from evodsh.evaluation.study_evidence import validate_report
from evodsh.evolution.lab import load_lab

MAX_STUDY_REPORT_BYTES = 4 * 1024 * 1024


def inspect_run(console, run_id):
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", run_id):
        raise ValueError("Invalid run identifier")
    data = console.detail(run_id)
    candidates = []
    for candidate in data["candidates"]:
        proofs = []
        for eid in candidate["manifest"]["evidenceIds"][:1]:
            evidence = console.evidence(eid)  # SHA-256 checked, never raw path lookup
            proofs.append({"evidenceId": eid, "sha256Verified": evidence["verified"],
                           "task": evidence["record"]["taskId"]})
        decision = candidate.get("decision") or {}
        candidates.append({"id": candidate["id"], "state": candidate["state"],
                           "reason": decision.get("reason"), "gain": decision.get("gain"),
                           "ci95": decision.get("ci95"), "evidence": proofs})
    return {"runId": run_id, "backend": data["run"]["config"]["backend"],
            "synthetic": data["run"]["config"]["backend"] == "demo",
            "candidates": candidates, "trials": len(data["trials"]),
            "releaseRule": "Demo candidates cannot be promoted to production. Accepted is an experiment state, not a release."}


def inspect_service_repair(state: Path, arguments: dict) -> dict:
    if not isinstance(arguments, dict) or arguments.keys() - {"taskId"}:
        raise ValueError("Expected an empty object or an object with only taskId.")
    task_id = arguments.get("taskId")
    if "taskId" in arguments and (
        not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", task_id)
    ):
        raise ValueError("Invalid taskId. Call without arguments to list available task IDs.")

    try:
        with (state / "coding-study" / "report.json").open("rb") as file:
            raw = file.read(MAX_STUDY_REPORT_BYTES + 1)
    except FileNotFoundError as exc:
        raise ValueError("Service repair report is missing. Run python scripts/import_showcase.py to import the example.") from exc
    except OSError as exc:
        raise ValueError("Unable to read the service repair report.") from exc
    if len(raw) > MAX_STUDY_REPORT_BYTES:
        raise ValueError("Service repair report exceeds the 4 MiB inspection limit.")

    try:
        report = validate_report(json.loads(raw))
        task_ids = report["protocol"]["taskSplits"]["test"]
        result = {
            "reportId": report["id"],
            "reportSha256": report["reportSha256"],
            "reportVerified": True,
            "selected": report["selected"],
        }
        if task_id is None:
            round_fields = ("round", "parent", "candidate", "accepted", "reason", "parentSummary", "candidateSummary")
            return {
                **result,
                "taskIds": task_ids,
                "baseline": report["baseline"],
                "improved": report["improved"],
                "rounds": [
                    {**{key: row[key] for key in round_fields}, "proposalReason": row["proposal"]["reason"]}
                    for row in report["rounds"]
                ],
            }
        if task_id in task_ids:
            trials = {row["version"]: row for row in report["testTrials"] if row["taskId"] == task_id}
            fields = (
                "id", "version", "passed", "passedChecks", "checks", "modelCalls",
                "totalTokens", "toolOperations", "durationSeconds", "traceSha256", "receiptSha256",
            )
            baseline, improved = ({key: trials[version][key] for key in fields}
                                  for version in ("seed", report["selected"]))
            return {**result, "taskId": task_id, "title": trials["seed"]["title"],
                    "baseline": baseline, "improved": improved}
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError) as exc:
        raise ValueError("Service repair report failed integrity or format validation.") from exc
    raise ValueError("Unknown held-out taskId. Call without arguments to list available task IDs.")


TOOL = {"name": "inspect_run", "description": "Read EvoDSH candidate decisions and SHA-256-verified source evidence. Demo metrics are synthetic; never claim real model gains.",
        "inputSchema": {"type": "object", "properties": {"runId": {"type": "string"}}, "required": ["runId"], "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}}
LAB_TOOL = {"name": "inspect_lab", "description": "Read a verified local RSI lab report: recursion, candidate gates, measured module ablations and final-test boundary. Frozen scripted solver, not LLM performance.",
            "inputSchema": {"type": "object", "properties": {"runId": {"type": "string"}}, "required": ["runId"], "additionalProperties": False},
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}}
SERVICE_REPAIR_TOOL = {
    "name": "inspect_service_repair",
    "description": "Read the verified service repair study. Omit taskId for round decisions, paired totals, and available task IDs. Supply a held-out taskId for a baseline versus improved comparison.",
    "inputSchema": {
        "type": "object",
        "properties": {"taskId": {"type": "string", "minLength": 1, "maxLength": 128,
                                  "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"}},
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
}


def dispatch(request, console):
    method, params = request.get("method"), request.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}}, "serverInfo": {"name": "gyy-evodsh-evidence", "version": "0.2.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL, LAB_TOOL, SERVICE_REPAIR_TOOL]}
    if method == "tools/call":
        if params.get("name") == SERVICE_REPAIR_TOOL["name"]:
            try:
                result = inspect_service_repair(console.state, params.get("arguments", {}))
            except ValueError as exc:
                return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
            return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}
        arguments = params.get("arguments") or {}
        if params.get("name") not in {"inspect_run", "inspect_lab"} or set(arguments) != {"runId"}:
            raise ValueError("Only read-only run inspection is supported")
        if params['name'] == 'inspect_lab':
            report = load_lab(console.state, arguments['runId'])
            result = {k: report[k] for k in ('id', 'backend', 'selected', 'rounds', 'attribution', 'holdout', 'suppressed', 'budget', 'release', 'claim', 'reportSha256')}
            result['reportVerified'] = True
        else:
            result = inspect_run(console, arguments["runId"])
        return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}
    raise ValueError("Unsupported method")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-dir", type=Path, required=True)
    args = parser.parse_args()
    console = Console(args.state_dir)
    for line in sys.stdin:
        request = {}
        try:
            if len(line) > 65536:
                raise ValueError("Request too large")
            request = json.loads(line)
            if "id" not in request:  # initialized/cancelled notifications
                continue
            result = dispatch(request, console)
            response = {"jsonrpc": "2.0", "id": request["id"], "result": result}
        except Exception:
            response = {"jsonrpc": "2.0", "id": request.get("id"), "error": {"code": -32602, "message": "Evidence query failed; check run identifier and evidence integrity"}}
        print(json.dumps(response, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
