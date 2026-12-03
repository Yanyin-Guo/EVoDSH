"""Deterministic control-flow fixture; never a benchmark or a model performance claim."""
from __future__ import annotations
from ..contracts import validate
from ..store import Store
from ..util import digest

TASKS = tuple((f'{kind}-{n}', kind) for kind in ('context', 'verification', 'tool-loop', 'basic') for n in range(4))
ENVIRONMENT = 'demo-fixture:sha256:' + digest(TASKS)


class DemoEvaluator:
    task_ids = [t for t, _ in TASKS]

    def evaluate(self, store: Store, run: str, version: str, model: dict) -> list[dict]:
        policy = validate('policy', store.policy(version))
        reports = []
        for task,kind in TASKS:
            tid, existing = store.reserve_trial(run,version,task)
            if existing:
                reports.append(existing); continue
            # Trusted fixture grades observable booleans; no candidate code runs on the host.
            passed = {'context': policy['retrieveEvidence'],
                      'verification': policy['requireVerification'],
                      'tool-loop': policy['maxToolRetries'] <= 2,
                      'basic': True}[kind]
            tokens = 120 + (10 if policy['retrieveEvidence'] else 0) + (15 if policy['requireVerification'] else 0)
            evidence = store.evidence(run,task,tid,version,0,'task.completed',
                {'fixture':True,'kind':kind,'passed':passed,'policyHash':digest(policy),
                 'signature':None if passed else {'context':'missing_context', 'verification':'missing_verification', 'tool-loop':'repeated_tool_error'}.get(kind)})
            report = validate('trial',dict(schemaVersion=1,trialId=tid,candidateId=version,taskId=task,
                environmentDigest=ENVIRONMENT,modelConfigHash=digest(model),status='passed' if passed else 'failed',
                score=1.0 if passed else 0.0,inputTokens=tokens,outputTokens=20,durationMs=1,evidenceRefs=[evidence]))
            store.complete_trial(report)
            reports.append(report)
        return reports
