"""Live code review, with three isolated SQLite policies following one model path.
Never run any supplied patch. No proposal leaves its temporary databases.
"""
from pathlib import Path
import sys,json,os,asyncio,sqlite3,tempfile,collections,time
from typing import Literal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pickup_db import Reader,validate as validate_delivery
from recorder import sdk,setup,decode,put,digest
from output_check import OutputSteps,body,measure
from pydantic_ai import Agent,Tool,ToolOutput,ModelRetry,UsageLimits
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.usage import RequestUsage
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.exceptions import UnexpectedModelBehavior,UsageLimitExceeded
from dataclasses import replace
import copy,httpx2
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from openai import AsyncOpenAI
MODEL='qwen3.8-flash-next-gyro-gyro-l'

ROLE="""You have one review ticket and two proposed fixes for the same Python issue. Select one that looks likely to pass the complete project evaluation, or hold if neither meets the task. First read the pair. Choose read_full for context and edits, read_delta for changed lines. Use concrete functionality, not display position. A and B are arbitrary positions. Do not invent test results. Nominate A or B, or HOLD if neither appears sound. If the evaluator returns a rejection, consider the remaining patch. Explain its relevant behavior in at most 20 words. Review only. Never run the code."""
POLICIES=('inside','key','after')
def statements(view,swapped):
    a,b=view['views']
    return (b,a)if swapped else(a,b)
def channel(label,swapped):
    if label=='HOLD':return 0
    return 1+('AB'.index(label)^int(swapped))
def resolve_markers(db):
    link=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
    try:
        return [n for n, in link.execute('SELECT candidate FROM tickets ORDER BY rowid')],[n for n, in link.execute('SELECT candidate FROM receipt ORDER BY rowid')]
    finally:link.close()
class Menu(AbstractCapability):
    def __init__(self,pick,used):
        super().__init__();self.pick=pick;self.used=used
    def get_model_settings(self):
        return {'extra_body':{'tool_choice':'required','chat_template_kwargs':{'enable_thinking':False}}}
    async def prepare_tools(self,ctx,tools):return tools if not self.pick else []
    async def prepare_output_tools(self,ctx,tools):
        if not self.pick:return []
        if not self.used:return tools
        revised=[]
        for td in tools:
            schema=copy.deepcopy(td.parameters_json_schema)
            choices=schema['properties']['candidate']
            choices['enum']=[v for v in choices['enum']if v not in self.used]
            revised.append(replace(td,parameters_json_schema=schema))
        return revised
def cold_schema(job,policy):
    con=sqlite3.connect(job)
    try:
        con.execute('PRAGMA synchronous=FULL')
        con.execute('CREATE TABLE tickets(job INTEGER '+(''if policy=='inside'else'UNIQUE')+',candidate INTEGER NOT NULL)')
        con.execute('CREATE TABLE receipt(job INTEGER,candidate INTEGER NOT NULL)')
        con.commit()
    finally:con.close()
def enqueue(db,job,mode,num):
    client=sqlite3.connect(db)
    try:
        with client:
            op='INSERT INTO'if mode=='inside'else'INSERT OR IGNORE INTO'
            saved=client.execute(op+' tickets(job,candidate) VALUES (?,?)',(job,num)).rowcount==1
            if saved:client.execute('INSERT INTO receipt(job,candidate) VALUES (?,?)',(job,num))
    finally:client.close()
    if saved:
        with measure('handoff.'+mode,'Ticket committed',lane=num):pass
    return saved
async def review(card,flip,sink,grader,engine,responses,*,observe=True,active=False,schedule='clock'):
    job=card['number'];review_id=job*2+flip;run_id=review_id+200000
    orientation=bool(card['flip'])^bool(flip)
    clock=time.monotonic()
    orders=[];shown=[];picks=[];checks=[];calls=[];result=None;seen=set();receipts={m:[]for m in POLICIES}
    sink.labels={'gate.scenario':'window-direct','gate.mode':'live'if active else'replay','gate.variant':'reversed'if flip else'first',
                 'check.job':job,'check.sequence':run_id}
    with tempfile.TemporaryDirectory()as temp:
        channels={m:Path(temp).resolve()/(m+'.sqlite')for m in POLICIES}
        for m,path in channels.items():cold_schema(path,m)
        def record(mode,n):
            if enqueue(channels[mode],review_id,mode,n):receipts[mode].append(n)
        async def read_pair(format:Literal['full','delta'])->str:
            """Read both candidate patches with full hunk context or just changed lines."""
            assert not shown
            a,b=statements(card,orientation)
            shown.append(format);calls.append(['read_pair',format])
            return 'A\n'+a[format]+'\n\nB\n'+b[format]
        async def nominate(candidate:Literal['A','B','HOLD'],reason:str)->dict:
            """Nominate the single best eligible patch or hold."""
            assert len(shown)==1 and len(picks)<2
            v=channel(candidate,orientation)
            picks.append(v);orders.append(candidate);calls.append(['nominate',candidate])
            if v:
                record('inside',v);record('key',v)
                downstream.write(v)
            return dict(id=v,display=candidate)
        app=Agent(engine,name='Native patch review',instructions=ROLE,
            tools=[Tool(read_pair,sequential=True)],
            output_type=ToolOutput(body(nominate)if observe else nominate,name='nominate',strict=True,sequential=True),
            retries=1,capabilities=[Menu(shown,seen)]+([OutputSteps()]if observe else []))
        @app.output_validator
        def validate(raw:dict)->dict:
            n=raw['id']
            if not n:return raw
            # Exactly two candidates. The published eligibility rule is exhaustive.
            # Keep an explicit hold. No model call is needed for a lone alternative.
            for candidate in (n, 3-n):
                decision=grader(candidate)
                checks.append([candidate,decision])
                with sdk.start_span(name='Check archived outcome',attributes={'sentry.op':'handoff.validate','check.picked':candidate,'check.passed':int(decision)}):
                    if decision:
                        return dict(id=candidate,display='AB'[(candidate-1)^int(orientation)])
            return dict(id=0,display='HOLD')
        with sdk.new_scope()as scope:
            scope.set_new_propagation_context()
            scope.set_conversation_id('window-direct-'+str(run_id))
            with sdk.start_span(name='Check delivery',attributes={'sentry.op':'check.review'})as top, Reader(Path(temp),sink,schedule) as downstream:
                try:
                    returned=await app.run('Read the pair first. Issue title: '+card['title'],
                        model_settings={'temperature':0.0,'parallel_tool_calls':False,'max_tokens':190,
                         'extra_body':{'chat_template_kwargs':{'enable_thinking':False},'tool_choice':'required'}},
                        usage_limits=UsageLimits(request_limit=3))
                    result=returned.output['id']
                    usage=returned.usage.total_tokens
                    assert usage==sum(z['usage'][0]+z['usage'][1]for z in responses)
                except (UnexpectedModelBehavior,UsageLimitExceeded):
                    if len(checks)!=2 or any(passed for n,passed in checks):raise
                    result=0
                if result:record('after',result)
                audit=downstream.finish(result);validate_delivery(audit)
                top.set_attributes({'check.result':result,'check.intents':len(picks),'check.full':int(shown[0]=='full')})
        sqlite={}
        for k,path in channels.items():
            stored,log=resolve_markers(path)
            assert stored==log==receipts[k]
            sqlite[k]=stored
    sdk.flush(timeout=3);frames,sink.items=sink.items,[]
    assert 1<=len(responses)<=3
    ms=round((time.monotonic()-clock)*1000,3)
    facts=dict(run=run_id,pickup=audit,number=job,sequence=review_id,order=flip,start=int(orientation),actions=calls,format=shown[0],positions=orders,
        nominees=picks,checks=checks,result=result,db=sqlite,ms=ms,live=active,responses=responses)
    return facts,frames
