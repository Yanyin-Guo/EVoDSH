import json
from copy import deepcopy
import pytest
from evodsh.evolution.controller import evolve,source_fingerprint
from evodsh.evolution.selection import compare
from evodsh.evaluation.demo import DemoEvaluator
from evodsh.registry.releases import promote
from evodsh.store import BudgetExhausted
from evodsh.util import canonical,digest


def test_three_rounds_evidence_selection_and_idempotent_resume(store,config,policy):
    before=deepcopy(policy)
    result=evolve(store,config,policy)
    assert result['status']=='completed' and result['completedRounds']==3
    assert result['trialCount']==112 and result['chargedTokens']==17600
    assert len([c for c in result['candidates'] if c['state']=='accepted'])==2
    assert len([c for c in result['candidates'] if c['decision']['reason']=='per-task regression'])==2
    final=store.policy(result['experimentalVersion'])
    assert final['retrieveEvidence'] and final['requireVerification']
    assert policy==before
    assert store.verify()['verified_evidence']==112
    audit_count=store.db.execute('SELECT COUNT(*) FROM audit').fetchone()[0]
    assert evolve(store,config,policy)==result
    assert store.db.execute('SELECT COUNT(*) FROM audit').fetchone()[0]==audit_count
    manifest=json.loads(store.db.execute("SELECT manifest FROM versions WHERE state='accepted' LIMIT 1").fetchone()[0])
    assert manifest['evidenceIds']
    with pytest.raises(ValueError,match='demo-only'):
        promote(store,result['experimentalVersion'],'test-human')


def test_budget_stops_before_dispatch(store,config,policy):
    config['budget']['max_trials']=5
    result=evolve(store,config,policy)
    assert result['status']=='budget_exhausted' and result['trialCount']==5
    assert result['completedRounds']==0


def test_token_reservations_stop_dispatch(store,config,policy):
    config['budget']['max_tokens']=999
    result=evolve(store,config,policy)
    assert result['status']=='budget_exhausted' and result['trialCount']==0


def test_resume_rejects_changed_protocol(store,config,policy):
    evolve(store,config,policy)
    config['selection']['noise_floor']=0.02
    with pytest.raises(ValueError,match='identical config'):
        evolve(store,config,policy)


def test_interruption_never_repeats_uncertain_trial(store,config,policy):
    store.init_run(config,policy,source_fingerprint(policy))
    parent=store.run_row('demo')['parent'];task=DemoEvaluator.task_ids[0]
    tid,existing=store.reserve_trial('demo',parent,task)
    assert existing is None
    with pytest.raises(RuntimeError,match='uncertain outcome'):
        store.reserve_trial('demo',parent,task)
    result=evolve(store,config,policy)
    report=next(r for r in store.reports('demo',parent) if r['trialId']==tid)
    assert report['status']=='infra_error' and report['score'] is None
    assert store.db.execute('SELECT charged FROM trials WHERE id=?',(tid,)).fetchone()[0]==1000
    assert not any(c['state']=='accepted' for c in result['candidates'])
    assert result['trialCount']==112


def test_two_controllers_excluded(tmp_path,config,policy):
    from evodsh.store import Store
    with Store(tmp_path) as a,Store(tmp_path) as b,a.writer():
        with pytest.raises(RuntimeError,match='writer lock'):
            with b.writer():pass


def test_partial_round_resume_uses_completed_receipts(store,config,policy):
    from evodsh.evolution.proposer import propose
    from evodsh.evolution.weakness_miner import mine
    store.init_run(config,policy,source_fingerprint(policy));parent=store.run_row('demo')['parent']
    evaluator=DemoEvaluator();evaluator.evaluate(store,'demo',parent,config['model'])
    manifest,next_policy=next(propose('demo',1,parent,policy,mine(store,'demo',parent),2))
    store.candidate(manifest,next_policy,'demo',1)
    evaluator.evaluate(store,'demo',manifest['candidateId'],config['model'])
    result=evolve(store,config,policy)
    assert result['trialCount']==112 and result['chargedTokens']==17600


def trial(task,score,status=None,model='a',env='b'):
    return dict(taskId=task,status=status or ('passed' if score==1 else 'failed'),score=score,
                modelConfigHash=model,environmentDigest=env,inputTokens=100,outputTokens=10)


def test_selector_rejects_missing_duplicate_regression_and_environment():
    parent=[trial(str(n),0) for n in range(16)];candidate=[trial(str(n),1) for n in range(16)];ids=[str(n) for n in range(16)]
    assert compare(parent,candidate,ids)['accepted']
    assert not compare(parent,candidate[:-1],ids)['accepted']
    assert not compare(parent,candidate+[candidate[0]],ids)['accepted']
    candidate[0]['modelConfigHash']='other'
    assert 'mismatch' in compare(parent,candidate,ids)['reason']
    candidate[0]=trial('0',None,status='infra_error')
    assert 'infrastructure' in compare(parent,candidate,ids)['reason']
    candidate[0]=trial('0',0,status='timeout');parent[0]=trial('0',1)
    assert compare(parent,candidate,ids)['reason']=='per-task regression'


def test_selector_cost_gate():
    p=[trial(str(n),0) for n in range(8)];c=[trial(str(n),1) for n in range(8)]
    c[0]['inputTokens']=10000
    assert compare(p,c,[str(n) for n in range(8)])['reason']=='token cost hard gate'


def test_detectors_group_repeat_errors_without_mixing_sessions(store):
    from evodsh.evolution.weakness_miner import mine
    for n in range(3):
        store.evidence('r','t','s','v',n,'observation',{'normalizedObservation':
            {'kind':'tool_result','tool':'bash','arguments':{'command':'pytest'},'isError':True,'errorCode':'missing_dependency'}})
    store.evidence('r','t','s','v',3,'observation',{'normalizedObservation':
        {'kind':'model_error','errorCode':'context_length_exceeded'}})
    store.evidence('r','t','s','v',4,'observation',{'normalizedObservation':
        {'kind':'task_result','verificationRequired':True,'verificationRun':False}})
    weaknesses=mine(store,'r','v')
    assert {w['signature'] for w in weaknesses}=={'repeated_tool_error','context_overflow','missing_verification'}
    assert weaknesses[0]['count']==3 and weaknesses[0]['attribution']=='association_only'
    assert not mine(store,'r','other-version')
