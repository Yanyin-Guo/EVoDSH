"""Trusted, transactional journal + content addressed, redacted evidence archive."""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from .contracts import validate
from .util import canonical, digest, redact, safe_id, utcnow


class BudgetExhausted(RuntimeError):
    pass


class Store:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.root / 'registry.sqlite', timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS runs (
          id TEXT PRIMARY KEY, config TEXT NOT NULL, fingerprint TEXT NOT NULL,
          status TEXT NOT NULL, parent TEXT NOT NULL, round INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS versions (
          id TEXT PRIMARY KEY, parent TEXT, policy TEXT NOT NULL, state TEXT NOT NULL,
          run_id TEXT, round INTEGER, manifest TEXT, decision TEXT);
        CREATE TABLE IF NOT EXISTS trials (
          id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(id),
          candidate TEXT NOT NULL REFERENCES versions(id), task TEXT NOT NULL,
          state TEXT NOT NULL, reserved INTEGER NOT NULL, charged INTEGER NOT NULL DEFAULT 0,
          report TEXT, UNIQUE(run_id,candidate,task));
        CREATE TABLE IF NOT EXISTS evidence (
          id TEXT PRIMARY KEY, run_id TEXT NOT NULL, task TEXT NOT NULL,
          session TEXT NOT NULL, seq INTEGER NOT NULL, record TEXT NOT NULL,
          UNIQUE(run_id,session,seq));
        CREATE TABLE IF NOT EXISTS audit (
          seq INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, event TEXT NOT NULL,
          payload TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS releases (
          seq INTEGER PRIMARY KEY AUTOINCREMENT, version TEXT NOT NULL REFERENCES versions(id),
          actor TEXT NOT NULL, action TEXT NOT NULL, timestamp TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS evidence_no_update BEFORE UPDATE ON evidence
          BEGIN SELECT RAISE(ABORT, 'evidence is immutable'); END;
        CREATE TRIGGER IF NOT EXISTS evidence_no_delete BEFORE DELETE ON evidence
          BEGIN SELECT RAISE(ABORT, 'evidence is immutable'); END;
        CREATE TRIGGER IF NOT EXISTS trial_no_update BEFORE UPDATE ON trials WHEN OLD.state='completed'
          BEGIN SELECT RAISE(ABORT, 'completed trial is immutable'); END;
        CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
          BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
        CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
          BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
        ''')

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @contextmanager
    def writer(self):
        """Single offline writer; no lock is handed to candidates."""
        with (self.root / 'controller.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as e:
                raise RuntimeError('another controller/release operation holds the writer lock') from e
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def audit(self, event: str, payload: dict):
        prev = self.db.execute('SELECT hash FROM audit ORDER BY seq DESC LIMIT 1').fetchone()
        prev = prev[0] if prev else '0' * 64
        timestamp = utcnow()
        data = canonical(redact(payload))
        h = digest([prev, timestamp, event, data])
        self.db.execute('INSERT INTO audit(timestamp,event,payload,previous,hash) VALUES (?,?,?,?,?)',
                        (timestamp,event,data,prev,h))

    def verify(self) -> dict:
        previous = '0' * 64
        for row in self.db.execute('SELECT * FROM audit ORDER BY seq'):
            if row['previous'] != previous or digest([previous,row['timestamp'],row['event'],row['payload']]) != row['hash']:
                raise ValueError(f'audit chain damaged at {row["seq"]}')
            previous = row['hash']
        count = 0
        for row in self.db.execute('SELECT record FROM evidence'):
            rec = json.loads(row[0]); validate('evidence', rec)
            if hashlib.sha256(self.artifact(rec['artifactSha256'])).hexdigest() != rec['artifactSha256']:
                raise ValueError('artifact digest mismatch')
            count += 1
        return {'audit_head': previous, 'verified_evidence': count}

    def put_artifact(self, payload) -> tuple[str,str]:
        data = canonical(redact(payload)).encode()
        sha = hashlib.sha256(data).hexdigest()
        path = self.root / 'artifacts' / sha[:2] / sha
        path.parent.mkdir(parents=True,exist_ok=True)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError('existing artifact content does not match its digest')
        else:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
        return path.relative_to(self.root).as_posix(), sha

    def artifact(self, sha: str) -> bytes:
        if len(sha) != 64 or any(x not in '0123456789abcdef' for x in sha):
            raise ValueError('invalid SHA256')
        data = (self.root / 'artifacts' / sha[:2] / sha).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError('artifact tampered')
        return data

    def evidence(self, run: str, task: str, session: str, version: str, seq: int, event: str, payload, module='context-policy', timestamp: str | None=None) -> str:
        ref, sha = self.put_artifact(payload)
        eid = digest([run,session,seq])
        old = self.db.execute('SELECT record FROM evidence WHERE id=?', (eid,)).fetchone()
        if old:
            record = json.loads(old[0])
            if (record['artifactSha256'], record['eventType'], record['taskId'], record['harnessVersion'], record.get('moduleId')) != (sha,event,task,version,module):
                raise ValueError('conflicting duplicate evidence event')
            if timestamp is not None and record['timestamp']!=timestamp:
                raise ValueError('conflicting duplicate evidence timestamp')
            return eid
        rec = validate('evidence', dict(schemaVersion=1, evidenceId=eid, runId=run, taskId=task,
                       sessionId=session, harnessVersion=version, sequence=seq, eventType=event,
                       moduleId=module, artifactRef=ref, artifactSha256=sha, timestamp=timestamp or utcnow()))
        with self.db:
            self.db.execute('INSERT INTO evidence VALUES (?,?,?,?,?,?)', (eid,run,task,session,seq,canonical(rec)))
        return eid

    def evidence_records(self, run: str) -> list[dict]:
        return [json.loads(r[0]) for r in self.db.execute('SELECT record FROM evidence WHERE run_id=? ORDER BY rowid', (run,))]

    def init_run(self, config: dict, policy: dict, fingerprint: str):
        run = config['run_id']
        row = self.db.execute('SELECT * FROM runs WHERE id=?', (run,)).fetchone()
        if row:
            if row['config'] != canonical(config) or row['fingerprint'] != fingerprint:
                raise ValueError('resume requires identical config, baseline and controller source snapshot; use a new run_id')
            return
        baseline = 'base-' + digest(policy)[:16]
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO versions(id,policy,state) VALUES (?,?,?)', (baseline,canonical(policy),'baseline'))
            self.db.execute('INSERT INTO runs(id,config,fingerprint,status,parent) VALUES (?,?,?,?,?)',
                            (run,canonical(config),fingerprint,'running',baseline))
            self.audit('run.started', {'run':run, 'backend':config['backend'], 'fingerprint':fingerprint})

    def candidate(self, manifest: dict, policy: dict, run: str, round_: int):
        validate('candidate',manifest); validate('policy',policy)
        cid = manifest['candidateId']
        old = self.db.execute('SELECT manifest,policy FROM versions WHERE id=?', (cid,)).fetchone()
        if old:
            if tuple(old) != (canonical(manifest),canonical(policy)):
                raise ValueError('candidate identifier conflict')
            return
        for eid in manifest['evidenceIds']:
            if not self.db.execute('SELECT 1 FROM evidence WHERE id=? AND run_id=?', (eid,run)).fetchone():
                raise ValueError('candidate cites unknown evidence')
        with self.db:
            self.db.execute('INSERT INTO versions VALUES (?,?,?,?,?,?,?,?)',
                            (cid,manifest['parentVersion'],canonical(policy),'screened',run,round_,canonical(manifest),None))
            self.audit('candidate.screened',{'run':run,'candidate':cid,'parent':manifest['parentVersion']})

    def run_row(self, run):
        row = self.db.execute('SELECT * FROM runs WHERE id=?',(run,)).fetchone()
        if row is None:
            raise ValueError(f'unknown run: {run}')
        return dict(row)

    def policy(self, version: str):
        row = self.db.execute('SELECT policy FROM versions WHERE id=?',(version,)).fetchone()
        if not row:
            raise ValueError(f'unknown version: {version}')
        return json.loads(row[0])

    def reserve_trial(self, run: str, candidate: str, task: str) -> tuple[str,dict | None]:
        tid = digest([run,candidate,task])
        self.db.execute('BEGIN IMMEDIATE')
        try:
            old = self.db.execute('SELECT state,report FROM trials WHERE id=?',(tid,)).fetchone()
            if old:
                if old['state'] != 'completed':
                    raise RuntimeError(f'trial {tid} has uncertain outcome; reconcile interruption before resume')
                self.db.commit()
                return tid,json.loads(old['report'])
            cfg = json.loads(self.run_row(run)['config']); budget = cfg['budget']
            usage = self.db.execute("SELECT COUNT(*),COALESCE(SUM(CASE WHEN state='completed' THEN charged ELSE reserved END),0) FROM trials WHERE run_id=?",(run,)).fetchone()
            if usage[0] >= budget['max_trials'] or usage[1]+budget['tokens_per_trial'] > budget['max_tokens']:
                raise BudgetExhausted('trial or token budget exhausted before dispatch')
            self.db.execute('INSERT INTO trials(id,run_id,candidate,task,state,reserved) VALUES (?,?,?,?,?,?)',
                            (tid,run,candidate,task,'running',budget['tokens_per_trial']))
            self.audit('trial.reserved',{'run':run,'trial':tid,'tokens':budget['tokens_per_trial']})
            self.db.commit()
            return tid,None
        except BaseException:
            self.db.rollback(); raise

    def complete_trial(self, report: dict, *, conservative_charge=False):
        validate('trial',report)
        with self.db:
            row = self.db.execute('SELECT * FROM trials WHERE id=?',(report['trialId'],)).fetchone()
            if row is None or (row['candidate'],row['task']) != (report['candidateId'],report['taskId']):
                raise ValueError('trial receipt does not match reserved identity')
            if row['state'] == 'completed':
                if row['report'] != canonical(report):
                    raise ValueError('conflicting trial completion')
                return
            for eid in report['evidenceRefs']:
                if not self.db.execute('SELECT 1 FROM evidence WHERE id=? AND run_id=?',(eid,row['run_id'])).fetchone():
                    raise ValueError('trial cites missing evidence')
            charged = report['inputTokens'] + report['outputTokens']
            if conservative_charge:
                charged = max(charged,row['reserved'])
            # Usage above reservation is still charged; the next dispatch is stopped.
            self.db.execute("UPDATE trials SET state='completed',report=?,charged=? WHERE id=?", (canonical(report),charged,report['trialId']))
            self.audit('trial.completed',{'run':row['run_id'],'trial':report['trialId'],'charged':charged,'status':report['status']})

    def reports(self, run: str, candidate: str | None = None):
        sql = "SELECT report FROM trials WHERE run_id=? AND state='completed'"
        args = [run]
        if candidate:
            sql += ' AND candidate=?'; args.append(candidate)
        return [json.loads(r[0]) for r in self.db.execute(sql+' ORDER BY task',args)]

    def reconcile(self, run: str):
        """Do not dispatch an uncertain external call twice; charge full reservation."""
        cfg = json.loads(self.run_row(run)['config'])
        rows = self.db.execute("SELECT * FROM trials WHERE run_id=? AND state='running'",(run,)).fetchall()
        for row in rows:
            self.complete_trial(dict(schemaVersion=1,trialId=row['id'],candidateId=row['candidate'],
                taskId=row['task'],environmentDigest='interrupted-unknown',modelConfigHash=digest(cfg['model']),
                status='infra_error',score=None,inputTokens=0,outputTokens=0,durationMs=0,evidenceRefs=[]),conservative_charge=True)
        return len(rows)
