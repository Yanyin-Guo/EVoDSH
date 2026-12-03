"""Trusted normalizer boundary, separate from agent-reported success.

Harbor owns grading. Call this on controller-collected Harbor result data, never
on JSON supplied as a candidate's self-reported pass/fail.
"""
from __future__ import annotations
from ..contracts import validate


def normalize(*,trial_id: str,candidate_id: str,task_id: str,environment_digest: str,model_hash: str,
              reward: float | None,error_type: str | None,input_tokens: int,output_tokens: int,
              duration_ms: int,evidence_refs: list[str]) -> dict:
    if error_type in {'AgentTimeoutError','TrialTimeoutError'}:
        status='timeout'; score=0.0
    elif error_type:
        status='infra_error'; score=None
    elif reward is None:
        status='infra_error'; score=None
    else:
        if not 0<=reward<=1:
            raise ValueError('Harbor reward outside preregistered [0,1] range')
        score=reward;status='passed' if reward==1 else 'failed'
    return validate('trial',dict(schemaVersion=1,trialId=trial_id,candidateId=candidate_id,taskId=task_id,
        environmentDigest=environment_digest,modelConfigHash=model_hash,status=status,score=score,
        inputTokens=input_tokens,outputTokens=output_tokens,durationMs=duration_ms,evidenceRefs=evidence_refs))
