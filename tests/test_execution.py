from pathlib import Path
import subprocess
import pytest
from evodsh.execution.gates import check_paths,inspect_tree,screen_git
from evodsh.execution.workspace import worktree
from evodsh.execution.candidate_runner import SandboxSpec,DockerRunner
from evodsh.evolution.attribution import DependencyGraph,intervention
from evodsh.util import digest

@pytest.mark.parametrize('path',[
 'evaluation/grader.py','plugins/evolvable/../bad.ts','/plugins/evolvable/m/x.ts',
 'plugins/evolvable/m/node_modules/x.ts','plugins/evolvable/m/package.json',
 'plugins/evolvable/m/x\\y.ts','plugins/evolvable/other/index.ts'])
def test_paths_fail_closed(path):
    with pytest.raises(ValueError):check_paths([path],module='m')


def test_symlink_is_not_version_isolation(tmp_path):
    root=tmp_path/'plugins/evolvable/m';root.mkdir(parents=True);(root/'secret').symlink_to('/etc/passwd')
    with pytest.raises(ValueError,match='symlink'):inspect_tree(tmp_path)


def git(repo,*args):
    return subprocess.run(['git','-C',str(repo),*args],check=True,capture_output=True,text=True).stdout.strip()


def test_worktrees_isolate_versions_cleanup_and_detect_hidden_edits(tmp_path):
    repo=tmp_path/'repo';repo.mkdir();git(repo,'init');git(repo,'config','user.email','test@example.invalid');git(repo,'config','user.name','Test')
    plugin=repo/'plugins/evolvable/m';plugin.mkdir(parents=True);(plugin/'index.ts').write_text('export const x=1;')
    (repo/'.gitignore').write_text('plugins/evolvable/m/package.json\n')
    (repo/'grader.py').write_text('trusted');git(repo,'add','.');git(repo,'commit','-m','baseline')
    sha=git(repo,'rev-parse','HEAD')
    with worktree(repo,sha,tmp_path/'a') as a,worktree(repo,sha,tmp_path/'b') as b:
        (a/'plugins/evolvable/m/index.ts').write_text('export const x=2;')
        assert (b/'plugins/evolvable/m/index.ts').read_text().endswith('=1;')
        manifest=dict(schemaVersion=1,candidateId='c',parentVersion=sha,targetModule='m',hypothesis='h',evidenceIds=[],
                      patchRef='patch',changedPaths=['plugins/evolvable/m/index.ts'],dependencyIds=[],evaluationPlanId='smoke')
        assert screen_git(a,sha,manifest)==manifest['changedPaths']
        (a/'plugins/evolvable/m/package.json').write_text('{}')
        with pytest.raises(ValueError,match='actual git changes'):screen_git(a,sha,manifest)
        (a/'plugins/evolvable/m/package.json').unlink()
        (a/'grader.py').write_text('compromised')
        with pytest.raises(ValueError,match='actual git changes'):screen_git(a,sha,manifest)
    assert not (tmp_path/'a').exists() and not (tmp_path/'b').exists()
    assert len(git(repo,'worktree','list').splitlines())==1


def test_container_spec_has_no_privileges_network_or_host_credentials(tmp_path):
    with pytest.raises(ValueError,match='digest'):SandboxSpec('image:latest')
    cmd=DockerRunner(SandboxSpec('local/evodsh@sha256:'+'a'*64)).command(tmp_path,['node','probe.mjs'],'test')
    for flag in ['--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pull=never']:assert flag in cmd
    assert cmd[cmd.index('--user')+1]=='65532:65532'
    assert '/var/run/docker.sock' not in ' '.join(cmd) and '--privileged' not in cmd


def test_attribution_dependency_closure_and_interaction():
    assert DependencyGraph({'ctx':['trace'],'trace':[]}).closure('ctx')==['ctx','trace']
    with pytest.raises(ValueError,match='cyclic'):DependencyGraph({'a':['b'],'b':['a']}).closure('a')
    assert intervention(0.5,0.6,0.7,0.9)['interaction']==pytest.approx(0.1)
