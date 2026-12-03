import importlib.util
from pathlib import Path
import sys
import pytest
from evodsh.evolution.controller import evolve

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from dashboard_data import Console


def test_native_data_reader_uses_original_trials_and_verifies_artifacts(store,config,policy):
    evolve(store,config,policy)
    reader=Console(store.root)
    assert reader.runs()[0]['trials']==112
    snapshot=reader.detail('demo')
    assert len(snapshot['candidates'])==6 and len(snapshot['trials'])==112
    assert len(snapshot['evidence'])==112 and snapshot['run']['round']==3
    eid=snapshot['evidence'][0]['evidenceId']
    assert reader.evidence(eid)['verified'] is True
    with reader.database() as db:
        with pytest.raises(Exception,match='readonly'):
            db.execute('DELETE FROM runs')
    with pytest.raises(ValueError):reader.detail('../other')
    with pytest.raises(ValueError):reader.evidence('../other')


def test_empty_dashboard_does_not_create_a_controller_database(tmp_path):
    reader=Console(tmp_path/'not-created')
    assert reader.runs()==[]
    assert not (tmp_path/'not-created').exists()
