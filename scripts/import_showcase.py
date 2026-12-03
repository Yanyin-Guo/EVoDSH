#!/usr/bin/env python3
"""Import verified public results for native UI playback; no model calls."""
import json
from pathlib import Path
from evodsh.evaluation.study_evidence import validate_report

root=Path(__file__).resolve().parents[1]
report=json.loads((root/'examples/results/service-repair/report.json').read_text())
validate_report(report)
target=root/'.evodsh/coding-study/report.json'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('Imported complete RSI service-repair results. No API requests sent.')
