import json
import sqlite3
from datetime import datetime,timedelta,timezone
import pytest
from jsonschema import ValidationError
from evodsh.contracts import validate
from evodsh.memory import SkillRegistry
from evodsh.util import redact


def test_evidence_deduplicates_and_blocks_conflicts(store):
    eid=store.evidence('run','task','session','v1',0,'tool/result',{'API_KEY':'private','output':'Bearer abcdef'})
    assert eid==store.evidence('run','task','session','v1',0,'tool/result',{'API_KEY':'private','output':'Bearer abcdef'})
    rec=store.evidence_records('run')[0];data=json.loads(store.artifact(rec['artifactSha256']))
    assert data=={'API_KEY':'[REDACTED]','output':'Bearer [REDACTED]'}
    with pytest.raises(ValueError,match='conflicting duplicate'):
        store.evidence('run','task','session','v1',0,'tool/result',{'output':'changed'})
    with pytest.raises(sqlite3.IntegrityError,match='immutable'),store.db:
        store.db.execute('DELETE FROM evidence')


def test_artifact_integrity_detects_tampering(store):
    eid=store.evidence('r','t','s','v',0,'event',{'text':'original'})
    rec=store.evidence_records('r')[0];path=store.root/rec['artifactRef']
    path.chmod(0o600);path.write_text('tampered')
    with pytest.raises(ValueError,match='tampered'):store.verify()


def test_skill_lifecycle_project_scope_expiry_and_budget(store):
    evidence=store.evidence('r','t','s','v',0,'validated',{'passed':True})
    validation=store.evidence('r','t','validation','v',0,'validation.completed',{'passed':True})
    registry=SkillRegistry(store)
    sid=registry.draft('project-a','Testing','Run focused pytest verification before completion',[evidence])
    assert not registry.search('project-a','pytest')
    with pytest.raises(ValueError,match='invalid skill lifecycle'):
        registry.transition(sid,'approved','reviewer')
    with pytest.raises(ValueError,match='validation evidence'):
        registry.transition(sid,'validated','reviewer')
    registry.transition(sid,'validated','reviewer',[validation]);registry.transition(sid,'approved','reviewer')
    assert len(registry.search('project-a','pytest'))==1
    assert not registry.search('project-b','pytest')
    assert not registry.compose('project-a','pytest',0)['items']
    context=registry.compose('project-a','pytest',4096)
    assert context['estimatedTokens']<=4096 and context['items'][0]['evidenceIds']==[evidence]
    registry.transition(sid,'retired','reviewer')
    assert not registry.search('project-a','pytest')
    with pytest.raises(ValueError,match='expiry'):
        registry.draft('p','x','text',[evidence],(datetime.now(timezone.utc)-timedelta(days=1)).isoformat())


def test_schema_rejects_extra_fields_and_invalid_status(store):
    rec={'schemaVersion':1,'retrieveEvidence':False,'requireVerification':False,'maxToolRetries':1,'contextBudget':512}
    validate('policy',rec)
    with pytest.raises(ValidationError):validate('policy',{**rec,'apiKey':'x'})
    with pytest.raises(ValidationError):validate('policy',{**rec,'maxToolRetries':100})


def test_redaction_preserves_token_counters():
    assert redact({'inputTokens':10,'access_token':'abc','text':'API_KEY=secret'})=={'inputTokens':10,'access_token':'[REDACTED]','text':'API_KEY=[REDACTED]'}


def test_import_runtime_inbox_validates_bindings_hashes_and_deduplication(store,tmp_path):
    from evodsh.ingest import ingest
    from evodsh.util import canonical,digest,utcnow
    import hashlib
    inbox=tmp_path/'runtime';(inbox/'records').mkdir(parents=True)
    data=canonical({'message':'reference only'}).encode();sha=hashlib.sha256(data).hexdigest()
    rel=f'artifacts/{sha[:2]}/{sha}';(inbox/rel).parent.mkdir(parents=True);(inbox/rel).write_bytes(data)
    eid=digest(['r','s',0])
    record=dict(schemaVersion=1,evidenceId=eid,runId='r',taskId='t',sessionId='s',harnessVersion='v',
                sequence=0,eventType='tool/result',artifactRef=rel,artifactSha256=sha,timestamp=utcnow())
    (inbox/'records'/f'{eid}.json').write_text(canonical(record))
    assert ingest(store,inbox,run='r',task='t',version='v')==1
    assert ingest(store,inbox,run='r',task='t',version='v')==1
    assert len(store.evidence_records('r'))==1
    with pytest.raises(ValueError,match='trusted run/task/version'):
        ingest(store,inbox,run='different',task='t',version='v')


def test_timestamp_format_is_enforced_without_optional_jsonschema_extras(store):
    store.evidence('r','t','s','v',0,'event',{},timestamp='2026-12-01T01:00:00Z')
    record=store.evidence_records('r')[0]
    for timestamp in ['not-a-date','2026-12-01T01:00:00','2026-02-31T00:00:00Z']:
        with pytest.raises(ValidationError):validate('evidence',{**record,'timestamp':timestamp})
