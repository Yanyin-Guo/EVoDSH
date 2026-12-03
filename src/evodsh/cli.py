from __future__ import annotations
import argparse
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from .config import load_config
from .contracts import validate
from .evolution.controller import evolve, status
from .evaluation.demo import DemoEvaluator
from .registry.releases import promote, rollback
from .store import Store
from .util import read_json, safe_id


def doctor():
    tools={}
    for name in ('python3','node','pnpm','docker','dsh'):
        executable=shutil.which(name)
        version=None
        if executable:
            try:
                r=subprocess.run([executable,'--version'],capture_output=True,text=True,timeout=10)
                version=(r.stdout or r.stderr).strip().split('\n')[0]
            except (OSError,subprocess.TimeoutExpired):
                version='unavailable'
        tools[name]={'available':bool(executable),'version':version}
    node=tools['node']['version'] or ''
    parts=re.search(r'v?(\d+)\.(\d+)\.(\d+)',node)
    v=tuple(map(int,parts.groups())) if parts else (0,0,0)
    compatible=((24,22,3)<=v<(25,0,0)) or v>=(26,13,1)
    sdk=Path('node_modules/@deepseek-ai/dsh-sdk-client/package.json')
    return {'python':platform.python_version(),'offlineDemoReady':sys.version_info>=(3,11),
            'nodeCompatibleWithPinnedDSH':compatible,'localSdkInstalled':sdk.is_file(),
            'realRuntimeReady':False,'tools':tools,
            'note':'Real runtime additionally requires pinned DSH, verified Cordis Loader, image digest and trusted model gateway; see docs/integration.md.'}


def main(argv=None):
    parser=argparse.ArgumentParser(prog='evodsh',description='EvoDSH trusted RSI control plane')
    parser.add_argument('--state-dir',type=Path,default=Path('.evodsh'))
    commands=parser.add_subparsers(dest='command',required=True)
    commands.add_parser('doctor')
    p=commands.add_parser('lab',help='Run a zero-API executable RSI laboratory experiment')
    p.add_argument('--run',default='rsi-lab-demo')
    p.add_argument('--max-evaluations',type=int,default=256)
    for cmd in ('evolve','bench'):
        p=commands.add_parser(cmd)
        p.add_argument('--config',type=Path,default=Path('configs/demo.yaml'))
        p.add_argument('--policy',type=Path,default=Path('plugins/evolvable/context-policy/policy.json'))
        if cmd=='evolve':p.add_argument('--rounds',type=int)
    for cmd in ('status','report'):
        p=commands.add_parser(cmd);p.add_argument('--run',default='demo')
        if cmd=='report':p.add_argument('--output',type=Path)
    commands.add_parser('verify')
    p=commands.add_parser('evidence');p.add_argument('--id',required=True)
    p=commands.add_parser('ingest');p.add_argument('--inbox',type=Path,required=True)
    p.add_argument('--run',required=True);p.add_argument('--task',required=True);p.add_argument('--version',required=True)
    for cmd,field in [('promote','candidate'),('rollback','version')]:
        p=commands.add_parser(cmd);p.add_argument('--'+field,required=True);p.add_argument('--approved-by',required=True)
    p=commands.add_parser('run');p.add_argument('--profile',choices=['baseline','enhanced'],default='enhanced')
    p.add_argument('--prompt-file',type=Path,required=True)
    p.add_argument('--project',type=Path,default=Path.cwd())
    p.add_argument('--patch',action='append',type=Path,default=[])
    p.add_argument('--provider',required=True);p.add_argument('--model',required=True)
    p.add_argument('--max-tokens',type=int,default=4096);p.add_argument('--timeout-ms',type=int,default=120000)
    p.add_argument('--adapter',type=Path,default=Path('dist/packages/dsh-adapter/src/cli.js'))
    args=parser.parse_args(argv)
    try:
        if args.command=='doctor':
            result=doctor()
        elif args.command=='lab':
            from .evolution.lab import run_lab
            result=run_lab(args.state_dir,args.run,max_evaluations=args.max_evaluations)
        elif args.command=='run':
            if not shutil.which('node') or not args.adapter.is_file():
                raise ValueError('install the pinned Node/DSH dependencies and run pnpm build; see docs/integration.md')
            if args.profile=='enhanced' and not args.patch:
                raise ValueError('enhanced profile requires an explicit reviewed --patch containing EvoDSH plugins')
            if args.max_tokens<=0 or args.timeout_ms<=0:
                raise ValueError('positive token and timeout limits required')
            request=dict(prompt=args.prompt_file.read_text(),profile=args.profile,project=str(args.project.resolve()),
                stateDir=str(args.state_dir.resolve()),provider=args.provider,model=args.model,
                patches=[str(p.resolve()) for p in args.patch],maxTokens=args.max_tokens,timeoutMs=args.timeout_ms)
            child=subprocess.run(['node',str(args.adapter.resolve())],input=json.dumps(request),text=True,check=True)
            return child.returncode
        else:
            with Store(args.state_dir) as store:
                if args.command in {'evolve','bench'}:
                    config=load_config(args.config)
                    if args.command=='evolve' and args.rounds is not None:
                        if not 1<=args.rounds<=100:raise ValueError('--rounds must be in [1,100]')
                        config['rounds']=args.rounds
                    baseline=validate('policy',read_json(args.policy))
                    if args.command=='evolve':
                        result=evolve(store,config,baseline)
                    else:
                        from .evolution.controller import source_fingerprint
                        config={**config,'run_id':config['run_id']+'-baseline'}
                        with store.writer():
                            store.init_run(config,baseline,source_fingerprint(baseline))
                            version=store.run_row(config['run_id'])['parent']
                            DemoEvaluator().evaluate(store,config['run_id'],version,config['model'])
                            if store.run_row(config['run_id'])['status']!='completed':
                                with store.db:
                                    store.db.execute("UPDATE runs SET status='completed' WHERE id=?",(config['run_id'],))
                                    store.audit('baseline.completed',{'run':config['run_id']})
                        result=status(store,config['run_id'])
                elif args.command in {'status','report'}:
                    safe_id(args.run);result=status(store,args.run)
                    if args.command=='report':
                        row=store.run_row(args.run)
                        result['experiment']=json.loads(row['config'])
                        result['sourceFingerprint']=row['fingerprint']
                        result['candidateDetails']=[{'manifest':json.loads(r['manifest']),'policy':json.loads(r['policy'])}
                            for r in store.db.execute('SELECT manifest,policy FROM versions WHERE run_id=? ORDER BY round,id',(args.run,))]
                        result['trials']=store.reports(args.run)
                        result['integrity']=store.verify()
                        if args.output:
                            args.output.parent.mkdir(parents=True,exist_ok=True)
                            args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
                elif args.command=='verify':result=store.verify()
                elif args.command=='evidence':
                    row=store.db.execute('SELECT record FROM evidence WHERE id=?',(args.id,)).fetchone()
                    if row is None:raise ValueError('unknown evidence ID')
                    record=json.loads(row[0])
                    result={'record':record,'payload':json.loads(store.artifact(record['artifactSha256']))}
                elif args.command=='ingest':
                    from .ingest import ingest
                    with store.writer():
                        count=ingest(store,args.inbox,run=args.run,task=args.task,version=args.version)
                    result={'importedRecords':count,'trust':'runtime observations only; independent scoring required'}
                elif args.command=='promote':
                    promote(store,args.candidate,args.approved_by);result={'promoted':args.candidate}
                elif args.command=='rollback':
                    rollback(store,args.version,args.approved_by);result={'rollback':args.version}
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0
    except (ValueError,RuntimeError,OSError,subprocess.CalledProcessError) as exc:
        print(f'evodsh: {exc}',file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
