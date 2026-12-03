"""Read-only SQLite/artifact queries for the DSH native Host plugin."""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from urllib.parse import quote
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from evodsh.util import safe_id

class Console:
    def __init__(self,state: Path):
        self.state=state.resolve()

    @contextmanager
    def database(self):
        path=self.state/'registry.sqlite'
        if not path.is_file():
            yield None;return
        db=sqlite3.connect('file:'+quote(str(path))+'?mode=ro',uri=True,timeout=5)
        db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN');yield db
        finally:db.close()

    def runs(self):
        with self.database() as db:
            if db is None:return []
            rows=db.execute('''SELECT r.*,COUNT(t.id) AS trials,COALESCE(SUM(t.charged),0) AS charged
                FROM runs r LEFT JOIN trials t ON t.run_id=r.id GROUP BY r.id ORDER BY r.rowid DESC''').fetchall()
            result=[]
            for row in rows:
                c=json.loads(row['config'])
                result.append(dict(id=row['id'],status=row['status'],round=row['round'],rounds=c['rounds'],
                    backend=c['backend'],suite=c['suite'],model=c['model']['name'],trials=row['trials'],tokens=row['charged']))
            return result

    def detail(self,run: str):
        safe_id(run)
        with self.database() as db:
            if db is None:raise KeyError('尚无实验数据')
            row=db.execute('SELECT * FROM runs WHERE id=?',(run,)).fetchone()
            if row is None:raise KeyError('实验不存在')
            candidates=[]
            for r in db.execute('SELECT * FROM versions WHERE run_id=? ORDER BY round,id',(run,)):
                candidates.append(dict(id=r['id'],parent=r['parent'],state=r['state'],round=r['round'],
                    policy=json.loads(r['policy']),manifest=json.loads(r['manifest']),
                    decision=json.loads(r['decision']) if r['decision'] else None))
            ids={r['parent'] for r in candidates}|{row['parent']}
            parents={}
            for ident in ids:
                v=db.execute('SELECT id,policy,state FROM versions WHERE id=?',(ident,)).fetchone()
                if v:parents[ident]=dict(id=v['id'],policy=json.loads(v['policy']),state=v['state'])
            trials=[json.loads(r[0]) for r in db.execute("SELECT report FROM trials WHERE run_id=? AND state='completed' ORDER BY task,id",(run,))]
            events=[]
            for a in db.execute('SELECT timestamp,event,payload FROM audit ORDER BY seq'):
                payload=json.loads(a['payload'])
                if payload.get('run')==run and a['event'] in {'run.started','round.completed','run.completed','run.stopped','run.interruption_reconciled'}:
                    events.append(dict(timestamp=a['timestamp'],event=a['event'],payload=payload))
            evidence=[json.loads(e[0]) for e in db.execute('SELECT record FROM evidence WHERE run_id=? ORDER BY rowid DESC',(run,))]
            skills=[]
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='skills'").fetchone():
                skills=[dict(r) for r in db.execute('SELECT id,project,name,state,expires,created FROM skills ORDER BY created DESC LIMIT 100')]
            releases=[dict(r) for r in db.execute('SELECT version,actor,action,timestamp FROM releases ORDER BY seq DESC LIMIT 30')]
            pending=db.execute("SELECT COUNT(*),COALESCE(SUM(reserved),0) FROM trials WHERE run_id=? AND state='running'",(run,)).fetchone()
            return dict(run=dict(id=run,status=row['status'],parent=row['parent'],round=row['round'],
                        config=json.loads(row['config']),fingerprint=row['fingerprint']),
                candidates=candidates,parents=parents,trials=trials,evidence=evidence,events=events,
                skills=skills,releases=releases,pending=dict(count=pending[0],tokens=pending[1]))

    def evidence(self,eid):
        if len(eid)!=64 or any(x not in '0123456789abcdef' for x in eid):raise ValueError('无效证据 ID')
        with self.database() as db:
            row=db.execute('SELECT record FROM evidence WHERE id=?',(eid,)).fetchone() if db else None
            if row is None:raise KeyError('证据不存在')
            record=json.loads(row[0]);sha=record['artifactSha256']
        if len(sha)!=64 or any(x not in '0123456789abcdef' for x in sha):raise ValueError('无效 artifact hash')
        raw=(self.state/'artifacts'/sha[:2]/sha).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('证据内容校验失败')
        return dict(record=record,payload=json.loads(raw),verified=True)

