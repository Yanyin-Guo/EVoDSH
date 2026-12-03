"""RRSI Domain protocol bridge, verified against the commit in upstream.lock.yaml.

No optimizer implementation is copied here. Inject a trusted independent backend;
RRSI continues to own proposing, criticism, history and selection.
"""
from __future__ import annotations
from pathlib import Path
from typing import Protocol


class EvaluationBackend(Protocol):
    def run(self, root: Path,runs_dir: Path,job: str,ids: list[str],k: int,log_prefix: str='') -> None: ...
    def score(self,runs_dir: Path,job: str,ids: list[str],k: int) -> tuple[dict,dict]: ...
    def load_trial(self,runs_dir: Path,job: str,task_id: str,trial: int): ...
    def smoke(self,root: Path,runs_dir: Path,job: str,ids: list[str]) -> tuple[bool,dict]: ...


def make_domain(backend: EvaluationBackend,development_ids: list[str],root: Path):
    """Return a real rrsi.domain.Domain subclass; optional dependency required.

    Intentionally accepts NO heldout IDs: heldout scoring belongs to a different
    controller. Backend must apply admission, budgets and immutable receipts.
    """
    try:
        from rrsi.domain import Domain
    except ImportError as exc:
        raise RuntimeError('install RRSI from the pinned checkout before selecting this adapter') from exc
    if not development_ids or len(set(development_ids))!=len(development_ids):
        raise ValueError('development task IDs must be nonempty and unique')

    class EvoDSHDomain(Domain):
        name='evodsh'
        harness_path='harness'
        source_exts={'.ts','.js','.json','.md'}
        # Additional patterns/texts must be preregistered for an actual experiment.
        critic_patterns=[]
        component_signals=[]
        briefs={}

        def evolve_ids(self): return list(development_ids)
        def heldout_ids(self): return []
        def smoke_ids(self,incumbent_per_task=None): return list(development_ids[:2])
        def _check_ids(self,ids):
            if not set(ids)<=set(development_ids):
                raise ValueError('optimizer attempted to access non-development tasks')
        def run(self,root,runs_dir,job,ids,k,log_prefix=''):
            self._check_ids(ids)
            return backend.run(root,runs_dir,job,ids,k,log_prefix)
        def score(self,runs_dir,job,ids,k):
            self._check_ids(ids)
            return backend.score(runs_dir,job,ids,k)
        def load_trial(self,runs_dir,job,task_id,trial):
            self._check_ids([task_id])
            return backend.load_trial(runs_dir,job,task_id,trial)
        def render_trace(self,rec,detail=False):
            import json
            return json.dumps(rec,ensure_ascii=False,sort_keys=True)
        def task_row(self,task_id,rec,tr):
            return f'{task_id}: mean={tr.mean:.4f}, missing={tr.missing}'
        def smoke(self,root,runs_dir,job,ids):
            self._check_ids(ids)
            return backend.smoke(root,runs_dir,job,ids)
        def guards(self,incumbent,candidate):
            violations=[]
            if candidate.missing:
                violations.append('missing trials or infrastructure failure')
            if candidate.C is None:
                violations.append('missing trusted token usage')
            return violations
    domain=EvoDSHDomain();domain.root=root.resolve()
    return domain
