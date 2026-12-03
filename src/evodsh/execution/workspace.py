from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
import subprocess


@contextmanager
def worktree(repository: Path, parent: str, destination: Path):
    """Version isolation ONLY. Candidate execution must use a separate sandbox."""
    repository=repository.resolve(); destination=destination.resolve()
    if destination.exists():
        raise ValueError('worktree destination must not exist')
    commit=subprocess.run(['git','-C',str(repository),'rev-parse','--verify',parent+'^{commit}'],
                          capture_output=True,text=True,check=True).stdout.strip()
    subprocess.run(['git','-C',str(repository),'worktree','add','--detach',str(destination),commit],check=True,capture_output=True)
    try:
        yield destination
    finally:
        subprocess.run(['git','-C',str(repository),'worktree','remove','--force',str(destination)],check=True,capture_output=True)
