# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "openai==3.76.1", "httpx2==2.18.2", "pydantic==2.14.4"]
# ///
"""Does the AI-only call graph identify a rejected write?
Run the same recorded OpenAI-compatible responses with three validation and write orders.
No online traffic. No artificial model usage is uploaded.
"""
import sys,asyncio,sqlite3,json,tempfile,collections
from pathlib import Path
from typing import Literal
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here/'app')];sys.dont_write_bytecode=True
from recorder import sdk,setup,decode,isolate
from direct import ROLE,Menu,channel,statements
from output_check import OutputSteps,body
from pydantic_ai import Agent,Tool,ToolOutput,ModelRetry,UsageLimits
from pydantic_ai.exceptions import UnexpectedModelBehavior
from verify import design,load,sha
import transport

def entries(rows):
    by={x['span_id']:x for x in rows}
    # Order by edges and observed fields, not start times. A parent and a child
    # can share a timestamp. This graph comparison excludes clocks and random IDs.
    children=collections.defaultdict(list)
    for e in rows:
        if decode(e).get('sentry.op','').startswith(('gen_ai.','output.')):
            children[e.get('parent_span_id')].append(e)
    def encode(row):
        fields=decode(row)
        body={k:v for k,v in fields.items()if k.startswith(('gen_ai.','out.'))}
        info=dict(op=fields['sentry.op'],name=row['name'],status=row['status'],fields=body)
        inner=[encode(v)for v in children[row['span_id']]]
        info['children']=sorted(inner,key=lambda v:json.dumps(v,sort_keys=True))
        return info
    roots=[v for e in children.values()for v in e if v.get('parent_span_id')not in by]
    assert len(roots)==1
    result=[encode(roots[0])]
    assert json.dumps(result).count('"op":')==sum(len(z)for z in children.values())
    return result
async def compare(n,when,watch,source=None):
    r=load(here/'runs'/f'{n}.json');_,jobs,labels=design();meta=jobs[n//2]
    if source:
        card=load(source/f"{n//2}.json")
        assert sha({k:v for k,v in card.items()if k not in ('number','flip')})==meta['view']
        assert card['flip']==meta['flip']and card['number']==meta['number']
    else:
        card={k:meta[k]for k in ('title','number','flip','key')}
        card['views']=[dict(full=h,delta=h)for h in meta['hashes']]
    def evaluate(n):return labels[meta['key']][n-1]['resolved']
    async def app(card,flip,sink,grader,engine,replies,*,observe,active):
        assert not active and observe==watch
        seen=set();reads=[];choices=[];checks=[]
        swapped=bool(card['flip'])^bool(flip)
        db=Path(temp)/'tickets.sqlite'
        with sqlite3.connect(db)as con:con.execute('CREATE TABLE tickets(job INTEGER UNIQUE,candidate INTEGER)')
        con.close()
        def validate(pick,display):
            if not pick:return
            ok=grader(pick)
            checks.append([pick,ok])
            if not ok:
                seen.add(display)
                raise ModelRetry('This nomination failed its recorded checks. Review the remaining option or return HOLD.')
        async def read_pair(format:Literal['full','delta'])->str:
            """Read both candidate patches with full hunk context or just changed lines."""
            a,b=statements(card,swapped);reads.append(format)
            return 'A\n'+a[format]+'\n\nB\n'+b[format]
        async def nominate(candidate:Literal['A','B','HOLD'],reason:str)->dict:
            """Nominate the single best eligible patch or hold."""
            pick=channel(candidate,swapped);choices.append(pick)
            if when=='before':validate(pick,candidate)
            if pick and when!='late':
                with sqlite3.connect(db)as c:c.execute('INSERT OR IGNORE INTO tickets VALUES (?,?)',(n,pick))
                c.close()
            return dict(id=pick,display=candidate)
        agent=Agent(engine,name='Native patch review',instructions=ROLE,
            tools=[Tool(read_pair,sequential=True)],
            output_type=ToolOutput(body(nominate)if watch else nominate,name='nominate',strict=True,sequential=True),
            retries=1,capabilities=[Menu(reads,seen)]+([OutputSteps()]if watch else []))
        @agent.output_validator
        def decision(raw:dict)->dict:
            if when!='before':validate(raw['id'], raw['display'])
            return raw
        with sdk.new_scope() as scope:
            scope.set_new_propagation_context()
            try:
                returned=await agent.run('Read the pair first. Issue title: '+card['title'],
                    model_settings={'temperature':0.0,'parallel_tool_calls':False,'max_tokens':190,
                        'extra_body':{'chat_template_kwargs':{'enable_thinking':False},'tool_choice':'required'}},
                    usage_limits=UsageLimits(request_limit=3))
                result=returned.output['id']
            except UnexpectedModelBehavior:
                if len(checks)!=2 or any(ok for code,ok in checks):raise
                result=0
        if when=='late'and result:
            with sqlite3.connect(db)as c:c.execute('INSERT OR IGNORE INTO tickets VALUES (?,?)',(n,result))
            c.close()
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)as c:
            stored=[value for value, in c.execute('SELECT candidate FROM tickets')]
        c.close()
        sdk.flush(timeout=3);nodes,sink.items=sink.items,[]
        return dict(accepted=result,stored=stored,picks=choices,checks=checks,answers=replies),nodes
    with tempfile.TemporaryDirectory()as temp,patch.object(transport,'review',app):
        f,sp=await transport.solve(card,n%2,collector,evaluate,record={**r,'input':[]},watch=watch)
    assert f['answers']==r['responses'] and f['accepted']==r['result']
    assert f['picks']==r['nominees'] and f['checks']==r['checks']
    assert f['stored']==r['db']['key'if when=='after'else'after']
    return dict(side=when,watch=watch,events=entries(sp),inputs=f['input'],same_live=f['input']==r['input']if source else None,
                result=f['accepted'],rows=f['stored'],case=n)
async def batch(ids,source=None):
    global collector
    isolate();collector=setup();groups=[]
    for n in ids:
        variants=[]
        for watch in (False,True):
            for side in ('before','after','late'):
                variants.append(await compare(n,side,watch,source))
        a,b,late,c,d,observed_late=variants
        assert all(z['result']==a['result']for z in variants)
        assert a['rows']==c['rows']==late['rows']==observed_late['rows']
        assert b['rows']==d['rows']
        assert all(z['inputs']==a['inputs']for z in variants)
        if source:assert all(z['same_live']for z in variants)
        normal=a['events']==b['events']==late['events']
        alerts=d['events']==observed_late['events']
        print(n,'early and repaired rows',b['rows'],late['rows'],'AI graphs equal',normal,
              'same body and validator graph after fix',alerts,'same inputs',True,flush=True)
        groups.append(variants)
    return groups
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    import argparse
    args=argparse.ArgumentParser()
    args.add_argument('--source-directory',type=Path)
    args.add_argument('--all',action='store_true')
    args.add_argument('--extension',action='store_true')
    args.add_argument('--save',type=Path)
    args=args.parse_args()
    ids=[x['seq']for x in design()[0]if x['set']==('extension'if args.extension else'paired')]if args.all or args.extension else[66066]
    results=asyncio.run(batch(ids,args.source_directory))
    if len(results)==1:
        def compact(events):
            return [(v['op'],v['status'],compact(v['children'])) for v in events]
        for i in [0,3,4,5]:
            row=results[0][i]
            print(row['side'],'hooks',row['watch'],compact(row['events']))
    if args.save:
        with args.save.open('x',encoding='utf8')as f:json.dump(results,f,ensure_ascii=True,sort_keys=True)

