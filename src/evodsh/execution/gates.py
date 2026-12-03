"""Trusted admission gates. Static checks are not a security sandbox."""
from __future__ import annotations
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess

from ..contracts import validate
from ..util import digest

POLICY = 'plugins/evolvable/context-policy/policy.json'
ALLOWED_ROOT = 'plugins/evolvable/'
DENIED_PARTS = {'node_modules','.git','__pycache__'}
DENIED_NAMES = {'package.json','pnpm-lock.yaml','package-lock.json','.npmrc','Dockerfile','AGENTS.md'}


def check_paths(paths: list[str], *, module: str):
    for value in paths:
        p=PurePosixPath(value)
        if (not value.startswith(ALLOWED_ROOT) or p.is_absolute() or '\\' in value or '..' in p.parts
            or str(p)!=value or any(part in DENIED_PARTS for part in p.parts)
            or p.name in DENIED_NAMES or not value.startswith(f'{ALLOWED_ROOT}{module}/')
            or not re.fullmatch(r'[A-Za-z0-9_./-]+',value)):
            raise ValueError(f'candidate path forbidden: {value}')


def screen_policy(manifest: dict, before: dict, after: dict):
    validate('candidate',manifest);validate('policy',before);validate('policy',after)
    if manifest['targetModule']!='context-policy' or manifest['dependencyIds']:
        raise ValueError('demo admits one dependency-free context-policy module only')
    actual=[POLICY] if before!=after else []
    if manifest['changedPaths']!=actual or manifest['patchRef']!='sha256:'+digest(after):
        raise ValueError('declared patch or changed paths do not match policy content')
    check_paths(actual,module='context-policy')


def inspect_tree(root: Path, relative_root='plugins/evolvable'):
    tree=root/relative_root
    # lstat every entry, including directories; never follow a symlink during enumeration.
    if tree.is_symlink():
        raise ValueError('candidate root must not be a symlink')
    for current,dirs,files in os.walk(tree,followlinks=False):
        for name in dirs+files:
            path=Path(current)/name;mode=path.lstat().st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError(f'symlinks and special files are forbidden: {path}')
            if mode & (stat.S_ISUID|stat.S_ISGID):
                raise ValueError('setuid/setgid candidate entry forbidden')


def git_changes(repo: Path, parent: str) -> list[str]:
    """Inspect actual index+worktree+untracked paths, including both ends of renames."""
    subprocess.run(['git','-C',str(repo),'rev-parse','--verify',parent+'^{commit}'],check=True,capture_output=True)
    raw=subprocess.run(['git','-C',str(repo),'diff','--name-only','--no-renames','-z',parent,'--'],check=True,capture_output=True).stdout
    # Include ignored files: a proposer must not hide executable files behind .gitignore.
    untracked=subprocess.run(['git','-C',str(repo),'ls-files','--others','-z'],check=True,capture_output=True).stdout
    return sorted({x.decode() for x in (raw+untracked).split(b'\0') if x})


def screen_git(repo: Path, parent: str, manifest: dict):
    validate('candidate',manifest)
    if manifest['parentVersion']!=parent:
        raise ValueError('candidate parent differs from the trusted comparison parent')
    actual=git_changes(repo,parent)
    if sorted(manifest['changedPaths'])!=actual:
        raise ValueError('manifest does not match actual git changes')
    check_paths(actual,module=manifest['targetModule'])
    inspect_tree(repo)
    for rel in actual:
        path=repo/rel
        if path.exists() and (path.stat().st_size>256_000 or path.suffix not in {'.ts','.js','.json','.md'}):
            raise ValueError('unsupported candidate file or excessive size')
    return actual
