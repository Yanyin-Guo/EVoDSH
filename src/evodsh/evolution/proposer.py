"""Bounded, data-only demo proposer; production RRSI remains a separate integration."""
from copy import deepcopy
from ..contracts import validate
from ..util import digest

POLICY_PATH = 'plugins/evolvable/context-policy/policy.json'


def propose(run: str, round_: int, parent: str, policy: dict, weaknesses: list[dict], count: int):
    target = next((w for w in weaknesses if w['signature'] in {'missing_context','missing_verification'}),None)
    for slot in range(count):
        next_policy=deepcopy(policy)
        if target:
            key={'missing_context':'retrieveEvidence','missing_verification':'requireVerification'}[target['signature']]
            next_policy[key]=True
            if slot == 1:
                next_policy['maxToolRetries']=4  # Deliberate regression candidate tests rejection.
            hypothesis=f"Enable {key} to address {target['signature']}" + ('; increase retry allowance' if slot else '')
            refs=target['evidenceIds']
        else:
            hypothesis='No unresolved supported weakness; verify no-op rejection'
            refs=[]
        validate('policy',next_policy)
        cid='cand-'+digest([run,round_,slot,parent,next_policy])[:20]
        manifest=validate('candidate',dict(schemaVersion=1,candidateId=cid,parentVersion=parent,
            targetModule='context-policy',hypothesis=hypothesis,evidenceIds=refs,patchRef='sha256:'+digest(next_policy),
            changedPaths=[POLICY_PATH] if next_policy!=policy else [],dependencyIds=[],evaluationPlanId='smoke-v1'))
        yield manifest,next_policy
