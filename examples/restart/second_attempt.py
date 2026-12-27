# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Run the two crash windows on the recorded reviews, then reopen real local SQLite files.
A single recorded final judgment is authoritative in both arms. No new inference or network access.
"""
import asyncio,sys,tempfile,time,threading,collections,json,sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
import survive
from survive import record,inspect,crash,CUT,design
from recorder import sdk,setup,decode,isolate
from receipt import classify
from recovery import reconcile,ownership
def current(db,job):
    s=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        return {k:[i for i, in s.execute('SELECT candidate FROM '+k+' WHERE job=? ORDER BY rowid',(job,))]
                 for k in ('tickets','receipt','history','claims')}
    finally:s.close()
def resubmit(db,job,value):
    if not value:return 'held'
    # Same SQL and transaction as app/direct.py, without an application-side success marker.
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=rw',uri=True,timeout=10)
    try:
        with con:
            saved=con.execute('INSERT OR IGNORE INTO tickets(job,candidate) VALUES (?,?)',(job,value)).rowcount
            if saved:con.execute('INSERT INTO receipt(job,candidate) VALUES (?,?)',(job,value))
        return 'inserted'if saved else'ignored'
    finally:con.close()

def replay_one(n,policy,threads):
    r,_,_=record(n)
    with tempfile.TemporaryDirectory(prefix='reopen-')as temp:
        root=Path(temp).resolve()
        action=crash(root,n,policy)
        db=root/(policy+'.sqlite')
        truth=r['result'];denied=[v for v,ok in r['checks']if not ok]
        # The caller gets the same verified final payload after a prior failure.
        # The recovery code does not know which checkpoint the former process reached.
        with sdk.new_scope()as scope:
            scope.set_new_propagation_context()
            with sdk.start_span(name='Reconcile a review',attributes={'sentry.op':'handoff.recover',
                  'check.sequence':n,'check.policy':'early_key'if policy=='key'else'after_approval'}) as span:
                code=resubmit(db,n,truth)
                items,log=inspect(db,n)
                state=classify(truth,items,log)
                # Only after observing actual tickets, set up the local pending-only control.
                ownership(db)
                gate=threading.Barrier(threads,timeout=15)
                def same_decision(_):
                    gate.wait()
                    return reconcile(db,n,truth,denied)
                with ThreadPoolExecutor(max_workers=threads)as race:
                    receipts=sorted(race.map(same_decision,range(threads)))
                fresh=current(db,n)
                result=classify(truth,fresh['tickets'],fresh['receipt'])
                span.set_attributes({'check.attempt':code,'check.delivery':state,'check.outcome':result,
                                     'check.prior':'interrupted' if action['cut']else 'no_write'})
        expected=r['db'][policy]
        assert items==log==expected
        assert action['cut']==bool(expected)
        assert code==('ignored'if truth else'held')
        assert fresh['tickets']==fresh['receipt']==r['db']['after']
        assert fresh['history']==(items if state in ('wrong_patch','ticket_on_hold')else[])
        assert not fresh['claims']
        # A single SQLite row read (ignoring receipts) is enough to classify these two-arm examples.
        equal=items==([truth]if truth else[])
        assert equal==(state in ('correct_patch','empty_hold'))
        changes=[z for z in receipts if z in ('insert','replace','withdraw')]
        assert len(changes)==int(not equal)
        return dict(sequence=n,policy=policy,prior=action['code'],accepted=truth,denied=denied,
                    retry=code,stored=items,log=log,state=state,verdicts=receipts,final=fresh,outcome=result)
def start(ids,*,capture=None,workers=3,threads=4,progress=None):
    isolate();sink=setup()
    sink.labels={'gate.mode':'replay','gate.scenario':'restart'}
    persisted=[]
    work=[(n,p)for n in ids for p in ('key','after')]
    with ThreadPoolExecutor(max_workers=workers)as pool:
        live={pool.submit(replay_one,n,p,threads):(n,p)for n,p in work}
        for future in live:
            value=future.result()
            persisted.append(value)
            if progress:progress(value)
    sdk.flush(timeout=5)
    tree=[x for x in sink.items if decode(x).get('sentry.op')=='handoff.recover']
    attrs=[decode(v)for v in tree]
    lookup={(v['check.sequence'],v['check.policy']):v for v in attrs}
    assert len(tree)==len(lookup)==len(work)
    for v in persisted:
        k=(v['sequence'],'early_key'if v['policy']=='key'else'after_approval')
        assert [lookup[k]['check.'+field]for field in ('attempt','delivery','outcome')]==[v[f]for f in ('retry','state','outcome')]
    if capture:capture(tree)
    return persisted
def summary(rows):
    print('SQLite files',len(rows),'child exits after commit',sum(r['prior']==CUT for r in rows))
    grouped=collections.Counter((r['retry'],r['state'],r['outcome'])for r in rows)
    for k,v in sorted(grouped.items()):print(' | '.join(k),v)
    print('Parallel reconciliation attempts',sum(len(z['verdicts'])for z in rows))
    print('Quarantined prior rows',sum(len(z['final']['history'])for z in rows))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use a normal interpreter')
    allids=[v['seq']for v in design()[0]if v['set']=='paired']
    rows=start(allids if '--all'in sys.argv else [66066])
    summary(rows)
    if '--all'in sys.argv and (survive.here/'restart/results.json').is_file():
        expected=survive.load(survive.here/'restart/results.json')
        assert rows==expected
        print('All restart outcomes and independent reads reproduced.')

