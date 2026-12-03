"""Trusted one-shot read adapter, invoked by the DSH Host plugin without a shell."""
import argparse
import json
from pathlib import Path
from dashboard_data import Console

parser=argparse.ArgumentParser()
parser.add_argument('--state-dir',type=Path,required=True)
parser.add_argument('query',choices=['catalog','detail','evidence'])
parser.add_argument('identifier',nargs='?')
args=parser.parse_args()
console=Console(args.state_dir)
if args.query=='catalog':result={'runs':console.runs()}
elif args.query=='detail':result=console.detail(args.identifier or '')
else:result=console.evidence(args.identifier or '')
print(json.dumps(result,ensure_ascii=False,allow_nan=False))
