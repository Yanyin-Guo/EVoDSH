"""Run with PYTHONPATH=<pinned rrsi checkout>:src for the real Domain contract."""
from pathlib import Path
from types import SimpleNamespace
import pytest


def test_real_rrsi_domain_contract(tmp_path):
    module=pytest.importorskip('rrsi.domain',reason='optional: fetch the pinned RRSI source to verify the upstream Domain contract')
    from evodsh.evolution.rrsi_adapter import make_domain
    class Backend:
        def run(self,*args):self.run_args=args
        def score(self,*args):return ({'t':SimpleNamespace(mean=1.0,missing=0)}, {})
        def load_trial(self,*args):return {'events':[]}
        def smoke(self,*args):return True,{}
    backend=Backend();domain=make_domain(backend,['t'],tmp_path)
    assert isinstance(domain,module.Domain)
    assert domain.evolve_ids()==['t'] and domain.heldout_ids()==[]
    domain.run(tmp_path,tmp_path,'job',['t'],1)
    assert backend.run_args[2:] == ('job',['t'],1,'')
    assert domain.score(tmp_path,'job',['t'],1)[0]['t'].mean==1.0
    assert domain.smoke(tmp_path,tmp_path,'job',['t'])==(True,{})
    assert domain.load_trial(tmp_path,'job','t',0)=={'events':[]}
    with pytest.raises(ValueError,match='non-development'):
        domain.run(tmp_path,tmp_path,'job',['heldout-secret'],1)
    assert domain.guards(None,SimpleNamespace(missing=1,C=None))
