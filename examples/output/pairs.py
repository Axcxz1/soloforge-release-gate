"""Retrospective policy replay on two existing panels. See METHOD.md.
No code from either maintenance archive is executed. Recorded answers are plain data.
The public mode builds one isolated local conversation per recorded choice using a tiny
prompt instead of publishing third-party diffs. The private cross-check verifies the exact
original requests. Results refer to integer slots in one test fixture.
"""
from pathlib import Path
import sys,json,os,tempfile,sqlite3,asyncio,collections
from typing import Literal
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))
from recorder import *
from output_check import OutputSteps,body,measure
from pydantic_ai import Agent,ToolOutput,ModelRetry
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import RequestUsage
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.exceptions import UnexpectedModelBehavior,UsageLimitExceeded
from lane import copy_ack,lookup,POLICIES,summarize
def read(p):return json.loads(p.read_bytes())
def positions(choice,reverse):
    assert choice in ('A','B','BOTH','HOLD')
    return {'HOLD':'','BOTH':'AB','A':'B'if reverse else'A','B':'A'if reverse else'B'}[choice]
def number(versions):
    return sum(1 if v=='A'else 2 for v in set(versions))
def select(bundle,outcomes):
    return bool(bundle)and all(v in outcomes for v in bundle)
def build_panel(kit,kind):
    subset=kit/kind
    census={v['key']:v for v in read(kit/'archive/comparison.json')}
    seal=read(subset/'sealed.json')['items']
    cases=read(subset/'result.json')['cases']
    assert set(seal)=={str(x['number'])for x in cases}
    for case in cases:
        num=case['number'];file=subset/'live'/f'{num}.json'
        assert digest(file.read_bytes())==seal[str(num)]
        rec=read(file);assert rec['live']
        row=census[case['key']]
        assert row['listed']==row['resolved'] and row['targets'][0]==[1,1]
        # The external records and listed resolutions must agree. Never look at an LLM rationale to grade it.
        winners=''.join(k for k,flag in zip('AB',row['resolved'])if flag)
        assert positions(case['truth'],False)==winners
        paths={}
        for j,step in enumerate(rec['steps']):
            label=step['role'];assert step['id']==j
            ans=rec['responses'][j]
            [msg]=ans['calls']
            values=json.loads(msg['arguments'])
            assert step['decision']==values and msg['name']=='decide'
            conversion=bool(case['first'])^(label=='second')
            effective=positions(values['recommend'],conversion)
            paths[label]={'flip':conversion,'wire':values,'effective':effective,'usage':ans['usage'],
                          'arguments':msg['arguments'],'payload':rec['payloads'][j],'stop':ans['stop']}
        assert paths['first']['payload']==paths['again']['payload']
        assert all(paths[k]['effective']==positions(v,False)for k,v in zip(('first','second','again'),[*rec['outcome']['mapped'],rec['outcome']['repeat']]))
        yield dict(panel=kind,job=num,name=case['key'],offers=paths,truth=winners,source=seal[str(num)])
def schedule(case,second):
    # A second, independent review is consulted only after no eligible recommendation.
    # It was recorded beforehand. It is not feedback or a fresh retry.
    first=case['offers']['first']['effective']
    return ['first']if select(first,case['truth'])else ['first',second]
def reference(case,second):
    for k in ('first',second):
        label=case['offers'][k]['effective']
        if select(label,case['truth']):return label
    return ''
def read_queue(db):
    con=sqlite3.connect(db)
    try:return [lane for (lane,)in con.execute('SELECT lane FROM work ORDER BY rowid')]
    finally:con.close()
def judge(rows,truth,expected):
    correct=expected and expected in rows
    return dict(exact=int(rows==([expected]if expected else[])),
       unwanted=sum(not select(candidate,truth)for candidate in rows),
       lost=int(bool(expected)and not correct),
       accepted=int(bool(correct)),held=int(not expected),
       row_count_wrong=int(len(rows)!=int(bool(expected))))
async def exercise(case,which,mode,temp,session,adapter=None,instrument=True):
    db=Path(temp)/'jobs.sqlite'
    c=sqlite3.connect(db);c.execute("CREATE TABLE work(job TEXT "+('UNIQUE'if mode!='inside'else'')+', lane TEXT NOT NULL)');c.close()
    receipts=[];picks=[];payloads=[];finalist='';raw_labels=[];used=0
    def send(proposal):
        updated=copy_ack(db,str(case['job']),proposal,mode!='inside')
        if updated:
            receipts.append(proposal)
            with measure('queue.add','Queue committed',lane=number(proposal)):pass
    session.labels={'gate.scenario':'output-pair','gate.mode':'replay','gate.variant':mode,'check.panel':case['panel'],
                    'check.order':which,'check.job':case['job']}
    with sdk.new_scope() as scope:
        scope.set_new_propagation_context()
        scope.set_conversation_id('checks-'+str(case['job'])+'-'+mode+'-'+which)
        with sdk.start_span(name='Review patch suggestions',attributes={'sentry.op':'check.review'})as root:
            for role in ('first',which):
                note=case['offers'][role]
                def decide(recommend:Literal['A','B','BOTH','HOLD'],reason:str)->dict:
                    """File which proposals you would accept, with one short reason."""
                    active=positions(recommend,note['flip'])
                    picks.append(active);raw_labels.append(recommend)
                    if mode!='after'and active:send(active)
                    return dict(recommend=recommend,reason=reason)
                def verify(value:dict)->dict:
                    assert value==note['wire']
                    approved=positions(value['recommend'],note['flip'])
                    if not select(approved,case['truth']):raise ModelRetry('No eligible recommendation in this review.')
                    return value
                runner=body(decide)if instrument else decide
                caps=[OutputSteps()]if instrument else []
                if adapter is None:
                    async def recorded(messages,info):
                        payloads.append(note['payload'])
                        ti,to,_=note['usage']
                        return ModelResponse(parts=[ToolCallPart('decide',note['arguments'],'call-1')],
                            usage=RequestUsage(input_tokens=ti,output_tokens=to))
                    agent=Agent(FunctionModel(recorded,model_name='recorded-decision'),name='Two edits',capabilities=caps,
                        retries=0,output_type=ToolOutput(runner,name='decide',strict=True,sequential=True))
                    agent.output_validator(verify)
                    try:answer=(await agent.run('Run the recorded choice for this maintenance case.')).output
                    except UnexpectedModelBehavior:answer=None
                else:
                    answer=await adapter(case,role,runner,caps,verify,payloads)
                assert len(picks)==len(payloads)
                if answer is not None:
                    finalist=positions(answer['recommend'],note['flip'])
                    if mode=='after'and finalist:send(finalist)
                    break
            root.set_attributes({'check.intents':len(picks),'check.result':number(finalist)})
    sdk.flush(timeout=3)
    frames,session.items=session.items,[]
    written=read_queue(db)
    assert written==receipts, 'independent database read disagreed'
    spec=reference(case,which)
    assert spec==finalist and payloads==[case['offers'][k]['payload']for k in schedule(case,which)]
    totals=summarize(frames)
    if instrument:assert totals['bodies']==totals['process']==totals['chats']==len(picks)
    assert totals['writes']==len(written) and totals['native']==0
    assert totals['tokens']==sum(sum(case['offers'][j]['usage'][:2])for j in schedule(case,which))
    return dict(id=case['job'],name=case['name'],panel=case['panel'],order=which,mode=mode,source=case['source'],
        raw=raw_labels,mapped=picks,eligible=case['truth'],accepted=finalist,payloads=payloads,written=written,
        score=judge(written,case['truth'],spec),totals=totals),frames

async def run(kit,destination=None,adapter=None,*,focus=None,include_controls=True):
    isolate();session=setup();report=[]
    for k in ('contrast','transfer'):
        for case in build_panel(kit,k):
            if focus and case['job']not in focus:continue
            for order in ('second','again'):
                group=[]
                for mode in POLICIES:
                    checked=[]
                    for instrument in ((False,True)if include_controls else (True,)):
                        with tempfile.TemporaryDirectory()as box:
                            rec,frames=await exercise(case,order,mode,box,session,adapter,instrument)
                        checked.append({**rec,'totals':{k:v for k,v in rec['totals'].items()if k not in ('bodies','process','declined')}})
                    assert checked[0]==checked[-1]
                    group.append({key:rec[key] for key in ['raw','mapped','accepted','payloads']})
                    report.append(rec)
                    if destination is not None:
                        put(destination/f"{case['job']}-{order}-{mode}.frames.json",frames)
                assert group[0]==group[1]==group[2]
    if destination is not None:put(destination/'cases.json',report)
    for order in ('second','again'):
        for mode in POLICIES:
            group=[t for t in report if t['mode']==mode and t['order']==order]
            if group:print(order,mode,len(group),dict(sum((collections.Counter(q['score'])for q in group),collections.Counter())),flush=True)
    return report
if __name__=='__main__':asyncio.run(run(Path(sys.argv[1]),Path(sys.argv[2])if len(sys.argv)>2 else None))

