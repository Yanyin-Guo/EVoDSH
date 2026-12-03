from pathlib import Path
import json

import pytest

from evodsh.evaluation.coding import TASKS,POLICIES,grade,prepare_case,preflight,tool,text_sha,validate_patch

SOLUTIONS={
 'route-join':"def join_route(prefix, path):\n    return prefix.rstrip('/') + '/' + path.lstrip('/')\n",
 'ttl-zero':"def expires_at(now, ttl):\n    return None if ttl is None else now + max(0, ttl)\n",
 'page-boundary':"def next_offset(offset, limit, total):\n    return offset + limit if limit > 0 and offset + limit < total else None\n",
 'ordered-tags':"def unique_tags(tags):\n    return list(dict.fromkeys(tag.strip() for tag in tags if tag.strip()))\n",
 'backoff-cap':"def retry_delay(attempt, base, cap):\n    return min(cap, base * 2 ** max(0, attempt))\n",
}


def test_service_repairs_are_executed_and_full_tests_are_separate():
    for task in TASKS:
        assert not grade(task['broken'],task)['passed']
        result=grade(SOLUTIONS[task['id']],task,final=True)
        assert result['passed'] and result['checks']==len(task['public'])+len(task['final'])


def test_preflight_counts_the_same_tools_and_restricts_context_to_failure_module(tmp_path):
    task=TASKS[0]
    prepare_case(tmp_path,task)
    packed=json.loads(preflight(tmp_path,POLICIES['focused']))
    assert len(packed['context']['files'])==1
    assert packed['context']['files'][0]['path'].endswith('join_route.py')
    state=json.loads((tmp_path/'case.json').read_text())
    assert len(state['ops'])==2 and all(o['origin']=='workflow' for o in state['ops'])
    tool(tmp_path,'apply_fix',{'source':SOLUTIONS[task['id']],'baseSha256':text_sha(task['broken'])})
    assert tool(tmp_path,'run_checks',{})['passed']
    assert 'allowance' in tool(tmp_path,'run_checks',{})['error']


def test_patch_interface_rejects_imports_introspection_and_stale_source(tmp_path):
    task=TASKS[0];prepare_case(tmp_path,task)
    for source in ["import os\ndef join_route(a,b): return a\n", "def join_route(a,b):\n    return a.__class__\n", "def join_route(a,b):\n    return open('/etc/passwd').read()\n"]:
        with pytest.raises(ValueError):validate_patch(source,task['function'])
    with pytest.raises(ValueError,match='Source changed'):
        tool(tmp_path,'apply_fix',{'source':SOLUTIONS[task['id']],'baseSha256':'wrong'})
