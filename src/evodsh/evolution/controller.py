from __future__ import annotations
import json
from pathlib import Path

from ..contracts import validate
from ..evaluation.demo import DemoEvaluator
from ..execution.gates import screen_policy
from ..store import Store, BudgetExhausted
from ..util import canonical, digest
from .proposer import propose
from .selection import compare
from .weakness_miner import mine


def source_fingerprint(policy: dict) -> str:
    # Refuse continuation across an edited evaluator, selector or control plane.
    root=Path(__file__).resolve().parents[1]
    return digest({'policy':policy,'source':{str(p.relative_to(root)):p.read_text() for p in sorted(root.rglob('*'))
                  if p.suffix in {'.py','.json'}}})


def evolve(store: Store, config: dict, baseline: dict) -> dict:
    validate('policy',baseline)
    run=config['run_id']; evaluator=DemoEvaluator()
    with store.writer():
        store.init_run(config,baseline,source_fingerprint(baseline))
        if store.run_row(run)['status']=='completed':
            return status(store,run)
        recovered=store.reconcile(run)
        if recovered:
            with store.db:
                store.audit('run.interruption_reconciled',{'run':run,'uncertainTrials':recovered,'retry':False})
        try:
            while store.run_row(run)['round'] < config['rounds']:
                row=store.run_row(run); parent=row['parent']; round_=row['round']+1
                parent_reports=evaluator.evaluate(store,run,parent,config['model'])
                weaknesses=mine(store,run,parent)
                decisions=[];winner=None;best_gain=-1
                for manifest,policy in propose(run,round_,parent,store.policy(parent),weaknesses,config['candidates_per_round']):
                    screen_policy(manifest,store.policy(parent),policy)
                    store.candidate(manifest,policy,run,round_)
                    reports=evaluator.evaluate(store,run,manifest['candidateId'],config['model'])
                    decision=compare(parent_reports,reports,evaluator.task_ids,seed=config['seed'],**config['selection'])
                    decisions.append((manifest['candidateId'],decision))
                    if decision['accepted'] and decision['gain']>best_gain:
                        winner=manifest['candidateId'];best_gain=decision['gain']
                # One atomic round commit; partially evaluated rounds replay from trial receipts.
                with store.db:
                    for cid,decision in decisions:
                        selected=cid==winner
                        decision={**decision,'selected':selected}
                        store.db.execute('UPDATE versions SET state=?,decision=? WHERE id=?',
                            ('accepted' if selected else 'rejected',canonical(decision),cid))
                        store.audit('candidate.decided',{'run':run,'candidate':cid,**decision})
                    store.db.execute('UPDATE runs SET parent=?,round=?,status=? WHERE id=?',
                        (winner or parent,round_,'running',run))
                    store.audit('round.completed',{'run':run,'round':round_,'parent':parent,'winner':winner})
            with store.db:
                store.db.execute("UPDATE runs SET status='completed' WHERE id=?",(run,))
                store.audit('run.completed',{'run':run})
        except BudgetExhausted as exc:
            with store.db:
                store.db.execute("UPDATE runs SET status='budget_exhausted' WHERE id=?",(run,))
                store.audit('run.stopped',{'run':run,'reason':str(exc)})
        return status(store,run)


def status(store: Store, run: str):
    row=store.run_row(run)
    usage=store.db.execute('SELECT COUNT(*),COALESCE(SUM(charged),0),SUM(CASE WHEN state=\'running\' THEN reserved ELSE 0 END) FROM trials WHERE run_id=?',(run,)).fetchone()
    versions=[{'version':r['id'],'parent':r['parent'],'state':r['state'],'round':r['round'],
               'decision':json.loads(r['decision']) if r['decision'] else None}
              for r in store.db.execute('SELECT * FROM versions WHERE run_id=? ORDER BY round,id',(run,))]
    return {'runId':run,'backend':'demo','status':row['status'],'completedRounds':row['round'],
            'experimentalVersion':row['parent'],'trialCount':usage[0],'chargedTokens':usage[1],
            'reservedTokens':usage[2] or 0,'candidates':versions,
            'claim':'Deterministic engineering demonstration; no real model or benchmark performance claim.'}
