import copy
import json
from pathlib import Path
import pytest
from evodsh.evaluation.study_evidence import validate_report
from evodsh.util import digest

ROOT=Path(__file__).resolve().parents[1]

def load():
    return json.loads((ROOT/'examples/results/service-repair/report.json').read_text())

def rehash(report):
    report['reportSha256']=digest({k:v for k,v in report.items() if k!='reportSha256'})
    return report

def test_public_results_reconcile():
    validate_report(load())

def test_interrupted_actor_cannot_be_published_as_a_saving():
    r=load();r['testTrials'][0]['finishReason']='error'
    with pytest.raises(ValueError,match='Interrupted'):validate_report(rehash(r))

def test_tampered_observation_or_summary_is_rejected():
    r=load();r['testTrials'][0]['operations'][0]['result']['target']='elsewhere.py'
    with pytest.raises(ValueError,match='observation'):validate_report(rehash(r))
    r=load();r['improved']['totalTokens']-=1
    with pytest.raises(ValueError,match='Summary'):validate_report(rehash(r))
