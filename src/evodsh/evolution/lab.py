"""Executable, zero-API laboratory for evidence-guided harness iteration.

The solver and grader are frozen Python programs. Policies change retrieval,
verification and context retention, never the grader. These controlled fixtures
demonstrate engineering mechanisms, NOT an LLM benchmark or the RRSI algorithm.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, replace
import fcntl
import json
from pathlib import Path
import random
import statistics

from ..contracts import validate
from ..util import canonical, digest, safe_id, utcnow

BASE = dict(schemaVersion=1, retrieveEvidence=False, requireVerification=False,
            maxToolRetries=1, contextBudget=768)
MODULES = {'retrieveEvidence': 'evidence-retrieval', 'requireVerification': 'evidence-verifier',
           'contextBudget': 'context-window'}


@dataclass(frozen=True)
class Document:
    identity: str
    project: str
    topic: str
    value: str
    checksum: str

    def payload(self):
        return dict(identity=self.identity, project=self.project, topic=self.topic, value=self.value)

    def verified(self):
        return digest(self.payload()) == self.checksum


@dataclass(frozen=True)
class Task:
    identity: str
    split: str
    project: str
    topic: str
    initial: tuple[Document, ...]
    corpus: tuple[Document, ...]
    expected: str  # trusted grader only: never passed to proposal or serialized in report


def dataset(seed=42):
    """Disjoint projects/questions/documents across evolve/validation/anchor/test."""
    splits = {}
    for split, count in [('evolve', 4), ('validation', 3), ('anchor', 1), ('test', 4)]:
        tasks = []
        kinds = ['direct'] if split == 'anchor' else ['direct', 'retrieval', 'verification', 'joint']
        for kind in kinds:
            for n in range(count if split != 'anchor' else 4):
                ident = f'{split}-{kind}-{n}'
                project = f'project-{split}-{seed}-{n}'
                topic = f'{kind}-retry-limit'
                value = f'limit-{digest([seed, ident])[:12]}'
                body = dict(identity=ident+'-source', project=project, topic=topic, value=value)
                correct = Document(**body, checksum=digest(body))
                # Tampering preserves the recorded checksum; real hash validation rejects it.
                forged = replace(correct, identity=ident+'-stale', value='outdated-'+value)
                foreign_body = dict(identity=ident+'-foreign', project='other-project', topic=topic, value='foreign-value')
                foreign = Document(**foreign_body, checksum=digest(foreign_body))
                initial = {'direct': (correct,), 'retrieval': (),
                           'verification': (forged, correct), 'joint': (forged,)}[kind]
                tasks.append(Task(ident, split, project, topic, initial, (foreign, correct), value))
        splits[split] = tasks
    ids = [t.identity for tasks in splits.values() for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError('Task leakage between splits')
    return splits


def execute(task: Task, policy: dict):
    """Actual retrieval, byte-budget retention and SHA checks; no canned score."""
    validate('policy', policy)
    docs = list(task.initial)
    if policy['retrieveEvidence']:
        docs += [d for d in task.corpus if d.project == task.project and d.topic == task.topic]
    retained, used, seen = [], 0, set()
    for document in docs:
        if document.identity in seen:
            continue
        seen.add(document.identity)
        size = len(canonical({**document.payload(), 'sha256': document.checksum}).encode())
        if used+size > policy['contextBudget']:
            continue
        retained.append(document)
        used += size
    eligible = [d for d in retained if d.project == task.project and d.topic == task.topic
                and (not policy['requireVerification'] or d.verified())]
    chosen = eligible[0] if eligible else None
    return dict(answer=chosen.value if chosen else None, sourceId=chosen.identity if chosen else None,
                sourceVerified=chosen.verified() if chosen else None, contextBytes=used,
                retainedDocuments=len(retained), sourceSha256=chosen.checksum if chosen else None)


def paired(parent, candidate, *, seed):
    if [r['taskId'] for r in parent] != [r['taskId'] for r in candidate]:
        raise ValueError('Paired evaluation requires identical ordered tasks')
    delta = [b['score']-a['score'] for a, b in zip(parent, candidate)]
    rng = random.Random(seed)
    samples = sorted(statistics.mean(rng.choices(delta, k=len(delta))) for _ in range(2000))
    return dict(gain=statistics.mean(delta), ci95=[samples[49], samples[1949]], pairs=len(delta))


class EvaluationBudget:
    def __init__(self, limit, final_reserve=16):
        if not 32 <= limit <= 1024:
            raise ValueError('Evaluation budget must be in [32,1024]')
        self.limit, self.used, self.final_reserve = limit, 0, final_reserve

    def reserve(self, count, *, final=False):
        if self.used+count+(0 if final else self.final_reserve) > self.limit:
            raise RuntimeError('evaluation budget exhausted; final-test allowance preserved')
        self.used += count


def run_lab(state: Path, run_id: str, *, seed=42, max_evaluations=256):
    safe_id(run_id)
    root = state.resolve()/'rsi-lab'
    root.mkdir(parents=True, exist_ok=True)
    directory = root/run_id
    source_hash = digest(Path(__file__).read_text())
    with (root/'.writer.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('A local RSI experiment is already running') from None
        if (directory/'report.json').exists():
            prior = load_lab(state, run_id)
            if prior['protocol']['sourceDigest'] != source_hash or prior['protocol']['seed'] != seed or prior['protocol']['maxEvaluations'] != max_evaluations:
                raise ValueError('Immutable run protocol changed; choose a new run ID')
            return prior
        data = dataset(seed)
        budget = EvaluationBudget(max_evaluations)
        trials, evaluations, rounds, suppressed, events = [], [], [], [], []
        policies = {'seed': deepcopy(BASE)}
        rejected_edits, seen_policies = {}, {digest(BASE)}
        protocol = dict(backend='executable-local-fixture', solver='frozen-evidence-selector-v1',
                        sourceDigest=source_hash, seed=seed, maxEvaluations=max_evaluations,
                        splits={k: len(v) for k, v in data.items()},
                        corpusDigest=digest([[t.identity, t.project, t.topic, t.expected,
                                             [d.payload() for d in t.corpus]] for ts in data.values() for t in ts]),
                        price='zero API calls; bytes and task executions are not tokens',
                        holdoutRule='test is evaluated once, after candidate selection and attribution',
                        finalTestAllowance=len(data['test']),
                        mutableFields=list(MODULES), trustedCoreMutable=False)

        def evaluate(version, split, purpose):
            tasks = data[split]
            budget.reserve(len(tasks), final=purpose=='sealed-final-test')
            rows = []
            for task in tasks:
                observed = execute(task, policies[version])
                success = observed['answer'] == task.expected
                signature = None if success else ('unverified_evidence' if observed['sourceVerified'] is False else 'missing_context')
                row = dict(id=f'trial-{len(trials)+1:04d}', taskId=task.identity, split=split,
                           version=version, purpose=purpose, score=int(success), passed=success,
                           failure=signature, observation=observed, policyDigest=digest(policies[version]),
                           previous=trials[-1]['sha256'] if trials else protocol['sourceDigest'])
                row['sha256'] = digest(row)
                trials.append(row)
                rows.append(row)
            evaluations.append(dict(version=version, split=split, purpose=purpose,
                                    score=statistics.mean(r['score'] for r in rows),
                                    cases=len(rows), meanContextBytes=statistics.mean(r['observation']['contextBytes'] for r in rows),
                                    trialIds=[r['id'] for r in rows]))
            events.append(dict(phase='evaluate', split=split, version=version, purpose=purpose))
            return rows

        parent, status, reason = 'seed', 'completed', 'no untested supported hypothesis'
        current = {}
        attribution, holdout = None, None
        try:
            current = {split: evaluate(parent, split, 'baseline') for split in ('evolve', 'validation', 'anchor')}
            for number in range(1, 4):
                failures = Counter(r['failure'] for r in current['evolve'] if r['failure'])
                ranked = [k for k, _ in failures.most_common()]
                field = next(({'missing_context': 'retrieveEvidence', 'unverified_evidence': 'requireVerification'}[k]
                              for k in ranked if not policies[parent][{'missing_context': 'retrieveEvidence', 'unverified_evidence': 'requireVerification'}[k]]), None)
                if field is None:
                    break
                candidates, winner, winning_eval = [], None, None
                proposals = [(field, True), ('contextBudget', 128)]
                for key, value in proposals:
                    policy = {**policies[parent], key: value}
                    edit = canonical([key, policies[parent][key], value])
                    if digest(policy) in seen_policies or edit in rejected_edits:
                        suppressed.append(dict(round=number, field=key, value=value,
                                               reason='previously rejected edit' if edit in rejected_edits else 'already evaluated policy',
                                               sourceCandidate=rejected_edits.get(edit)))
                        continue
                    changed = [k for k in BASE if policy[k] != policies[parent][k]]
                    if changed != [key] or key not in MODULES:
                        raise ValueError('Only one declared policy module may change')
                    validate('policy', policy)
                    ident = 'variant-'+digest([run_id, number, policy])[:12]
                    policies[ident] = policy
                    seen_policies.add(digest(policy))
                    candidate_eval = {split: evaluate(ident, split, 'candidate') for split in ('evolve', 'validation', 'anchor')}
                    signature = {'retrieveEvidence': 'missing_context', 'requireVerification': 'unverified_evidence'}.get(key)
                    evidence = ([r['id'] for r in current['evolve'] if r['failure'] == signature][:4]
                                if signature else [r['id'] for r in current['anchor']][:4])
                    stats = paired(current['evolve'], candidate_eval['evolve'], seed=seed)
                    anchor_regressions = [b['taskId'] for a, b in zip(current['anchor'], candidate_eval['anchor']) if a['passed'] and not b['passed']]
                    validation_regressions = [b['taskId'] for a, b in zip(current['validation'], candidate_eval['validation']) if a['passed'] and not b['passed']]
                    validation_gain = statistics.mean(r['score'] for r in candidate_eval['validation'])-statistics.mean(r['score'] for r in current['validation'])
                    verdict = ('anchor regression' if anchor_regressions else 'validation regression' if validation_regressions
                               else 'gain within noise floor' if stats['ci95'][0] <= .01 or validation_gain <= 0
                               else 'paired gain and independent validation')
                    accepted = verdict == 'paired gain and independent validation'
                    entry = dict(id=ident, parent=parent, module=MODULES[key], field=key,
                                 hypothesis={'retrieveEvidence': 'Retrieve matching project evidence to repair missing context',
                                             'requireVerification': 'Check source hashes before using evidence',
                                             'contextBudget': 'Probe whether a smaller context budget preserves anchor behavior'}[key],
                                 before=policies[parent][key], after=value, state='accepted' if accepted else 'rejected',
                                 reason=verdict, evidenceTrialIds=evidence, validationGain=validation_gain,
                                 anchorRegressions=anchor_regressions, validationRegressions=validation_regressions,
                                 **stats)
                    candidates.append(entry)
                    if accepted and (winner is None or stats['gain'] > winner['gain']):
                        winner, winning_eval = entry, candidate_eval
                    if not accepted:
                        rejected_edits[edit] = ident
                rounds.append(dict(number=number, parent=parent, failures=dict(failures), candidates=candidates,
                                   selected=winner['id'] if winner else None))
                events.append(dict(phase='select', round=number, selected=winner['id'] if winner else None))
                if winner is None:
                    reason = 'no candidate passed the gates'
                    break
                for entry in candidates:
                    if entry['state'] == 'accepted' and entry['id'] != winner['id']:
                        entry['state'] = 'not-selected'
                parent, current = winner['id'], winning_eval
            # Controlled factorial intervention on evolve cases; no test labels.
            ablations = []
            for retrieval, verification in [(False, False), (True, False), (False, True), (True, True)]:
                ident = f'ablation-{int(retrieval)}{int(verification)}'
                policies[ident] = {**BASE, 'retrieveEvidence': retrieval, 'requireVerification': verification}
                rows = evaluate(ident, 'evolve', 'controlled-ablation')
                ablations.append(dict(id=ident, retrieveEvidence=retrieval, requireVerification=verification,
                                      score=statistics.mean(r['score'] for r in rows), trialIds=[r['id'] for r in rows]))
            base, a, b, joint = [r['score'] for r in ablations]
            attribution = dict(cells=ablations, retrievalDelta=a-base, verificationDelta=b-base,
                               interaction=joint-a-b+base,
                               scope='Local fixture module interaction measurements')
        except RuntimeError as exc:
            status, reason = 'budget_exhausted', str(exc)
        # Search/ablation can stop early; a reserved final test still evaluates
        # the incumbent once, never an unselected partially evaluated variant.
        events.append(dict(phase='search-frozen', version=parent))
        rows = evaluate(parent, 'test', 'sealed-final-test')
        holdout = dict(version=parent, score=statistics.mean(r['score'] for r in rows),
                       cases=len(rows), usedForSelection=False)
        report = dict(schemaVersion=1, id=run_id, createdAt=utcnow(), status=status,
                      backend=protocol['backend'], protocol=protocol, rounds=rounds, policies=policies,
                      selected=parent, stopReason=reason, evaluations=evaluations, trials=trials,
                      attribution=attribution, holdout=holdout, suppressed=suppressed, events=events,
                      budget=dict(limit=budget.limit, used=budget.used, reservedForFinalTest=budget.final_reserve, apiCalls=0),
                      release=dict(allowed=False, reason='Local fixture validation cannot authorize production promotion'),
                      claim='Executable local workflow evaluation.')
        report['reportSha256'] = digest(report)
        directory.mkdir(mode=0o700, exist_ok=True)
        temporary = directory/'report.json.tmp'
        temporary.write_text(canonical(report)+'\n')
        temporary.replace(directory/'report.json')
        return report


def load_lab(state: Path, run_id: str):
    safe_id(run_id)
    report = json.loads((state.resolve()/'rsi-lab'/run_id/'report.json').read_text())
    expected = report.pop('reportSha256')
    if digest(report) != expected:
        raise ValueError('RSI report content hash mismatch')
    previous = report['protocol']['sourceDigest']
    for trial in report['trials']:
        body = {k: v for k, v in trial.items() if k != 'sha256'}
        if trial['previous'] != previous or digest(body) != trial['sha256']:
            raise ValueError('RSI trial hash chain mismatch')
        previous = trial['sha256']
    report['reportSha256'] = expected
    return report


def list_labs(state: Path):
    root = state.resolve()/'rsi-lab'
    runs = []
    for path in sorted(root.glob('*/report.json'), key=lambda p: p.stat().st_mtime, reverse=True)[:30]:
        report = load_lab(state, path.parent.name)
        runs.append({k: report[k] for k in ('id', 'createdAt', 'status', 'selected', 'backend')})
    return runs
