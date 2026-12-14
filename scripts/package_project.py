#!/usr/bin/env python3
"""Prepare a source-only GitHub tree, preserving the working research directory."""
import argparse,hashlib,json,re,shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,default=ROOT/'Gyy-EvoDSH')
args=parser.parse_args();out=args.output.resolve()
if out==ROOT or out in ROOT.parents:raise SystemExit('Output must be a separate project directory')
if out.exists():raise SystemExit('Output already exists; choose a fresh directory')
out.mkdir(parents=True)
skip={'__pycache__','.pytest_cache','node_modules','dist','build','lib','.DS_Store'}
old_media={'assemble_demo.py','assemble_rsi_demo.py','record_presentation.mjs','record_rsi_demo.mjs','render_demo_cards.mjs'}
def copy(path):
    relative=path.relative_to(ROOT)
    if any(p in skip or p.endswith('.egg-info') for p in relative.parts):return
    if path.suffix in {'.pyc','.pyo','.log','.webm.tmp'} or path.name in old_media:return
    if path.is_file():
        target=out/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
for name in ['src','packages','tests','scripts','profiles','plugins','configs','docker','.github','.agents','examples','media']:
    for path in sorted((ROOT/name).rglob('*')):copy(path)
for name in ['README.md','AUTHORS.md','LICENSE','THIRD_PARTY_NOTICES.md','pyproject.toml','requirements-dev.lock','requirements-media.txt','package.json','pnpm-lock.yaml','pnpm-workspace.yaml','tsconfig.json','upstream.lock.yaml','.gitignore','.env.example']:
    copy(ROOT/name)
for name in ['architecture.md','usage.md','research.md','experiments.md','extensions.md','source-provenance.md','technical-design.md','rsi-profile.md']:
    copy(ROOT/'docs'/name)
# A local workspace packaging destination is not an exclusion in the public repo.
ignore=out/'.gitignore';ignore.write_text(ignore.read_text().replace('Gyy-EvoDSH/\n',''))
files=[]
for path in sorted(out.rglob('*')):
    if path.is_file():
        if path.suffix not in {'.mp4','.webm','.gif','.png'}:
            text=path.read_text(errors='ignore')
            if re.search(r'sk-[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9_-]{20,}|\?token=[A-Za-z0-9_-]{16,}',text):
                raise SystemExit('Credential-like content in '+str(path.relative_to(out)))
        files.append(dict(path=str(path.relative_to(out)),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
(out/'MANIFEST.json').write_text(json.dumps(dict(project='Gyy · EvoDSH',files=files),ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(directory=str(out),files=len(files),bytes=sum(f['bytes'] for f in files)),ensure_ascii=False))
