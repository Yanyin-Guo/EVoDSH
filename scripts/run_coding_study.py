#!/usr/bin/env python3
"""Evidence-driven workflow search evaluated through the actual DSH SDK."""
from __future__ import annotations
import argparse,json,os,re,subprocess,sys,time,urllib.request
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evodsh.evaluation.coding import TASKS,POLICIES,prepare_case,preflight,grade
from evodsh.util import canonical,digest,utcnow

STUDY=ROOT/'.evodsh/coding-study'
STUDY.mkdir(parents=True,exist_ok=True)


def native_patch(case_root,evidence_file):
    base=next((ROOT/'node_modules/.pnpm').glob('@deepseek-ai+dsh-base@*/node_modules/@deepseek-ai/dsh-base/cordis.patch.yml')).read_text()
    disable=set(re.findall(r'- id: (tool-[\w-]+)',base))
    disable={x for x in disable if not x.startswith('tool-registry-')}
    disable.update(['agent-instructions','time-context','llm-retry','session-title-llm','action-cards','creation-recommendations',
                    'plugin-recommendations','tool-document','skill-office','compaction-basic','command-compact','plan-mode'])
    rows=[{'id':key,'disabled':True} for key in sorted(disable)]
    rows += [{'id':'tool-registry-ptc','disabled':True},
             {'id':'system-prompt','config':{'personaPrefix':'You are a precise Python service repair agent. Use the repository tools. Public checks and source hashes are authoritative task observations. Apply a minimal pure-function fix, run checks, then finish with DONE. Do not repeat checks already supplied by the evaluated workflow. You may batch independent inspection tools.'}},
             {'id':'approval','config':{'policy':'never'}},
             {'insert':[
              {'id':'study-provider','name':'@deepseek-ai/dsh-llm-pi-ai/provider','config':{
                'provider':'evodsh-budget','displayName':'Gyy Budget Flash','apiKeyEnv':'EVODSH_GATEWAY_TOKEN',
                'api':'openai-completions','baseURL':'http://127.0.0.1:5081/v1','retryPolicy':{'mode':'normal','maxRetries':0},
                'compat':{'supportsDeveloperRole':False,'supportsReasoningEffort':False,'supportsUsageInStreaming':True,'maxTokensField':'max_tokens','thinkingFormat':'deepseek'},
                'models':[{'id':'deepseek-flash','name':'Flash','contextWindow':1000000,'maxTokens':512,'reasoningEfforts':False}]}},
              {'id':'study-repo-tools','name':'@deepseek-ai/dsh-mcp-manager/server','config':{
                'serverName':'service-repo','transport':'stdio','command':sys.executable,
                'args':[str(ROOT/'scripts/coding_mcp.py'),'--case',str(case_root)],'cwd':str(ROOT),'toolLoading':'eager'}},
              *([{'id':'study-workflow-context','name':str(ROOT/'packages/workflow-context/lib/index.js'),
                  'config':{'evidenceFile':str(evidence_file)}}] if evidence_file.read_text() else []),
             ]}]
    path=case_root/'profile.patch.yml';path.write_text(yaml.safe_dump(rows,sort_keys=False,allow_unicode=True));return path


def evaluate(task,version,policy):
    ident=version+'-'+task['id']
    directory=STUDY/'trials'/ident
    receipt_file=directory/'result.json'
    if receipt_file.exists():
        cached=json.loads(receipt_file.read_text())
        if cached['finishReason']!='completed':raise RuntimeError('Archive the interrupted trial before explicitly retrying; its cost must remain in the ledger')
        return cached
    case_root=directory/'workspace';prepare_case(case_root,task)
    facts=preflight(case_root,policy)
    evidence=directory/'observations.json';evidence.write_text(facts)
    patch=native_patch(case_root,evidence)
    payload=dict(root=str(ROOT),caseRoot=str(case_root),home=str(directory/'dsh-home'),patch=str(patch),
                 prompt=f"Fix {task['signature']} in the service repository. Task: {task['title']}. Use the public contract returned by repository inspection. Keep unrelated modules unchanged. Trial {ident}. Finish with DONE after checks pass.",
                 receipt=str(directory/'actor.json'))
    started=time.monotonic()
    completed=subprocess.run(['node',str(ROOT/'scripts/coding_actor.mjs')],input=canonical(payload),capture_output=True,text=True,env=os.environ,timeout=120,cwd=ROOT)
    (directory/'actor.stderr.log').write_text(completed.stderr)
    if completed.returncode:
        print('Actor failed; diagnostic saved locally.',flush=True)
        raise RuntimeError('DSH SDK actor failed before a complete receipt')
    actor=json.loads((directory/'actor.json').read_text());state=json.loads((case_root/'case.json').read_text())
    final=grade(state['sources'][state['target']],task,final=True)
    usage=actor['usage'];tokens=sum(u.get('totalTokens',u['inputTokens']+u['outputTokens']+u.get('cacheReadTokens',0)+u.get('cacheWriteTokens',0)) for u in usage)
    result=dict(id=ident,taskId=task['id'],title=task['title'],split=task['split'],version=version,policy=policy,
                passed=final['passed'] and actor['finishReason']=='completed',artifactPassed=final['passed'],checks=final['checks'],passedChecks=final['passedChecks'],modelCalls=actor['modelCalls'],
                totalTokens=tokens,outputTokens=sum(u['outputTokens'] for u in usage),durationSeconds=round(time.monotonic()-started,3),
                operations=state['ops'],toolOperations=len(state['ops']),sourceBefore=task['broken'],sourceAfter=state['sources'][state['target']],
                finishReason=actor['finishReason'],usage=usage,traceSha256=digest(actor['events']),
                preflightBytes=len(facts.encode()),model='deepseek-flash',runtime='native-dsh-sdk')
    result['receiptSha256']=digest(result);receipt_file.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['id','passed','modelCalls','totalTokens','toolOperations']},ensure_ascii=False),flush=True)
    return result


def summary(rows):
    return dict(tasks=len(rows),passed=sum(r['passed'] for r in rows),checks=sum(r['checks'] for r in rows),
                passedChecks=sum(r['passedChecks'] for r in rows),modelCalls=sum(r['modelCalls'] for r in rows),
                totalTokens=sum(r['totalTokens'] for r in rows),toolOperations=sum(r['toolOperations'] for r in rows))


def propose(parent,history):
    path=STUDY/('proposal-'+str(len(history)+1)+'.json')
    if path.exists():return json.loads(path.read_text())
    prompt={'parent':parent,'history':history,'allowedPolicies':POLICIES,
            'goal':'Preserve complete-task test success; reduce actor round trips, then prompt/output tokens. All repository operations count against the same four-operation allowance.',
            'instructions':'Choose the next untested workflow policy from allowedPolicies. First improve repeated test/read decisions, then remove unrelated source context. Output JSON only: {"policyName":"...","reason":"..."}. Do not include answers or code.'}
    request={'model':'deepseek-flash','messages':[{'role':'user','content':canonical(prompt)}],'max_tokens':256,'stream':False,'response_format':{'type':'json_object'}}
    req=urllib.request.Request('http://127.0.0.1:5081/v1/chat/completions',data=canonical(request).encode(),headers={'Authorization':'Bearer '+os.environ['EVODSH_GATEWAY_TOKEN'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=60) as response:body=json.load(response)
    proposal=json.loads(body['choices'][0]['message']['content']);name=proposal.get('policyName')
    if name not in POLICIES or name=='seed' or any(x.get('candidate')==name for x in history):raise ValueError('Proposer returned a previously tested or unsupported policy')
    proposal.update(usage=body.get('usage'),component='preflight-planner',evidenceTrials=[t['id'] for h in history for t in h.get('trials',[])])
    path.write_text(json.dumps(proposal,ensure_ascii=False,indent=2)+'\n');return proposal


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['smoke','evolve'],default='smoke');args=parser.parse_args()
    if args.mode=='smoke':evaluate(TASKS[0],'seed',POLICIES['seed']);return
    protocol=dict(model='deepseek-flash',runtime='DSH SDK',toolBudget=4,maxOutputTokens=512,
                  taskSplits={split:[t['id'] for t in TASKS if t['split']==split] for split in ['development','validation','test']},
                  objective='complete-task success first; fewer actor calls; then fewer total tokens',maxTokenRatio=1.5,
                  taskDigest=digest(TASKS),sourceDigest=digest({p:(ROOT/p).read_text() for p in ['scripts/run_coding_study.py','scripts/coding_actor.mjs','scripts/coding_mcp.py','src/evodsh/evaluation/coding.py','src/evodsh/evaluation/_function_worker.py','packages/workflow-context/src/index.ts']}),mutableComponent='preflight-planner')
    protocol_file=STUDY/'protocol.json'
    if protocol_file.exists() and json.loads(protocol_file.read_text())!=protocol:
        raise RuntimeError('Study implementation changed. Archive this study before starting a new experiment; cached trials cannot be mixed across protocols.')
    protocol_file.write_text(json.dumps(protocol,indent=2)+'\n')
    development=[t for t in TASKS if t['split']=='development'];validation=[t for t in TASKS if t['split']=='validation']
    parent='seed';parent_rows=[evaluate(t,parent,POLICIES[parent]) for t in development+validation]
    history=[dict(version='seed',trials=[{k:r[k] for k in ['id','passed','modelCalls','totalTokens','operations']} for r in parent_rows if r['split']=='development'])]
    rounds=[]
    for number in range(1,3):
        proposal=propose(parent,history);candidate=proposal['policyName'];candidate_rows=[evaluate(t,candidate,POLICIES[candidate]) for t in development+validation]
        p,c=summary(parent_rows),summary(candidate_rows)
        regression=any(a['passed'] and not b['passed'] for a,b in zip(parent_rows,candidate_rows))
        tokens_ok=c['totalTokens']<=p['totalTokens']*protocol['maxTokenRatio']
        improvement=c['modelCalls']<p['modelCalls'] or c['modelCalls']==p['modelCalls'] and c['totalTokens']<p['totalTokens']*.95
        accepted=not regression and c['passed']>=p['passed'] and c['passed']==c['tasks'] and tokens_ok and improvement
        record=dict(round=number,parent=parent,candidate=candidate,proposal=proposal,accepted=accepted,parentSummary=p,candidateSummary=c,
                    reason='test regression' if regression else 'context cost gate' if not tokens_ok else 'fewer model decisions at equal correctness' if accepted else 'no measured improvement')
        rounds.append(record);history.append(dict(candidate=candidate,accepted=accepted,trials=[{k:r[k] for k in ['id','passed','modelCalls','totalTokens','operations']} for r in candidate_rows if r['split']=='development']))
        if accepted:parent=candidate;parent_rows=candidate_rows
        (STUDY/'rounds.json').write_text(json.dumps(rounds,ensure_ascii=False,indent=2)+'\n');print('Round',number,record['reason'],flush=True)
    # Held-out task pairs are first opened after the workflow has been selected.
    test_rows=[]
    for task in [t for t in TASKS if t['split']=='test']:
        test_rows.append(evaluate(task,'seed',POLICIES['seed']))
        if parent!='seed':test_rows.append(evaluate(task,parent,POLICIES[parent]))
    baseline=[r for r in test_rows if r['version']=='seed'];selected=[r for r in test_rows if r['version']==parent]
    result=dict(id='service-repair',title='更少推理，完成同样的服务修复',protocol=protocol,selected=parent,rounds=rounds,
                baseline=summary(baseline),improved=summary(selected),testTrials=test_rows,
                policies=POLICIES,createdAt=utcnow(),scope='self-authored executable service-repair tasks')
    result['reportSha256']=digest(result)
    from evodsh.evaluation.study_evidence import validate_report
    validate_report(result)
    (STUDY/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'selected':parent,'baseline':result['baseline'],'improved':result['improved']},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
