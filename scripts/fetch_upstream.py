"""Fetch exactly the audited commit. Does not install or execute upstream code."""
import argparse
from pathlib import Path
import subprocess
import yaml

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('--directory',type=Path,default=ROOT/'.upstream')
a=p.parse_args();lock=yaml.safe_load((ROOT/'upstream.lock.yaml').read_text())
if a.name not in lock['sources']:raise SystemExit('unknown upstream name')
source=lock['sources'][a.name];destination=a.directory/source['directory']
if destination.exists():raise SystemExit(f'destination already exists: {destination}')
destination.mkdir(parents=True)
for command in [
 ['git','init',str(destination)],
 ['git','-C',str(destination),'remote','add','origin',source['repository']],
 ['git','-C',str(destination),'fetch','--depth','1','origin',source['commit']],
 ['git','-C',str(destination),'checkout','--detach','FETCH_HEAD']]:
 subprocess.run(command,check=True)
head=subprocess.check_output(['git','-C',str(destination),'rev-parse','HEAD'],text=True).strip()
if head!=source['commit']:raise SystemExit('commit mismatch')
print(f'{a.name}: pinned {head}; installation was not executed')
