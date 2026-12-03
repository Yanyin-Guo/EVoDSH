"""Admission invokes the real Cordis Loader probe, exclusively inside a sandbox."""
from __future__ import annotations
import json
from pathlib import Path
from .candidate_runner import DockerRunner


def admit(runner: DockerRunner, source: Path, entry: str) -> dict:
    if not entry.startswith('/candidate/plugins/evolvable/') or '..' in Path(entry).parts:
        raise ValueError('entry must be within the evolvable candidate mount')
    result=runner.run(source,['node','/opt/evodsh/loader-probe.mjs',entry])
    if result.returncode:
        raise ValueError('real DSH Loader admission failed')
    rows=[line.removeprefix('EVODSH_LOADER=') for line in result.stdout.splitlines() if line.startswith('EVODSH_LOADER=')]
    if len(rows)!=1:
        raise ValueError('missing unique Loader receipt')
    receipt=json.loads(rows[0])
    if receipt.get('loaded') is not True or receipt.get('disposed') is not True:
        raise ValueError('incomplete Loader lifecycle receipt')
    # Receipt is candidate-process output, not a trusted proof against malicious code.
    return receipt
