"""Capability-limited execution worker for the self-authored service examples."""
import builtins
import json
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU,(2,2))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
request=json.load(sys.stdin)
names=['min','max','len','range','enumerate','zip','sorted','set','list','dict','tuple','str','int','float','abs','round','any','all','isinstance','ValueError','sum','bool']
namespace={'__builtins__':{n:getattr(builtins,n) for n in names}}
exec(compile(request['source'],'<function-patch>','exec'),namespace)
function=namespace[request['function']]
failures=[];passed=0
for args,expected in request['cases']:
    try:
        actual=function(*args)
        if actual==expected:passed+=1
        else:failures.append({'args':args,'actual':actual,'expected':expected})
    except Exception as error:failures.append({'args':args,'error':type(error).__name__})
print(json.dumps({'passed':not failures,'checks':len(request['cases']),'passedChecks':passed,'failures':failures},ensure_ascii=False))
