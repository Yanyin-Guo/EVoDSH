from pathlib import Path
import pytest
from evodsh.config import load_config
from evodsh.store import Store
from evodsh.util import read_json

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def config():
    return load_config(ROOT/'configs/demo.yaml')

@pytest.fixture
def policy():
    return read_json(ROOT/'plugins/evolvable/context-policy/policy.json')

@pytest.fixture
def store(tmp_path):
    with Store(tmp_path/'state') as s:yield s
