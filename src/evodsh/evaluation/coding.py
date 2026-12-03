"""Small executable service-repair domain with separate public and final checks.

The actor edits one pure function through a capability-limited interface. The
same tools and four-operation allowance are used for every workflow policy.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from ..util import canonical, digest


TASKS = [
 dict(id='route-join', split='development', title='修复路由拼接', function='join_route',
      signature='join_route(prefix, path)', contract='Join the two route parts with exactly one slash at the boundary. Preserve other characters. Empty sides still produce one leading slash.',
      broken="def join_route(prefix, path):\n    return prefix + '/' + path\n",
      public=[(['api/', '/users'],'api/users'), (['', 'users'],'/users')],
      final=[(['/v1///','///items'],'/v1/items'), (['',''],'/'), (['/中文/', '/列表'],'/中文/列表')]),
 dict(id='ttl-zero', split='development', title='修复零值过期策略', function='expires_at',
      signature='expires_at(now, ttl)', contract='Return None only when ttl is None. Otherwise return now plus max(0, ttl). A zero TTL expires immediately.',
      broken="def expires_at(now, ttl):\n    if not ttl:\n        return None\n    return now + ttl\n",
      public=[([100,0],100),([100,None],None)],
      final=[([42,-5],42),([5,2],7),([0,0],0)]),
 dict(id='page-boundary', split='validation', title='修复分页结束条件', function='next_offset',
      signature='next_offset(offset, limit, total)', contract='For positive limit, return offset+limit only if it is strictly less than total; otherwise return None. A nonpositive limit returns None.',
      broken="def next_offset(offset, limit, total):\n    if offset + limit <= total:\n        return offset + limit\n    return None\n",
      public=[([0,10,10],None),([0,5,12],5)],
      final=[([5,0,20],None),([5,-1,20],None),([10,5,14],None)]),
 dict(id='ordered-tags', split='test', title='修复标签去重顺序', function='unique_tags',
      signature='unique_tags(tags)', contract='Strip whitespace, drop empty strings, and keep only the first occurrence of each case-sensitive tag in original order.',
      broken="def unique_tags(tags):\n    return sorted(set(tags))\n",
      public=[([['b','a','b']],['b','a']),([[' a ','','a']],['a'])],
      final=[([[' x','x ','Y','y']],['x','Y','y']),([[]],[]),([['中文','中文',' a']],['中文','a'])]),
 dict(id='backoff-cap', split='test', title='修复重试退避上限', function='retry_delay',
      signature='retry_delay(attempt, base, cap)', contract='Return min(cap, base * 2**max(0, attempt)). Attempt zero uses base; negative attempts are clamped to zero.',
      broken="def retry_delay(attempt, base, cap):\n    return base * (2 ** attempt)\n",
      public=[([4,2,10],10),([0,2,10],2)],
      final=[([-2,3,20],3),([20,1,8],8),([2,0,10],0)]),
]
POLICIES = {
 'seed':dict(preflight=False,contextScope='workspace'),
 'preflight':dict(preflight=True,contextScope='workspace'),
 'focused':dict(preflight=True,contextScope='failure-closure'),
}


def text_sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def validate_patch(source, function):
    if not isinstance(source,str) or len(source)>6000:
        raise ValueError('Function patch exceeds the size limit')
    tree=ast.parse(source)
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef) or tree.body[0].name!=function:
        raise ValueError('Submit exactly the target function')
    allowed_calls={'min','max','len','range','enumerate','zip','sorted','set','list','dict','tuple','str','int','float','abs','round','any','all','isinstance','ValueError','sum','bool'}
    allowed_methods={'strip','lstrip','rstrip','split','join','lower','casefold','get','append','extend','items','keys','values','sort','add','fromkeys','replace','isalnum','index','count','upper'}
    forbidden=(ast.Import,ast.ImportFrom,ast.ClassDef,ast.With,ast.AsyncWith,ast.Global,ast.Nonlocal,ast.Lambda,ast.AsyncFunctionDef,ast.Delete)
    for node in ast.walk(tree):
        if isinstance(node,forbidden) or isinstance(node,ast.Name) and node.id.startswith('_'):
            raise ValueError('Patch must be a pure function')
        if isinstance(node,ast.Attribute) and node.attr not in allowed_methods:
            raise ValueError('Unsupported attribute access')
        if isinstance(node,ast.Call):
            if isinstance(node.func,ast.Name) and node.func.id not in allowed_calls:
                raise ValueError('Unsupported call')
            if not isinstance(node.func,(ast.Name,ast.Attribute)):
                raise ValueError('Unsupported call target')
    if tree.body[0].decorator_list:
        raise ValueError('Decorators are not allowed')


def grade(source, task, *, final=False):
    validate_patch(source,task['function'])
    cases=task['public']+(task['final'] if final else [])
    worker=Path(__file__).with_name('_function_worker.py')
    request=dict(source=source,function=task['function'],cases=cases)
    try:
        result=subprocess.run([sys.executable,str(worker)],input=canonical(request),capture_output=True,text=True,timeout=3)
        if result.returncode:return dict(passed=False,checks=len(cases),passedChecks=0,failures=['execution error'])
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return dict(passed=False,checks=len(cases),passedChecks=0,failures=['execution timeout'])


def prepare_case(root:Path,task:dict):
    root.mkdir(parents=True,exist_ok=True)
    sources={f"service/{task['function']}.py":task['broken']}
    # Ordinary, unrelated modules make workspace vs failure-closure measurable.
    for name,doc in [('logging','Structured event formatting and redaction.'),('health','Health probes for service readiness.'),('metrics','Request counters and latency aggregation.'),('cache','Bounded in-memory cache maintenance.')]:
        sources[f'service/{name}.py']=f'"""{doc}\nKeep this independent utility unchanged during feature repairs.\n"""\ndef describe_{name}():\n    return {doc!r}\n'
    state=dict(task=task,taskId=task['id'],function=task['function'],contract=task['contract'],title=task['title'],sources=sources,
               target=f"service/{task['function']}.py",ops=[],maxOperations=4,patches=0)
    save_case(root,state)
    return state


def save_case(root,state):
    path=root/'case.json';tmp=root/'case.json.tmp';tmp.write_text(canonical(state)+'\n');tmp.replace(path)


def tool(root:Path,name:str,args:dict,*,origin='actor'):
    state=json.loads((root/'case.json').read_text());task=state.get('task') or next(t for t in TASKS if t['id']==state['taskId'])
    if len(state['ops'])>=state['maxOperations']:
        return {'error':'Tool allowance reached. Finish the task without more tool calls.'}
    op=dict(index=len(state['ops'])+1,name=name,origin=origin)
    if name=='run_checks':
        result=grade(state['sources'][state['target']],task)
        result.update(failingModule=state['target'] if not result['passed'] else None)
    elif name=='read_sources':
        scope=args.get('scope','failure-closure')
        if scope not in {'workspace','failure-closure'}:raise ValueError('Invalid context scope')
        paths=list(state['sources']) if scope=='workspace' else [state['target']]
        result={'files':[dict(path=p,source=state['sources'][p],sha256=text_sha(state['sources'][p])) for p in paths],
                'contract':state['contract'],'target':state['target']}
    elif name=='apply_fix':
        if set(args)!={'source','baseSha256'}:raise ValueError('source and baseSha256 required')
        if args['baseSha256']!=text_sha(state['sources'][state['target']]):raise ValueError('Source changed; re-read before applying')
        validate_patch(args['source'],state['function'])
        state['sources'][state['target']]=args['source'];state['patches']+=1
        result={'applied':True,'path':state['target'],'next':'Run checks and then finish with DONE.'}
    else:raise ValueError('Unknown repository tool')
    op['resultSha256']=digest(result);op['result']=result;state['ops'].append(op);save_case(root,state)
    return result


def preflight(root:Path,policy:dict):
    if not policy['preflight']:return ''
    checks=tool(root,'run_checks',{},origin='workflow')
    context=tool(root,'read_sources',{'scope':policy['contextScope']},origin='workflow')
    return canonical({'workflow':'test-then-read','checks':checks,'context':context})
