#!/usr/bin/env python3
"""Compare local DSH profile traces and explicitly activate an evaluated preflight."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from evodsh.util import digest, safe_id


def read_bytes(path: Path, limit: int = 16384) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{path.name} exceeds its size limit")
    return raw


def text_digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def load_config(path: Path):
    config = json.loads(read_bytes(path))
    root = Path(config["workspace"])
    state = Path(config["stateDirectory"])
    observation = Path(config["observationFile"])
    if not root.is_absolute() or not state.is_absolute() or observation.is_absolute():
        raise ValueError("Use absolute workspace and stateDirectory paths and a workspace-relative observationFile")
    root = root.resolve(strict=True)
    target = (root / observation).resolve(strict=True)
    if target == root or not target.is_relative_to(root):
        raise ValueError("observationFile must stay within the workspace")
    project_file = str(target.relative_to(root))
    text = read_bytes(target, 24000).decode("utf-8").strip()
    if not text:
        raise ValueError("observationFile is empty")
    policy = {"workspace": str(root), "observationFile": project_file,
              "observationSha256": text_digest(f"EVoDSH preflight observation ({project_file}):\n{text}")}
    return state, policy


def read_trial(state: Path, session: str, mode: str, policy: dict, expected: str) -> dict:
    inbox = state / "traces" / text_digest(safe_id(session))
    records = []
    for path in (inbox / "records").glob("*.json"):
        if len(records) >= 4096:
            raise ValueError("Too many records for a single comparison session")
        row = json.loads(read_bytes(path))
        seq = row["sequence"]
        evidence_id = digest(["portable-rsi", session, seq])
        version = "baseline" if mode == "baseline" else "preflight"
        if (type(seq) is not int or seq < 0 or row["runId"] != "portable-rsi" or row["sessionId"] != session
                or row["harnessVersion"] != version or row["evidenceId"] != evidence_id
                or path.name != evidence_id + ".json"):
            raise ValueError("Trace record identity mismatch")
        checksum = row["artifactSha256"]
        if not isinstance(checksum, str) or len(checksum) != 64 or any(c not in "0123456789abcdef" for c in checksum):
            raise ValueError("Invalid trace artifact hash")
        raw = read_bytes(inbox / "artifacts" / checksum[:2] / checksum)
        if sha256(raw).hexdigest() != checksum:
            raise ValueError("Trace artifact hash mismatch")
        records.append((seq, row["eventType"], json.loads(raw), checksum))

    # A single human task per fresh session keeps history and costs comparable.
    records.sort(key=lambda row: row[0])
    events = {}
    for _, kind, data, _ in records:
        events.setdefault(kind, []).append(data)
    ends = events.get("turn/end", [])
    starts = events.get("turn/start", [])
    prompts = [row["promptSha256"] for row in events.get("user/message", []) if "promptSha256" in row]
    if len(starts) != 1 or len(ends) != 1 or len(prompts) != 1 or ends[0]["finishReason"] != "completed":
        raise ValueError(f"{session} must contain one completed turn from a fresh session")
    if ends[0]["mode"] != mode or ends[0]["policy"] != policy:
        raise ValueError("Trial mode or workspace policy does not match the requested comparison")
    observations = {row["observationSha256"] for row in events.get("user/message", []) if "observationSha256" in row}
    if observations != ({policy["observationSha256"]} if mode == "trial" else set()):
        raise ValueError("The session did not admit the expected preflight context")
    calls = events.get("assistant/message", [])
    routes = {(row["provider"], row["model"]) for row in calls}
    headers = events.get("request/header", [])
    if (not calls or len(routes) != 1 or not headers or events.get("assistant/attempt")
            or any(row["interrupted"] or type(row["totalTokens"]) is not int or row["totalTokens"] <= 0
                   for row in calls)):
        raise ValueError("A comparison requires complete usage on one model route with no failed attempts")
    return {
        "sessionId": session,
        "route": list(next(iter(routes))),
        "promptSha256": prompts[0],
        "requestSha256": headers[0]["requestSha256"],
        "passed": calls[-1]["answerSha256"] == expected,
        "modelCalls": len(calls),
        "totalTokens": sum(row["totalTokens"] for row in calls),
        "toolCalls": len(events.get("tool/call", [])),
        "traceSha256": digest([[seq, kind, checksum] for seq, kind, _, checksum in records]),
    }


def compare(state: Path, policy: dict, pairs: list) -> dict:
    comparisons = []
    used_sessions = set()
    for baseline_id, candidate_id, expected_file in pairs:
        if baseline_id == candidate_id or baseline_id in used_sessions or candidate_id in used_sessions:
            raise ValueError("Each pair must use two distinct, unused sessions")
        used_sessions.update((baseline_id, candidate_id))
        expected = text_digest(read_bytes(Path(expected_file), 24000).decode("utf-8").strip())
        baseline = read_trial(state, baseline_id, "baseline", policy, expected)
        candidate = read_trial(state, candidate_id, "trial", policy, expected)
        if any(baseline[field] != candidate[field] for field in ("route", "promptSha256", "requestSha256")):
            raise ValueError("Pair must use the same prompt, initial model settings, and model route")
        comparisons.append({"baseline": baseline, "candidate": candidate, "expectedSha256": expected})

    def totals(side):
        return {field: sum(row[side][field] for row in comparisons)
                for field in ("passed", "modelCalls", "totalTokens", "toolCalls")}

    before, after = totals("baseline"), totals("candidate")
    if any(row["baseline"]["passed"] and not row["candidate"]["passed"] for row in comparisons):
        reason = "per-task regression"
    elif after["passed"] != len(comparisons):
        reason = "candidate failed an independent answer check"
    elif after["totalTokens"] > before["totalTokens"]:
        reason = "token cost increased"
    elif after["passed"] > before["passed"] or (
        (after["modelCalls"], after["totalTokens"]) < (before["modelCalls"], before["totalTokens"])
    ):
        reason = "paired improvement"
    else:
        reason = "no measured improvement"
    return {"schemaVersion": 1, "accepted": reason == "paired improvement", "reason": reason, "policy": policy,
            "baseline": before, "candidate": after, "pairs": comparisons}


def write_json_atomic(path: Path, value: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".rsi-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(value, stream)
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def activate(state: Path, result: dict):
    checksum = digest(result)
    write_json_atomic(state / "comparisons" / (checksum + ".json"), result)
    write_json_atomic(state / "active.json", {
        "schemaVersion": 1, "accepted": True, "policy": result["policy"], "comparisonSha256": checksum,
    })


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("compare", "activate"):
        commands.add_parser(command).add_argument(
            "--pair", nargs=3, action="append", required=True, metavar=("BASELINE_ID", "TRIAL_ID", "EXPECTED_TEXT"),
        )
    commands.add_parser("disable")
    args = parser.parse_args(argv)
    try:
        if args.command == "disable":
            state = Path(json.loads(read_bytes(args.config))["stateDirectory"])
            if not state.is_absolute():
                raise ValueError("stateDirectory must be absolute")
            (state / "active.json").unlink(missing_ok=True)
            print(json.dumps({"activated": False}))
            return 0
        state, policy = load_config(args.config)
        result = compare(state, policy, args.pair)
        if args.command == "activate" and result["accepted"]:
            activate(state, result)
            result["activated"] = True
        print(json.dumps(result, indent=2))
        return 0 if result["accepted"] else 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"evodsh-rsi-profile: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
