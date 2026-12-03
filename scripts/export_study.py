#!/usr/bin/env python3
"""Export reviewable experiment receipts, excluding auth and runtime data."""
import json
from decimal import Decimal
from pathlib import Path
from evodsh.evaluation.study_evidence import validate_report
from evodsh.util import digest

root=Path(__file__).resolve().parents[1]
source=root/'.evodsh/coding-study'
out=root/'examples/results/service-repair'
report=validate_report(json.loads((source/'report.json').read_text()))
out.mkdir(parents=True,exist_ok=True)
def write(name,value):
    text=json.dumps(value,ensure_ascii=False,indent=2)+'\n'
    if '/home/' in text or 'Bearer ' in text:raise ValueError('Private runtime data in export')
    (out/name).write_text(text)
write('report.json',report)
write('trials.json',[json.loads(p.read_text()) for p in sorted((source/'trials').glob('*/result.json'))])
interrupted=[json.loads(p.read_text()) for p in sorted((source/'interrupted').glob('*/result.json'))]
write('interrupted.json',interrupted)
rows={}
for line in (source/'gateway-usage.jsonl').read_text().splitlines():
    row=json.loads(line);rows[row['id']]=row
public_fields={'id','model','servedModel','status','usage','chargedUsd','estimatedUsd','currency','pricing','priceSource','priceDate'}
receipts=[{k:v for k,v in r.items() if k in public_fields} for r in rows.values()]
write('api-receipts.json',receipts)
write('accounting.json',dict(requests=len(receipts),estimatedUsd=str(sum((Decimal(r['chargedUsd']) for r in receipts),Decimal(0))),
    pricing='peak list-price estimate; provider billing may differ',
    includes='baseline, optimization, held-out evaluation, interrupted attempts and reruns',
    interruptedTrials=[r['id'] for r in interrupted],
    retryReason='Gateway conservative reservation stopped three trials before completion; complete reruns replace them in task comparisons. Their API costs remain in the ledger.',
    comparison='Only completed actor runs enter the paired held-out comparison.',
    reportSha256=report['reportSha256'],receiptsSha256=digest(receipts)))
print('Exported complete report, all trials, interruptions and API accounting.')
