"""Publication checks for complete native-actor comparisons."""
from evodsh.util import digest


def total(rows):
    return dict(tasks=len(rows), passed=sum(r['passed'] for r in rows),
                checks=sum(r['checks'] for r in rows), passedChecks=sum(r['passedChecks'] for r in rows),
                modelCalls=sum(r['modelCalls'] for r in rows), totalTokens=sum(r['totalTokens'] for r in rows),
                toolOperations=sum(r['toolOperations'] for r in rows))


def validate_report(report):
    """An interrupted actor must never look cheaper than a completed task."""
    body={k:v for k,v in report.items() if k!='reportSha256'}
    if digest(body)!=report['reportSha256']:
        raise ValueError('Report content hash mismatch')
    pairs={}
    for row in report['testTrials']:
        if row['finishReason']!='completed':
            raise ValueError('Interrupted actor cannot enter published comparison')
        if row['modelCalls']!=len(row['usage']):
            raise ValueError('Model calls do not reconcile with usage')
        if row['totalTokens']!=sum(u['totalTokens'] for u in row['usage']):
            raise ValueError('Token sum mismatch')
        if row['toolOperations']!=len(row['operations']) or row['toolOperations']>report['protocol']['toolBudget']:
            raise ValueError('Tool allowance mismatch')
        for op in row['operations']:
            if digest(op['result'])!=op['resultSha256']:
                raise ValueError('Tool observation hash mismatch')
        if digest({k:v for k,v in row.items() if k!='receiptSha256'})!=row['receiptSha256']:
            raise ValueError('Trial content hash mismatch')
        key=(row['taskId'],row['version'])
        if key in pairs:raise ValueError('Duplicate trial')
        pairs[key]=row
    for field,version in [('baseline','seed'),('improved',report['selected'])]:
        rows=[r for r in report['testTrials'] if r['version']==version]
        if total(rows)!=report[field]:raise ValueError('Summary mismatch')
        if sorted(r['taskId'] for r in rows)!=sorted(report['protocol']['taskSplits']['test']):
            raise ValueError('Incomplete held-out comparison')
    return report
