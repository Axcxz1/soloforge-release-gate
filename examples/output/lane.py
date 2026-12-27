"""A disposable CI queue in SQLite. Deterministic fixtures, real Pydantic AI and Sentry.
Every scenario requests at most one final job. Nothing outside the temporary DB can be queued.
The script includes no model server, external services or outbound telemetry.
"""
from pathlib import Path
from typing import Literal
from dataclasses import dataclass
import sys,asyncio,sqlite3,tempfile,os,collections,json,hashlib,importlib.metadata as meta
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from recorder import *
from pydantic_ai import Agent,ToolOutput,ModelRetry,Tool
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse,ToolCallPart,ModelMessagesTypeAdapter
from pydantic_ai.usage import RequestUsage
from output_check import body,OutputSteps,measure

@dataclass(frozen=True)
class Script:
    name:str
    turns:tuple[str,...]
    expected:str
    strategy:str='graceful'
    stale:str=''
    deny:str=''
    copies:int=1
    lost:bool=False

# Each letter is a tool call. Each tuple entry is one model return.
SCHEDULE=(
    Script('ordinary',('A',),'A'),
    Script('change',('A','B'),'B',stale='A'),
    Script('refuse',('A','B'),'',stale='AB'),
    Script('invalid',('X','B'),'B'),
    Script('blocked',('A','B'),'B',deny='A'),
    Script('single',('AB',),'A',strategy='early'),
    Script('default',('AB',),'A'),
    Script('all',('AB',),'A',strategy='exhaustive'),
    Script('repeat',('B',),'B',copies=2),
    Script('retry',('B',),'B',lost=True),
)
POLICIES=('inside','key','after')
def normalized(history):
    rows=json.loads(ModelMessagesTypeAdapter.dump_json(history))
    # Drop framework-generated clock and local run IDs only. Keep all user and tool messages.
    def scrub(value):
        if isinstance(value,list):return [scrub(v)for v in value]
        if type(value) is dict:
            return {k:scrub(v)for k,v in value.items()if k not in ('run_id','timestamp','conversation_id')}
        return value
    for msg in rows:
        # Client duration and request_timestamp are recorded on completed ModelResponses.
        if msg.get("kind")=="response":
            msg.pop("duration",None)
            msg.pop("request_timestamp",None)
    return scrub(rows)
def lookup(db):
    c=sqlite3.connect(db)
    try:return ''.join(x[0]for x in c.execute('SELECT lane FROM work ORDER BY rowid'))
    finally:c.close()
def design():
    return [vars(x)for x in SCHEDULE]
def score(actual,expected):
    marks=list(actual)
    if expected and expected in marks:marks.remove(expected)
    return {'extra':len(marks),'missing':int(bool(expected and expected not in actual)),'exact':int(actual==expected)}
class Veto(AbstractCapability):
    def __init__(self,deny):super().__init__();self.deny=deny
    async def before_output_process(self,ctx,*,output_context,output):
        if output_context.tool_call and output_context.tool_call.args_as_dict().get('lane')in set(self.deny):
            raise ModelRetry('This lane has no authorization. Pick another.')
        return output
def copy_ack(db,job,lane,key):
    c=sqlite3.connect(db)
    try:
        with c:
            k='INSERT OR IGNORE' if key else 'INSERT'
            cursor=c.execute(k+' INTO work(job,lane) VALUES (?,?)',(job,lane))
            saved=cursor.rowcount==1
    finally:c.close()
    return saved

async def one(temp,recipe,policy,sink,instrument=True):
    assert policy in POLICIES
    db=Path(temp)/'tasks.sqlite'
    c=sqlite3.connect(db)
    c.execute('CREATE TABLE work(job TEXT '+('UNIQUE' if policy!='inside'else '')+', lane TEXT NOT NULL)');c.close()
    published=[];winning=[];callbacks=[];queries=[];proposals=[];voted=[];model=0
    job='one-review'
    def submit(lane):
        events=2 if recipe.lost and not published else 1
        for attempt in range(events):
            changed=copy_ack(db,job,lane,policy!='inside')
            published.append((lane,changed))
            if changed:
                # An observation after commit. Visibility requires a surviving process.
                with measure('queue.add','Queue committed',lane=ord(lane)-64):pass
            if events==2 and not attempt:
                # The client missed this acknowledgement and repeats delivery of the same value.
                continue
            return
    async def recommend(lane:Literal['A','B'])->str:
        """Select one test lane for the current review."""
        callbacks.append(lane)
        if policy!='after':submit(lane)
        return lane
    async def stub(messages,info):
        nonlocal model
        queries.append(digest(normalized(messages)))
        current=recipe.turns[model];model+=1
        proposals.extend(current)
        return ModelResponse(parts=[ToolCallPart('recommend',{'lane':lane},f'p{model}-{j}')for j,lane in enumerate(current)],
                usage=RequestUsage(input_tokens=19,output_tokens=7))
    agent=Agent(FunctionModel(stub,model_name='queue-fixture'),name='Queue check',
          output_type=ToolOutput(body(recommend) if instrument else recommend,name='recommend',sequential=True),
          capabilities=([OutputSteps()]if instrument else[])+[Veto(recipe.deny)],retries=1,end_strategy=recipe.strategy)
    @agent.output_validator
    def policy_check(lane:str):
        voted.append(lane)
        if lane in recipe.stale:raise ModelRetry('The worker retired this lane. Select the other one.')
        return lane
    sink.labels={'gate.scenario':'output-check','gate.mode':'fixture','gate.variant':policy,'check.test':recipe.name}
    with sdk.new_scope()as scope:
        scope.set_new_propagation_context()
        scope.set_conversation_id('test-lane-'+recipe.name+'-'+policy)
        with sdk.start_span(name='Verify one queue request',attributes={'sentry.op':'check.review'}) as root:
            for copy in range(recipe.copies):
                model=0
                try:value=(await agent.run('Select one test lane for the patch.')).output
                except UnexpectedModelBehavior:
                    if recipe.expected:raise
                    value=''
                assert value==recipe.expected,(value,recipe)
                winning.append(value)
                if value and policy=='after':submit(value)
            root.set_attributes({'check.intents':len(proposals),'check.result':ord(winning[0])-64 if winning[0]else 0})
    sdk.flush(timeout=3)
    nodes,sink.items=sink.items,[]
    # New connection, independent of the action return value and all span data.
    actual=lookup(db)
    facts=dict(clicked=''.join(proposals),callbacks=''.join(callbacks),validated=''.join(voted),approved=winning,queries=queries,
               inserts=published,stored=actual,**score(actual,recipe.expected))
    return facts,nodes
def summarize(nodes):
    spans=counts(nodes)
    return dict(chats=spans.get('gen_ai.chat',0),native=spans.get('gen_ai.execute_tool',0),
        process=spans.get('output.process',0),bodies=spans.get('output.body',0),writes=spans.get('queue.add',0),
        declined=sum(decode(x)['sentry.op']=='output.process'and not decode(x)['out.finished']for x in nodes),
        tokens=sum(decode(x).get('gen_ai.usage.total_tokens',0) for x in nodes if decode(x)['sentry.op']=='gen_ai.chat'))
async def test(report_dir=None):
    isolate()
    sink=setup();rows=[]
    for r in SCHEDULE:
        cache=[]
        for mode in POLICIES:
            controls=[]
            for enabled in (False,True):
                with tempfile.TemporaryDirectory()as t:
                    data,stage=await one(t,r,mode,sink,enabled)
                result=summarize(stage)
                assert result['writes']==len(data['stored'])
                if enabled:assert result['bodies']==len(data['callbacks'])
                controls.append((data,{k:result[k]for k in ('chats','native','tokens')}))
            assert controls[0]==controls[1],'Observation changed the run'
            assert mode!='after'or data['exact']==1,(r,mode)
            cache.append([data[k]for k in ('clicked','validated','approved','callbacks','queries')])
            record=dict(case=r.name,strategy=r.strategy,mode=mode,expected=r.expected,facts=data,counts=result)
            rows.append(record)
            if report_dir:put(report_dir/(r.name+'-'+mode+'.frames.json'),stage)
            print('%-9s %-7s wanted %-2s seen %-3s returned %-2s stored %-3s native %d process %d body %d commits %d'%
                (r.name,mode,data['clicked'],data['callbacks'],r.expected or '-',data['stored']or'-',result['native'],result['process'],result['bodies'],result['writes']),flush=True)
        assert cache[0]==cache[1]==cache[2]
    print('Using',meta.version('pydantic-ai-slim'),meta.version('sentry-sdk'))
    for p in POLICIES:
        cases=[q for q in rows if q['mode']==p]
        print(p,{f:sum(z['facts'][f]for z in cases)for f in ('exact','extra','missing')})
    if report_dir:put(report_dir/'report.json',dict(matrix=design(),rows=rows,feedback='fixture',sdk=meta.version('sentry-sdk'),pydantic=meta.version('pydantic-ai-slim')))
    return rows
if __name__=='__main__':asyncio.run(test(Path(sys.argv[1])if len(sys.argv)>1 else None))
