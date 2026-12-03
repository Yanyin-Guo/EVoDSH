"""Minimal network-off Docker process boundary for controlled plugin admission."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import uuid


@dataclass(frozen=True)
class SandboxSpec:
    image: str
    cpus: float = 1.0
    memory: str = '1g'
    pids: int = 128
    timeout: int = 120

    def __post_init__(self):
        if not re.fullmatch(r'[a-zA-Z0-9./:_-]+@sha256:[a-f0-9]{64}',self.image):
            raise ValueError('sandbox image must be pinned by SHA256 digest')
        if self.timeout<=0 or not 0<self.cpus<=16 or self.pids<1 or not re.fullmatch(r'[1-9][0-9]*[mg]',self.memory):
            raise ValueError('invalid sandbox resource limits')


class DockerRunner:
    """No inherited environment, credentials, host home, socket or registry mount.

    This worker can build/admit offline only. Real inference needs an independently
    deployed, budget-enforcing gateway and an explicit network policy.
    """
    def __init__(self,spec: SandboxSpec):
        self.spec=spec

    def command(self,source: Path,argv: list[str],name: str) -> list[str]:
        source=source.resolve()
        if not source.is_dir() or ',' in str(source) or not argv:
            raise ValueError('invalid candidate source or command')
        # Mount a small capsule, never a whole worktree containing controller state.
        for path in source.rglob('*'):
            relative=path.relative_to(source).as_posix()
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                raise ValueError('capsule symlink or special file forbidden')
            if relative not in {'plugins','plugins/evolvable'} and not relative.startswith('plugins/evolvable/'):
                raise ValueError('capsule must contain only plugins/evolvable; never mount the repository or controller state')
        return ['docker','run','--rm','--pull=never','--name',name,'--network=none','--read-only',
                '--user','65532:65532','--cap-drop=ALL','--security-opt=no-new-privileges',
                '--cpus',str(self.spec.cpus),'--memory',self.spec.memory,'--memory-swap',self.spec.memory,
                '--pids-limit',str(self.spec.pids),'--ulimit','nofile=256:256',
                '--mount',f'type=bind,source={source},target=/candidate,readonly',
                '--tmpfs','/tmp:rw,nosuid,nodev,size=256m,mode=1777',
                '--env','HOME=/tmp/home','--env','DSH_HOME=/tmp/dsh','--workdir','/candidate',self.spec.image,*argv]

    def run(self,source: Path,argv: list[str]):
        if shutil.which('docker') is None:
            raise RuntimeError('Docker unavailable; candidate code will not run on host')
        name='evodsh-'+uuid.uuid4().hex
        try:
            return subprocess.run(self.command(source,argv,name),capture_output=True,text=True,timeout=self.spec.timeout,
                                  env={'PATH': '/usr/local/bin:/usr/bin:/bin'},check=False)
        finally:
            # docker CLI termination alone does not establish container quiescence.
            cleanup=subprocess.run(['docker','rm','-f',name],capture_output=True,text=True,timeout=30,
                                   env={'PATH':'/usr/local/bin:/usr/bin:/bin'})
            if cleanup.returncode and 'No such container' not in cleanup.stderr:
                raise RuntimeError('candidate container cleanup unconfirmed')
