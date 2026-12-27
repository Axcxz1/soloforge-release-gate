"""Independent controls for recovery.py. Uses only Python and temporary files."""
from pathlib import Path
import sqlite3,sys,tempfile,json,collections,threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
import recovery
def fresh(filename):
    con=sqlite3.connect(filename)
    try:
        con.execute('CREATE TABLE tickets(job INTEGER UNIQUE,candidate INTEGER NOT NULL)')
        con.execute('CREATE TABLE receipt(job INTEGER,candidate INTEGER NOT NULL)')
        con.commit()
    finally:con.close()
    recovery.ownership(filename)
def stage(f,prior,claimed=False,ack=True):
    if prior is None:return
    con=sqlite3.connect(f)
    try:
        with con:
            con.execute('INSERT INTO tickets VALUES (?,?)',(17,prior))
            if ack:con.execute('INSERT INTO receipt VALUES (?,?)',(17,prior))
            if claimed:con.execute('INSERT INTO claims VALUES (?,?)',(17,prior))
    finally:con.close()
def physical(f):
    c=sqlite3.connect(f.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        c.execute('BEGIN')
        return {k:[n for n, in c.execute('SELECT candidate FROM '+k+' WHERE job=17 ORDER BY rowid')]
                for k in ['tickets','receipt','claims','history']}
    finally:c.close()
def parallel(f,values,denied):
    barrier=threading.Barrier(len(values),timeout=18)
    def deliver(item):
        barrier.wait()
        return recovery.reconcile(f,17,item,denied)
    with ThreadPoolExecutor(len(values))as pool:return sorted(pool.map(deliver,values))
def claim(f):
    c=sqlite3.connect(f,timeout=12)
    try:
        with c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT candidate FROM tickets WHERE job=17').fetchone()
            if row:
                c.execute('INSERT INTO claims VALUES (?,?)',(17,row[0]))
                return row[0]
            return 0
    finally:c.close()
def exercise():
    out={}
    # Ordinary successes are as important as conflict detection.
    for tag,prior,next_,denied,ack,claimed,status,target,prior_history in [
        ('first write',None,2,(),True,False,['insert','same','same','same'],[2],[]),
        ('ack lost',1,1,(),True,False,['same']*4,[1],[]),
        ('prior denied',2,1,(2,),True,False,['replace','same','same','same'],[1],[2]),
        ('both denied',2,0,(1,2),True,False,['withdraw','empty','empty','empty'],[],[2]),
        ('prior claimed',2,1,(2,),True,True,['already_claimed']*4,[2],[]),
        ('hold after claim',2,0,(1,2),True,True,['already_claimed']*4,[2],[]),
        ('both eligible',2,1,(),True,False,['different_valid_or_unknown']*4,[2],[]),
        ('missing receipt',2,1,(2,),False,False,['audit']*4,[2],[]),
        ('already empty',None,0,(),True,False,['empty']*4,[],[])]:
        with tempfile.TemporaryDirectory()as d:
            f=Path(d)/'queue.sqlite';fresh(f);stage(f,prior,claimed=claimed,ack=ack)
            calls=parallel(f,[next_]*4,denied)
            assert calls==sorted(status), (tag,calls)
            seen=physical(f)
            assert seen['tickets']==target and seen['history']==prior_history
            assert seen['claims']==([prior]if claimed else[])
            assert seen['receipt']==(target if ack else[])
            out[tag]=dict(calls=calls,rows=seen)
    with tempfile.TemporaryDirectory()as d:
        f=Path(d)/'queue.sqlite';fresh(f)
        calls=parallel(f,[1,2,1,2],())
        row=physical(f)
        assert calls==sorted(['insert','same','different_valid_or_unknown','different_valid_or_unknown'])
        assert len(row['tickets'])==1 and row['tickets']==row['receipt'] and not row['history']
        out['two distinct decisions']=dict(calls=calls,rows=row)
    # Local fault simulation. An interrupted transaction rolls back the quarantine too.
    with tempfile.TemporaryDirectory()as d:
        f=Path(d)/'queue.sqlite';fresh(f);stage(f,2)
        conn=sqlite3.connect(f)
        try:
            with conn:conn.execute("CREATE TRIGGER cancel_stage BEFORE INSERT ON tickets BEGIN SELECT RAISE(ABORT,'exercise'); END")
            before=physical(f)
            try:recovery.reconcile(f,17,1,[2])
            except sqlite3.IntegrityError as e:assert str(e)=='exercise'
            else:raise AssertionError('Missing fault')
            assert physical(f)==before
            with conn:conn.execute('DROP TRIGGER cancel_stage')
            assert recovery.reconcile(f,17,1,[2])=='replace'
            after=physical(f)
            assert after==dict(tickets=[1],receipt=[1],history=[2],claims=[])
            out['local rollback and retry']=dict(before=before,after=after)
        finally:conn.close()
    # A claim that has already occurred is an effect we cannot take back.
    for first in (True,False):
        with tempfile.TemporaryDirectory()as d:
            f=Path(d)/'queue.sqlite';fresh(f);stage(f,2)
            if first:seen=claim(f)
            result=recovery.reconcile(f,17,1,[2])
            if not first:seen=claim(f)
            assert (seen,result)==((2,'already_claimed')if first else(1,'replace'))
            assert physical(f)['claims']==physical(f)['tickets']==[seen]
            out['claim first'if first else'repair first']=dict(claimed=seen,action=result)
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    stats=exercise()
    print('Passed',len(stats),'controls with real SQLite files.')
    for k,v in stats.items():print(k,v)

