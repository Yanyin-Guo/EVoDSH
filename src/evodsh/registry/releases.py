from __future__ import annotations
from ..store import Store
from ..util import utcnow


def promote(store: Store,candidate: str,approved_by: str):
    if not approved_by.strip():
        raise ValueError('explicit --approved-by identity is required')
    with store.writer(),store.db:
        row=store.db.execute('SELECT * FROM versions WHERE id=?',(candidate,)).fetchone()
        if row is None or row['state']!='accepted':
            raise ValueError('only an accepted, independently evaluated candidate may be promoted')
        # Demo records can never become production releases.
        import json
        config=json.loads(store.run_row(row['run_id'])['config'])
        if config['backend']=='demo':
            raise ValueError('demo-only candidate cannot be promoted to the online DSH runtime')
        decision=json.loads(row['decision'] or '{}')
        reports=store.reports(row['run_id'],candidate)
        if not decision.get('accepted') or not decision.get('selected') or not reports or any(r['status']=='infra_error' for r in reports):
            raise ValueError('candidate lacks a selected independent evaluation receipt')
        store.db.execute("UPDATE versions SET state='approved' WHERE id=?",(candidate,))
        store.db.execute('INSERT INTO releases(version,actor,action,timestamp) VALUES (?,?,?,?)',
                         (candidate,approved_by,'promote',utcnow()))
        store.audit('release.promoted',{'version':candidate,'actor':approved_by})


def rollback(store: Store,version: str,approved_by: str):
    if not approved_by.strip():
        raise ValueError('explicit --approved-by identity required')
    with store.writer(),store.db:
        row=store.db.execute("SELECT 1 FROM versions WHERE id=? AND state='approved'",(version,)).fetchone()
        if not row:
            raise ValueError('rollback target must have been approved')
        store.db.execute('INSERT INTO releases(version,actor,action,timestamp) VALUES (?,?,?,?)',
                        (version,approved_by,'rollback',utcnow()))
        store.audit('release.rollback',{'version':version,'actor':approved_by})


def pin_session_version(store: Store) -> str | None:
    """Read ONCE at session creation; active sessions keep this version."""
    row=store.db.execute('SELECT version FROM releases ORDER BY seq DESC LIMIT 1').fetchone()
    return row[0] if row else None
