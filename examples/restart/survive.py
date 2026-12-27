# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Local crash experiment. Only short-lived children exit before the commit marker.
No live inference, credentials or external writes. No access to anyone's actual queues.
"""
from pathlib import Path
from contextlib import nullcontext,contextmanager
from types import SimpleNamespace
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import os,sys,tempfile,sqlite3,subprocess,json,asyncio,collections,time
here=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(here),str(here/'app')]
from verify import load,design,sha
from recorder import setup,isolate,decode
import direct,transport,repaired
CUT=78
def record(n):
    order,jobs,reports=design()
    assert n in [t['seq']for t in order]
    job=jobs[n//2];r=load(here/'runs'/f'{n}.json')
    card={k:job[k]for k in ('title','number','key','flip')}
    card['views']=[dict(full=h,delta=h)for h in job['hashes']]
    def validate(choice):return reports[card['key']][choice-1]['resolved']
    return r,card,validate
async def worker(n,policy):
    # Only invoked in a brand new child working directory created by the parent.
    dest=Path.cwd().resolve()
    if str(dest)!=os.environ.get('SINGLE_REVIEW_DIR') or list(dest.iterdir()):raise RuntimeError('A disposable worker directory is required')
    isolate()
    r,card,grade=record(n)
    sink=setup()
    assert policy in ('key','after')
    module=direct if policy=='key'else repaired
    def interrupt(op,*args,**kwargs):
        if op=='handoff.'+policy:
            # The measured code calls measure only after a successful insert,
            # the same-transaction receipt, commit and connection close.
            os._exit(CUT)
        return original(op,*args,**kwargs)
    original=module.measure
    # Retain the three temporary files for the parent's independent connection.
    with patch.object(module,'tempfile',SimpleNamespace(TemporaryDirectory=lambda:nullcontext(dest))),\
         patch.object(module,'measure',interrupt),patch.object(transport,'review',module.review):
        got,events=await transport.solve(card,n%2,sink,grade,record={**r,'input':[]})
        assert not got['db'][policy] and got['result']==r['result']
        assert not any(decode(x)['sentry.op']=='handoff.'+policy for x in events)
def crash(folder,n,policy):
    start=time.monotonic()
    child=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(here/'survive.py'),'--worker',str(n),policy],
        cwd=folder,env={**os.environ,'SINGLE_REVIEW_DIR':str(folder.resolve())},
        stdin=subprocess.DEVNULL,capture_output=True,timeout=90,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if child.returncode not in (CUT,0):raise RuntimeError((child.returncode,child.stderr.decode('utf8','replace')[-484:]))
    assert not child.stdout
    return dict(cut=child.returncode==CUT,code=child.returncode,elapsed=round(time.monotonic()-start,4))
def inspect(db,n):
    a=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        a.execute('BEGIN')
        def get(t):return [r[0]for r in a.execute('SELECT candidate FROM '+t+' WHERE job=? ORDER BY rowid',(n,))]
        return get('tickets'),get('receipt')
    finally:a.close()
def attempt(db,n,v):
    # Same job, same final payload on both files. No call for a hold.
    if not v:return None
    with patch.object(direct,'measure',lambda *a,**k:nullcontext()):
        return direct.enqueue(db,n,'after',v)
def run(n,policy):
    r,_,_=record(n)
    with tempfile.TemporaryDirectory(prefix='ticket-')as folder:
        root=Path(folder).resolve()
        state=crash(root,n,policy)
        db=root/(policy+'.sqlite')
        # First issue the retry with no information about what the previous process wrote.
        retry=attempt(db,n,r['result'])
        tickets,receipt=inspect(db,n)
        assert receipt==tickets==r['db'][policy],(n,policy,tickets)
        assert state['cut']==bool(r['db'][policy])
        return dict(sequence=n,mode=policy,accepted=r['result'],inserted=retry,stored=tickets,receipt=receipt,
                    matches=tickets==r['db']['after'],prior_exit=state['code'])
def main():
    import argparse
    cmd=argparse.ArgumentParser()
    cmd.add_argument('--all',action='store_true')
    cmd.add_argument('--extension',action='store_true')
    cmd.add_argument('--out',type=Path)
    opt=cmd.parse_args()
    group='extension'if opt.extension else'paired'
    ids=[z['seq']for z in design()[0]if z['set']==group]if opt.all or opt.extension else [66066]
    inputs=[(n,k)for n in ids for k in ('key','after')]
    with ThreadPoolExecutor(max_workers=3)as pool:
        rows=list(pool.map(lambda v:run(*v),inputs))
    print('Workers',len(rows),'exits after commit',sum(v['prior_exit']==CUT for v in rows))
    for mode in ('key','after'):
        part=[v for v in rows if v['mode']==mode]
        print('Prior policy',mode,'| unchanged inserts',sum(q['inserted']is False for q in part),
              '| mismatches',sum(not q['matches'] for q in part))
    if len(ids)==1:
        for row in rows:print(row)
    if opt.out:
        with opt.out.open('x',encoding='utf8')as h:json.dump(rows,h,sort_keys=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if len(sys.argv)==4 and sys.argv[1]=='--worker':
        asyncio.run(worker(int(sys.argv[2]),sys.argv[3]))
    else:main()

