"""Import an online runtime inbox without sharing the controller database with it."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from .contracts import validate
from .store import Store
from .util import digest


def ingest(store: Store,inbox: Path,*,run: str,task: str,version: str) -> int:
    count=0
    for path in sorted((inbox/'records').glob('*.json')):
        if path.is_symlink():raise ValueError('symlink record rejected')
        record=validate('evidence',json.loads(path.read_text()))
        if (record['runId'],record['taskId'],record['harnessVersion']) != (run,task,version):
            raise ValueError('runtime evidence does not match trusted run/task/version binding')
        expected_id=digest([run,record['sessionId'],record['sequence']])
        if record['evidenceId']!=expected_id or path.name!=expected_id+'.json':
            raise ValueError('evidence identity mismatch')
        sha=record['artifactSha256'];rel=f'artifacts/{sha[:2]}/{sha}'
        if record['artifactRef']!=rel:raise ValueError('noncanonical artifact reference')
        artifact=inbox/rel
        if any(p.is_symlink() for p in (artifact,artifact.parent,artifact.parent.parent)):
            raise ValueError('symlink artifact rejected')
        raw=artifact.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('runtime artifact hash mismatch')
        payload=json.loads(raw)
        # Runtime observations are evidence, never trusted evaluator grades.
        store.evidence(run,task,record['sessionId'],version,record['sequence'],record['eventType'],payload,
                       module=record.get('moduleId','dsh-runtime'),timestamp=record['timestamp'])
        count+=1
    return count
