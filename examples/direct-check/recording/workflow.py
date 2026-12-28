"""Live code review, with three isolated SQLite policies following one model path.
Never run any supplied patch. No proposal leaves its temporary databases.
"""
from pathlib import Path
import sys,json,os,asyncio,sqlite3,tempfile,collections,time
from typing import Literal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recorder import sdk,setup,decode,put,digest
from output_check import OutputSteps,body,measure
from pydantic_ai import Agent,Tool,ToolOutput,ModelRetry,UsageLimits
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.usage import RequestUsage
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.exceptions import UnexpectedModelBehavior,UsageLimitExceeded
from client import ask,sha
from pickup_db import Reader, validate as validate_delivery

ROLE="""You have one review ticket and two proposed fixes for the same Python issue. Select one that looks likely to pass the complete project evaluation, or hold if neither meets the task. First read the pair. Choose read_full for context and edits, read_delta for changed lines. Use concrete functionality, not display position. A and B are arbitrary positions. Do not invent test results. Nominate A or B, or HOLD if neither appears sound. If the evaluator returns a rejection, consider the remaining patch. Explain its relevant behavior briefly. Review only. Never run the code."""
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
    def __init__(self,pick):
        super().__init__();self.pick=pick
    async def prepare_tools(self,ctx,tools):return tools if not self.pick else []
    async def prepare_output_tools(self,ctx,tools):return [] if not self.pick else tools
def body_to_client(title,messages):
    chat=[]
    for m in messages:
        for p in m.parts:
            if p.part_kind=='user-prompt':chat.append(['task',p.content])
            elif p.part_kind=='tool-call':chat.append(['your previous decision',p.tool_name,p.args_as_dict()])
            elif p.part_kind=='tool-return':chat.append(['requested material',p.content])
            elif p.part_kind=='retry-prompt':chat.append(['independent check',p.content])
            else:raise ValueError('Unsupported message '+p.part_kind)
    return ROLE+'\nIssue title\n'+title+'\nRecorded conversation as JSON\n'+json.dumps(chat,ensure_ascii=False,sort_keys=True)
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
async def review(card,flip,sink,grader,provide,*,observe=True,active=False,pulse=None):
    job=card['number'];review_id=job*2+flip
    orientation=bool(card['flip'])^bool(flip)
    clock=time.monotonic()
    responses=[];orders=[];shown=[];picks=[];checks=[];calls=[];result=None;seen=set();receipts={m:[]for m in POLICIES}
    sink.labels={'gate.scenario':'window-cli','gate.mode':'live'if active else'replay','gate.variant':'reversed'if flip else'first',
                 'check.job':job,'check.sequence':review_id}
    with tempfile.TemporaryDirectory()as temp:
        channels={m:Path(temp).resolve()/(m+'.sqlite')for m in POLICIES}
        for m,path in channels.items():cold_schema(path,m)
        def record(mode,n):
            if enqueue(channels[mode],review_id,mode,n):receipts[mode].append(n)
        async def model(messages,info):
            functions=[q.name for q in info.function_tools]
            options=[q.name for q in info.output_tools]
            if not shown:
                assert functions==['read_pair'] and options==[]
                allowed=['read_full','read_delta']
            else:
                assert functions==[]and options==['nominate']
                allowed=[k for k in ('A','B','HOLD')if k not in seen]
            content=body_to_client(card['title'],messages)
            entry=await provide(content,allowed,len(responses))
            act=entry['action'];assert act in allowed
            responses.append(entry)
            if pulse:pulse(responses)
            if not shown:
                name='read_pair';args={'format':act[5:]}
            else:
                name='nominate';args={'candidate':act,'reason':entry['reason']}
            i,o,c=entry['usage']
            assert 0<=c<=i and o>0
            calls.append([name,act])
            return ModelResponse(parts=[ToolCallPart(name,args,'decision-'+str(len(responses)))],
                usage=RequestUsage(input_tokens=i,output_tokens=o,cache_read_tokens=c))
        async def read_pair(format:Literal['full','delta'])->str:
            """Read both candidate patches with full hunk context or just changed lines."""
            assert not shown
            a,b=statements(card,orientation)
            shown.append(format)
            return 'A\n'+a[format]+'\n\nB\n'+b[format]
        async def nominate(candidate:Literal['A','B','HOLD'],reason:str)->dict:
            """Nominate the single best eligible patch or hold."""
            assert len(shown)==1 and len(picks)<2
            v=channel(candidate,orientation)
            picks.append(v);orders.append(candidate)
            if v:
                record('inside',v);record('key',v)
                downstream.write(v)
            return dict(id=v,display=candidate)
        # A JSON-only model adapter puts the requested action into one typed tool call.
        app=Agent(FunctionModel(model,model_name='codex-cli'),name='Patch review',
            tools=[Tool(read_pair,sequential=True)],
            output_type=ToolOutput(body(nominate)if observe else nominate,name='nominate',strict=True,sequential=True),
            retries=1,capabilities=[Menu(shown)]+([OutputSteps()]if observe else []))
        @app.output_validator
        def validate(raw:dict)->dict:
            n=raw['id']
            if not n:return raw
            decision=grader(n)
            checks.append([n,decision])
            with sdk.start_span(name='Check archived outcome',attributes={'sentry.op':'handoff.validate','check.picked':n,'check.passed':int(decision)}):
                if not decision:
                    seen.add(raw['display'])
                    raise ModelRetry('This nomination failed its recorded checks. Review the remaining option or return HOLD.')
                return raw
        with sdk.new_scope()as scope:
            scope.set_new_propagation_context()
            scope.set_conversation_id('window-cli-'+str(review_id))
            with sdk.start_span(name='Check delivery',attributes={'sentry.op':'check.review'})as top, Reader(Path(temp),sink,'clock') as downstream:
                try:
                    returned=await app.run('Review both proposed changes. Read the pair first.',usage_limits=UsageLimits(request_limit=3))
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
    assert len(picks)+1==len(responses)and len(responses)in (2,3)
    ms=round((time.monotonic()-clock)*1000,3)
    facts=dict(pickup=audit,number=job,sequence=review_id,order=flip,start=int(orientation),actions=calls,format=shown[0],positions=orders,
        nominees=picks,checks=checks,result=result,db=sqlite,ms=ms,live=active,responses=responses)
    return facts,frames
