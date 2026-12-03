from __future__ import annotations
from pathlib import Path
import yaml
from .util import safe_id


def load_config(path: Path) -> dict:
    c = yaml.safe_load(path.read_text())
    required = {'schema_version', 'backend', 'optimizer', 'run_id', 'rounds', 'candidates_per_round',
                'seed', 'budget', 'selection', 'model', 'suite'}
    if not isinstance(c, dict) or set(c) != required or c['schema_version'] != 1:
        raise ValueError('experiment config must contain exactly the documented v1 fields')
    safe_id(c['run_id'])
    if (c['backend'], c['optimizer'], c['suite']) != ('demo', 'deterministic-demo', 'smoke-v1'):
        raise ValueError('the bundled controller runs demo only; real backends use the explicit adapter API')
    for k in ('rounds', 'candidates_per_round'):
        if type(c[k]) is not int or not 1 <= c[k] <= 100:
            raise ValueError(f'{k} must be an integer in [1,100]')
    if c['candidates_per_round'] > 2:
        raise ValueError('deterministic-demo supports at most 2 candidates per round')
    if type(c['seed']) is not int:
        raise ValueError('seed must be integer')
    if set(c['budget']) != {'max_trials', 'max_tokens', 'tokens_per_trial'}:
        raise ValueError('invalid budget fields')
    if any(type(v) is not int or v <= 0 for v in c['budget'].values()):
        raise ValueError('budget limits must be positive integers')
    if c['budget']['tokens_per_trial']<165:
        raise ValueError('demo trial reservation must cover its known maximum of 165 synthetic tokens')
    if set(c['selection']) != {'noise_floor','min_pairs','max_token_ratio'}:
        raise ValueError('invalid selection fields')
    if not 0 <= c['selection']['noise_floor'] < 1 or not 1 <= c['selection']['max_token_ratio'] <= 10:
        raise ValueError('invalid selection limits')
    if type(c['selection']['min_pairs']) is not int or c['selection']['min_pairs'] < 2:
        raise ValueError('min_pairs must be >= 2')
    if set(c['model']) != {'provider','name'} or c['model']['provider'] != 'deterministic-fixture' or c['model']['name'] != 'frozen-demo-v1':
        raise ValueError('demo model identity is fixed')
    return c
