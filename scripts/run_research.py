#!/usr/bin/env python3
"""Memory-only credential broker for bounded real-model research runs."""
import argparse,getpass,json,os,secrets,subprocess,sys,threading
from pathlib import Path
from live_gateway import Allowance,create_server,upstream_json

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--max-usd',default='0.02')
parser.add_argument('--max-requests',type=int,default=40)
args=parser.parse_args()
key=getpass.getpass('DeepSeek API key (hidden, memory only): ')
try:
 models=upstream_json(key,'/models')['data'];available=upstream_json(key,'/user/balance').get('is_available')
except Exception:raise SystemExit('Discovery failed. No model request sent.') from None
if not available:raise SystemExit('No available model balance.')
state=ROOT/'.evodsh/coding-study'
allowance=Allowance(state/'gateway-usage.jsonl',args.max_usd,args.max_requests)
token=secrets.token_urlsafe(32);server=create_server(key,token,allowance,models)
threading.Thread(target=server.serve_forever,daemon=True).start()
env={k:v for k,v in os.environ.items() if k not in {'DEEPSEEK_API_KEY','DEEPSEEK_AUTH_TOKEN'}}
env['EVODSH_GATEWAY_TOKEN']=token
try:
 print('Budget gateway ready. Commands: smoke, evolve, status, quit.',flush=True)
 while True:
  command=input('study> ').strip()
  if command in {'quit','exit'}:break
  if command=='status':print(json.dumps({'calls':len(allowance.records),'estimatedUsd':str(allowance.charged)}),flush=True);continue
  if command not in {'smoke','evolve'}:continue
  subprocess.run([sys.executable,str(ROOT/'scripts/run_coding_study.py'),'--mode',command],cwd=ROOT,env=env,check=False)
finally:
 server.shutdown();server.server_close();print(json.dumps({'calls':len(allowance.records),'estimatedUsd':str(allowance.charged)}))
