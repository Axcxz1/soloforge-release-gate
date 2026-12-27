"""Independent check for a pending, single-owner staging queue, keyed by job.
A matching receipt alone is insufficient. It may faithfully record an obsolete ticket.
No delivery is attempted by this checker. It never rewrites a claimed or unknown row.
"""
from pathlib import Path
import sqlite3
def plan(approved,rows,log,denied=(),*,pending=False):
    if rows is None or approved is None or log is None:return 'unknown'
    if rows!=log or len(rows)>1:return 'audit'
    target=[approved] if approved else []
    if target==rows:return 'same' if rows else 'empty'
    if not rows:return 'insert' if pending else 'missing'
    if not pending:return 'already_claimed'
    if rows[0] not in denied:return 'different_valid_or_unknown'
    return 'replace' if approved else 'withdraw'
def ownership(db):
    # Set up this exercise's local, explicitly unconsumed staging area.
    con=sqlite3.connect(db)
    try:
        with con:
            con.execute('CREATE TABLE claims(job INTEGER PRIMARY KEY,candidate INTEGER NOT NULL)')
            con.execute('CREATE TABLE history(job INTEGER,candidate INTEGER,reason TEXT NOT NULL)')
    finally:con.close()
def reconcile(db,job,approved,denied):
    """Only for these local, still-pending tickets. One authoritative decision per job."""
    con=sqlite3.connect(Path(db).resolve().as_uri()+'?mode=rw',uri=True,timeout=8.0)
    try:
        with con:
            con.execute('BEGIN IMMEDIATE')
            def read(t):
                return [i for i, in con.execute('SELECT candidate FROM '+t+' WHERE job=? ORDER BY rowid',(job,))]
            rows=read('tickets');log=read('receipt')
            claimed=read('claims')
            op=plan(approved,rows,log,denied,pending=not claimed)
            if op in ('replace','withdraw'):
                if claimed or rows!=log or rows[0]not in denied:raise ValueError('Cannot replace this ticket')
                con.execute('INSERT INTO history VALUES(?,?,?)',(job,rows[0],op))
                for table in ('tickets','receipt'):
                    changed=con.execute('DELETE FROM '+table+' WHERE job=? AND candidate=?',(job,rows[0])).rowcount
                    if changed!=1:raise RuntimeError('Rows changed during reconciliation')
            if op in ('insert','replace'):
                if claimed or approved in denied:raise ValueError('Inconsistent approval')
                for table in ('tickets','receipt'):con.execute('INSERT INTO '+table+' VALUES (?,?)',(job,approved))
            if op in ('insert','replace','withdraw','empty','same'):
                target=[approved]if approved else[]
                if read('tickets')!=target or read('receipt')!=target:raise RuntimeError('Queue readback failed')
            return op
    finally:con.close()

def test():
    assert plan(1,[1],[1],pending=True)=='same'
    assert plan(1,[2],[2],(2,),pending=True)=='replace'
    assert plan(1,[2],[2],(2,),pending=False)=='already_claimed'
    assert plan(1,[2],[2],(),pending=True)=='different_valid_or_unknown'
    assert plan(0,[2],[2],(2,),pending=True)=='withdraw'
    assert plan(1,[2],[],(2,),pending=True)=='audit'
    assert plan(0,None,None)=='unknown'
    assert plan(1,[],[],pending=True)=='insert'
    print('Recovery conditions verified.')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use a normal Python interpreter with assertions enabled.')
    test()

