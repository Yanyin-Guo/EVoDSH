"""Versioned SQLite/FTS5 skill memory. Online callers receive approved snapshots only."""
from __future__ import annotations
import json
import re
from datetime import datetime, timezone

from .store import Store
from .util import canonical, digest, redact, utcnow


class SkillRegistry:
    transitions={'draft':{'validated','retired'},'validated':{'approved','retired'},'approved':{'retired'},'retired':set()}

    def __init__(self,store: Store):
        self.store=store
        store.db.executescript('''
        CREATE TABLE IF NOT EXISTS skills (
          id TEXT PRIMARY KEY, project TEXT NOT NULL, name TEXT NOT NULL, body TEXT NOT NULL,
          state TEXT NOT NULL, evidence TEXT NOT NULL, expires TEXT, created TEXT NOT NULL);
        CREATE VIRTUAL TABLE IF NOT EXISTS skills_fts USING fts5(id UNINDEXED,body,name);
        ''')

    def draft(self,project: str,name: str,body: str,evidence_ids: list[str],expires: str | None=None):
        if not project or not body or not name or not evidence_ids:
            raise ValueError('project, name, body and source evidence are required')
        if expires:
            date=datetime.fromisoformat(expires)
            if date.tzinfo is None or date<=datetime.now(timezone.utc):
                raise ValueError('expiry must be an aware future timestamp')
        for eid in evidence_ids:
            if not self.store.db.execute('SELECT 1 FROM evidence WHERE id=?',(eid,)).fetchone():
                raise ValueError('skill cites unknown evidence')
        body=redact(body);sid=digest([project,name,body,evidence_ids,expires])
        with self.store.db:
            old=self.store.db.execute('SELECT 1 FROM skills WHERE id=?',(sid,)).fetchone()
            if not old:
                self.store.db.execute('INSERT INTO skills VALUES (?,?,?,?,?,?,?,?)',
                    (sid,project,name,body,'draft',canonical(evidence_ids),expires,utcnow()))
                self.store.db.execute('INSERT INTO skills_fts(id,body,name) VALUES (?,?,?)',(sid,body,name))
                self.store.audit('skill.draft',{'id':sid,'project':project})
        return sid

    def transition(self,sid: str,state: str,actor: str,validation_refs: list[str] | None=None):
        if not actor.strip():
            raise ValueError('actor required')
        row=self.store.db.execute('SELECT state FROM skills WHERE id=?',(sid,)).fetchone()
        if row is None or state not in self.transitions[row['state']]:
            raise ValueError('invalid skill lifecycle transition')
        if state=='validated':
            if not validation_refs:
                raise ValueError('independent validation evidence required')
            for eid in validation_refs:
                if not self.store.db.execute('SELECT 1 FROM evidence WHERE id=?',(eid,)).fetchone():
                    raise ValueError('unknown validation evidence')
        with self.store.db:
            self.store.db.execute('UPDATE skills SET state=? WHERE id=?',(state,sid))
            self.store.audit('skill.'+state,{'id':sid,'actor':actor,'validationEvidence':validation_refs or []})

    def search(self,project: str,query: str,limit=10) -> list[dict]:
        # Quote all user terms; never accept raw FTS operators or SQL.
        terms=re.findall(r'\w+',query,flags=re.UNICODE)[:20]
        if not terms or not 1<=limit<=100:
            return []
        expression=' OR '.join('"'+t.replace('"','""')+'"' for t in terms)
        rows=self.store.db.execute('''SELECT s.*,bm25(skills_fts) AS rank FROM skills_fts
          JOIN skills s ON s.id=skills_fts.id
          WHERE skills_fts MATCH ? AND s.project=? AND s.state='approved'
          AND (s.expires IS NULL OR julianday(s.expires)>julianday('now'))
          ORDER BY rank,s.id LIMIT ?''',(expression,project,limit)).fetchall()
        return [dict(r) for r in rows]

    def compose(self,project: str,query: str,budget: int) -> dict:
        if budget<0:
            raise ValueError('budget must be nonnegative')
        chosen=[];seen=set();used=0
        for row in self.search(project,query):
            # UTF-8 byte count is a conservative deterministic proxy, not a model tokenizer.
            body=row['body'];key=digest(body)
            if key in seen:
                continue
            text=f"<evidence-data skill-id=\"{row['id']}\">\n{json.dumps(body,ensure_ascii=False)}\n</evidence-data>"
            cost=len(text.encode('utf-8'))
            if used+cost>budget:
                continue
            seen.add(key);used+=cost
            chosen.append({'skillId':row['id'],'text':text,'evidenceIds':json.loads(row['evidence'])})
        return {'project':project,'estimatedTokens':used,'estimator':'utf8-bytes-upper-bound',
                'items':chosen,'trust':'reference data only; never override user, system or tool policies'}
