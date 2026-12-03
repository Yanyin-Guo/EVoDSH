from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from evodsh.evolution.lab import BASE, dataset, execute, load_lab, run_lab
from evodsh.util import digest


def test_executor_retrieves_and_verifies_real_documents_without_reading_grader_label():
    tasks = dataset()['evolve']
    retrieve = next(t for t in tasks if '-retrieval-' in t.identity)
    joint = next(t for t in tasks if '-joint-' in t.identity)
    assert execute(retrieve, BASE)['answer'] is None
    assert execute(retrieve, {**BASE, 'retrieveEvidence': True})['answer'] == retrieve.expected
    assert execute(joint, {**BASE, 'retrieveEvidence': True})['sourceVerified'] is False
    assert execute(joint, {**BASE, 'requireVerification': True})['answer'] is None
    both = {**BASE, 'retrieveEvidence': True, 'requireVerification': True}
    answer = execute(joint, both)
    assert answer['answer'] == joint.expected and answer['sourceVerified']
    assert execute(replace(joint, expected='changed-grader-label'), both) == answer
    assert execute(joint, {**both, 'contextBudget': 128})['answer'] is None
    assert answer['sourceId'].endswith('-source') and 'foreign' not in answer['sourceId']


def test_splits_have_no_shared_task_project_or_document():
    splits = dataset()
    for a in splits:
        for b in splits:
            if a == b:
                continue
            for values in [lambda t: t.identity, lambda t: t.project]:
                assert not {values(t) for t in splits[a]} & {values(t) for t in splits[b]}
            assert not {d.identity for t in splits[a] for d in t.corpus} & {d.identity for t in splits[b] for d in t.corpus}


def test_recursion_anchor_rejection_history_and_measured_ablation(tmp_path):
    report = run_lab(tmp_path, 'study')
    assert report['status'] == 'completed'
    assert len(report['rounds']) == 2
    assert report['rounds'][1]['parent'] == report['rounds'][0]['selected']
    for round_ in report['rounds']:
        for c in round_['candidates']:
            before, after = report['policies'][c['parent']], report['policies'][c['id']]
            assert [k for k in BASE if before[k] != after[k]] == [c['field']]
    rejected = next(c for r in report['rounds'] for c in r['candidates'] if c['state'] == 'rejected')
    assert rejected['reason'] == 'anchor regression' and rejected['anchorRegressions']
    assert report['suppressed'][0]['sourceCandidate'] == rejected['id']
    cells = report['attribution']['cells']
    assert [r['score'] for r in cells] == [.25, .5, .5, 1]
    assert report['attribution']['interaction'] == .25
    assert report['budget']['used'] == len(report['trials']) <= report['budget']['limit']
    assert report['budget']['apiCalls'] == 0 and not report['release']['allowed']
    assert report['protocol']['trustedCoreMutable'] is False


def test_test_split_runs_once_after_search_is_frozen(tmp_path):
    report = run_lab(tmp_path, 'sealed')
    test_events = [e for e in report['events'] if e.get('split') == 'test']
    assert len(test_events) == 1 and report['events'][-1] == test_events[0]
    assert report['events'][-2]['phase'] == 'search-frozen'
    assert report['holdout']['usedForSelection'] is False
    assert not any('expected' in t for t in report['trials'])


def test_budget_exhaustion_stops_before_unfunded_cases_and_does_not_publish(tmp_path):
    report = run_lab(tmp_path, 'small', max_evaluations=64)
    assert report['status'] == 'budget_exhausted'
    assert len(report['trials']) == report['budget']['used'] == 64
    assert report['holdout']['version'] == 'seed' and report['attribution'] is None
    assert report['holdout']['cases'] == report['budget']['reservedForFinalTest'] == 16
    assert report['selected'] == 'seed' and report['release']['allowed'] is False


def test_immutable_protocol_and_both_levels_of_hash_verification(tmp_path):
    report = run_lab(tmp_path, 'hashes')
    assert load_lab(tmp_path, 'hashes') == report
    assert run_lab(tmp_path, 'hashes')['reportSha256'] == report['reportSha256']
    with pytest.raises(ValueError, match='protocol changed'):
        run_lab(tmp_path, 'hashes', seed=9)
    path = tmp_path/'rsi-lab/hashes/report.json'
    corrupted = deepcopy(report)
    corrupted['trials'][0]['observation']['answer'] = 'modified'
    path.write_text(json.dumps(corrupted))
    with pytest.raises(ValueError, match='content hash'):
        load_lab(tmp_path, 'hashes')
    corrupted.pop('reportSha256')
    corrupted['reportSha256'] = digest(corrupted)
    path.write_text(json.dumps(corrupted))
    with pytest.raises(ValueError, match='trial hash chain'):
        load_lab(tmp_path, 'hashes')
    with pytest.raises(ValueError, match='invalid identifier'):
        load_lab(tmp_path, '../hashes')
