"""Native DSH MCP tools for the service-repair domain."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from evodsh.evaluation.coding import tool
parser=argparse.ArgumentParser();parser.add_argument('--case',type=Path,required=True);args=parser.parse_args()
TOOLS=[
 dict(name='run_checks',description='Run public service checks. Read their failures before fixing code. Each use consumes one operation.',inputSchema={'type':'object','properties':{},'additionalProperties':False},annotations={'readOnlyHint':True}),
 dict(name='read_sources',description='Read source code, current content hashes, and the public contract. failure-closure selects the affected module; workspace reads all modules.',inputSchema={'type':'object','properties':{'scope':{'type':'string','enum':['workspace','failure-closure']}},'additionalProperties':False},annotations={'readOnlyHint':True}),
 dict(name='apply_fix',description='Replace the target pure function. Use its current source hash. Preserve the public contract. After applying, run checks and finish with DONE.',inputSchema={'type':'object','properties':{'source':{'type':'string'},'baseSha256':{'type':'string'}},'required':['source','baseSha256'],'additionalProperties':False},annotations={'readOnlyHint':False,'destructiveHint':False}),
]
for line in sys.stdin:
 request={}
 try:
  request=json.loads(line)
  if 'id' not in request:continue
  method=request.get('method');params=request.get('params') or {}
  if method=='initialize':result={'protocolVersion':params.get('protocolVersion','2024-11-05'),'capabilities':{'tools':{}},'serverInfo':{'name':'evodsh-service-repair','version':'1'}}
  elif method=='tools/list':result={'tools':TOOLS}
  elif method=='ping':result={}
  elif method=='tools/call':
   try:value=tool(args.case,params['name'],params.get('arguments') or {});result={'content':[{'type':'text','text':json.dumps(value,ensure_ascii=False)}],'isError':False}
   except (ValueError,KeyError) as error:result={'content':[{'type':'text','text':str(error)}],'isError':True}
  else:raise ValueError('Unsupported method')
  response={'jsonrpc':'2.0','id':request['id'],'result':result}
 except Exception:response={'jsonrpc':'2.0','id':request.get('id'),'error':{'code':-32602,'message':'Invalid coding tool request'}}
 print(json.dumps(response,ensure_ascii=False),flush=True)
