"""Our conservative paired bootstrap rule. This is NOT RRSI Algorithm 2."""
from __future__ import annotations
import random
import statistics


def compare(parent: list[dict], candidate: list[dict], expected_ids: list[str], *, noise_floor=0.01,
            min_pairs=8, max_token_ratio=1.3, seed=42) -> dict:
    result = {'selector':'evodsh-paired-bootstrap-v1','accepted':False,'reason':'', 'pairs':0}
    p = {r['taskId']:r for r in parent}; c = {r['taskId']:r for r in candidate}
    expected = set(expected_ids)
    if len(p) != len(parent) or len(c) != len(candidate) or set(p) != expected or set(c) != expected:
        return {**result,'reason':'incomplete or duplicate paired task set'}
    result['pairs'] = len(expected)
    if len(expected) < min_pairs:
        return {**result,'reason':'insufficient paired samples'}
    differences=[]
    for task in sorted(expected):
        a,b=p[task],c[task]
        if a['status']=='infra_error' or b['status']=='infra_error':
            return {**result,'reason':'infrastructure failure or uncertain interruption'}
        if a['modelConfigHash']!=b['modelConfigHash'] or a['environmentDigest']!=b['environmentDigest']:
            return {**result,'reason':'model or environment mismatch'}
        if a['score'] is None or b['score'] is None:
            return {**result,'reason':'missing score'}
        if a['status']=='passed' and b['status']!='passed':
            return {**result,'reason':'per-task regression'}
        differences.append((0 if b['status']=='timeout' else b['score'])-(0 if a['status']=='timeout' else a['score']))
    parent_cost=sum(r['inputTokens']+r['outputTokens'] for r in parent)
    candidate_cost=sum(r['inputTokens']+r['outputTokens'] for r in candidate)
    ratio=candidate_cost/parent_cost if parent_cost else (1.0 if not candidate_cost else float('inf'))
    if ratio > max_token_ratio:
        return {**result,'reason':'token cost hard gate', 'parentTokens':parent_cost,'candidateTokens':candidate_cost}
    rng=random.Random(seed)
    samples=sorted(statistics.mean(rng.choices(differences,k=len(differences))) for _ in range(2000))
    gain=statistics.mean(differences);low,high=samples[49],samples[1949]
    accepted = low > noise_floor
    return {**result,'accepted':accepted,'reason':'paired improvement' if accepted else 'gain within noise floor',
            'gain':gain,'ci95':[low,high],'tokenRatio':ratio,
            'parentScore':statistics.mean(r['score'] for r in parent),
            'candidateScore':statistics.mean(r['score'] for r in candidate),
            'limitation':'task-level percentile bootstrap; fixed seed; demo does not estimate model sampling variance'}
