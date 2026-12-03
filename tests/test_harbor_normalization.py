import pytest
from evodsh.evaluation.harbor_adapter import normalize
from jsonschema import ValidationError
from evodsh.contracts import validate


def report(reward,error=None):
    return normalize(trial_id='trial',candidate_id='candidate',task_id='task',environment_digest='image',
        model_hash='a'*64,reward=reward,error_type=error,input_tokens=100,output_tokens=10,duration_ms=2,evidence_refs=[])


def test_score_is_independent_and_missing_results_are_not_dropped():
    assert report(1)['status']=='passed'
    assert report(0.5)['status']=='failed'
    assert report(None)['status']=='infra_error'
    assert report(None,'AgentTimeoutError')['score']==0
    assert report(1,'ConnectionError')['score'] is None
    with pytest.raises(ValueError,match='range'):report(2)
    with pytest.raises(ValidationError):validate('trial',{**report(None),'score':1})
