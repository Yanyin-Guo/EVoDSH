"""Trusted CLI bridge for the native RSI lab panel. No shell or model calls."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from evodsh.evolution.lab import run_lab, load_lab, list_labs

parser = argparse.ArgumentParser()
parser.add_argument('--state-dir', type=Path, required=True)
parser.add_argument('operation', choices=['run', 'detail', 'catalog'])
parser.add_argument('identifier', nargs='?')
args = parser.parse_args()
if args.operation == 'catalog':
    result = {'runs': list_labs(args.state_dir)}
elif args.operation == 'detail':
    result = load_lab(args.state_dir, args.identifier or '')
else:
    result = run_lab(args.state_dir, args.identifier or '')
print(json.dumps(result, ensure_ascii=False, allow_nan=False))
