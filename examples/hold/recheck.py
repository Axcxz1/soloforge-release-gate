# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Compare the actual early keyed queue and late-only code using identical recorded replies.
The in-memory transport observes the separate read-only connection. No traffic or uploads.
"""
from pathlib import Path
import asyncio,sys,collections
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'app'));sys.path.insert(1,str(here))
sys.dont_write_bytecode=True
from verify import design,load,sha
from recorder import sdk,setup,isolate,decode
from receipt import readback
import transport,direct,repaired
async def check(capture=None,folder=None):
    isolate()
    sink=setup()
    order,jobs,reference=design()
    totals=collections.Counter();runs=[];matched=0
    for spec in order:
        if spec['set']!='paired':continue
        n=spec['seq'];job=jobs[n//2];r=load(here/'runs'/f'{n}.json')
        if folder:
            card=load(folder/f"{job['number']}.json")
            assert sha({k:v for k,v in card.items()if k not in ('number','flip')})==job['view']
        else:
            card={k:job[k]for k in ('title','number','key','flip')}
            card['views']=[dict(full=h,delta=h)for h in job['hashes']]
        def grader(t):return reference[job['key']][t-1]['resolved']
        for code,mode,policy in ((direct,'key','early_key'),(repaired,'after','after_approval')):
            original=code.resolve_markers
            observed=[]
            def on_read(db):
                if db.stem!=mode:return original(db)
                items,log,verdict=readback(r['result'],lambda:original(db),policy,sdk=sdk)
                observed.append((verdict,items))
                return items,log
            with patch.object(code,'resolve_markers',on_read),patch.object(transport,'review',code.review):
                got,spans=await transport.solve(card,r['order'],sink,grader,record=r if folder else {**r,'input':[]})
            for key in ('result','actions','responses','checks','nominees','positions'):
                assert got[key]==r[key]
            if folder:
                assert got['input']==r['input']
                matched+=len(got['input'])
            if mode=='after':assert got['db']['inside']==got['db']['key']==[]
            [(verdict,items)]=observed
            assert items==r['db'][mode]==got['db'][mode]
            [note]=[s for s in spans if decode(s)['sentry.op']=='handoff.readback']
            meta=decode(note)
            assert meta['check.expected']==got['result']
            assert meta['check.policy']==policy and meta['check.delivery']==verdict
            assert meta['check.sequence']==n and meta['gate.mode']=='replay'
            assert note.get('is_segment') and not note.get('parent_span_id')
            totals[policy,verdict]+=1
            if capture:capture(n,policy,note)
            runs.append((n,policy,verdict))
    assert len(runs)==64
    for (policy,verdict),n in sorted(totals.items()):print(f'{policy:<17} {verdict:<16} {n:>2}')
    print('Matched every model reply, validation and final decision across both versions.')
    if matched:print('Normalized model requests verified',matched)
    return runs
if __name__=='__main__':asyncio.run(check())
