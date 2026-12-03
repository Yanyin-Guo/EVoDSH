from __future__ import annotations
from collections import defaultdict
import json
from ..store import Store
from ..util import digest

SIGNATURES = {'missing_context': 'context-policy', 'missing_verification': 'context-policy',
              'repeated_tool_error': 'context-policy', 'context_overflow': 'context-policy'}


def mine(store: Store, run: str, version: str) -> list[dict]:
    buckets = defaultdict(list)
    tool_errors = defaultdict(list)
    for record in store.evidence_records(run):
        if record['harnessVersion'] != version:
            continue
        payload = json.loads(store.artifact(record['artifactSha256']))
        if not isinstance(payload,dict):
            continue
        signature = payload.get('signature')
        if signature in SIGNATURES:
            buckets[signature].append(record['evidenceId'])
        # Internal normalized observation contract, not an invented DSH hook API.
        observation=payload.get('normalizedObservation',{})
        if not isinstance(observation,dict):
            continue
        if observation.get('kind')=='tool_result' and observation.get('isError') is True:
            key=(record['sessionId'],digest([observation.get('tool'),observation.get('arguments'),observation.get('errorCode')]))
            tool_errors[key].append(record['evidenceId'])
        if observation.get('kind')=='model_error' and observation.get('errorCode')=='context_length_exceeded':
            buckets['context_overflow'].append(record['evidenceId'])
        if observation.get('kind')=='task_result' and observation.get('verificationRequired') is True and observation.get('verificationRun') is False:
            buckets['missing_verification'].append(record['evidenceId'])
    for ids in tool_errors.values():
        if len(ids)>=3:
            buckets['repeated_tool_error'].extend(ids)
    buckets={k:sorted(set(v)) for k,v in buckets.items()}
    return [{'signature':sig,'targetModule':SIGNATURES[sig],'count':len(ids),'evidenceIds':ids,
             'attribution':'association_only'} for sig,ids in sorted(buckets.items(),key=lambda item:(-len(item[1]),item[0]))]
