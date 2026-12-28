"""No account or server. Python 3.12 + pydantic-ai-slim 2.84.0 + sentry-sdk 3.1.0.
Scripted tool calls. Actual Pydantic AI hooks, one actual child process, in-memory SDK.
This is a teaching example of propagation, not another measurement of elapsed time.
"""
from pathlib import Path
import asyncio,os,sys,subprocess,sqlite3,tempfile,json
os.environ.pop('SENTRY_DSN',None)
os.environ['PYDANTIC_AI_NO_VERSION_CHECK']='1'
os.environ['PYDANTIC_AI_NO_BANNER']='1'
import sentry_sdk as sdk
from sentry_sdk.transport import Transport
from pydantic_ai import Agent, ModelRetry, ToolOutput
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.usage import RequestUsage
from output_check import OutputSteps, body

class Local(Transport):
    def __init__(self):
        super().__init__()
        self.frames=[]
    def capture_envelope(self,envelope):
        for item in envelope.items:
            if item.type=='span':
                self.frames.extend(json.loads(item.get_bytes())['items'])

def init():
    local=Local()
    sdk.init(dsn='https://example@localhost/1',transport=local,traces_sample_rate=1.0,
             send_client_reports=False,auto_session_tracking=False,
             data_collection={'gen_ai':{'inputs':False,'outputs':False},'user_info':False})
    return local

def worker():
    s=init()
    job=json.loads(sys.stdin.readline())
    sdk.continue_trace({'sentry-trace':job['parent']})
    with sdk.start_span(name='Worker receipt',attributes={'sentry.op':'pickup.take'}) as span:
        c=sqlite3.connect(job['db'])
        try:
            with c:
                choice=c.execute('SELECT patch FROM decisions').fetchone()[0]
                c.execute('INSERT INTO receipts VALUES (?)',(choice,))
        finally:c.close()
        span.set_attribute('demo.first',choice)
    sdk.flush(timeout=5)
    print(json.dumps(s.frames))

def value(f,k):
    return f['attributes'].get(k,{}).get('value')

async def example():
    s=init()
    with tempfile.TemporaryDirectory() as tmp:
        db=str(Path(tmp)/'demo.db')
        c=sqlite3.connect(db)
        try:
            c.executescript('CREATE TABLE decisions(patch INTEGER); CREATE TABLE receipts(patch INTEGER);')
        finally:c.close()
        # These tiny numbers make token propagation testable. They are synthetic.
        answers=iter([('look',{},10),('propose',{'candidate':1},20),('propose',{'candidate':2},30)])
        async def scripted(messages,info):
            name,args,n=next(answers)
            return ModelResponse(parts=[ToolCallPart(name,args)],usage=RequestUsage(input_tokens=n,output_tokens=2))
        def look()->str:
            return "two proposed fixes"
        @body
        async def propose(candidate:int)->int:
            return candidate
        agent=Agent(FunctionModel(scripted),name='Demo reviewer',tools=[look],
                    output_type=ToolOutput(propose,name='propose'),capabilities=[OutputSteps()],retries=1)
        @agent.output_validator
        async def check(n:int)->int:
            with sdk.start_span(name='Check candidate',attributes={'sentry.op':'handoff.validate','demo.choice':n}):
                if n==1:raise ModelRetry('Candidate did not pass.')
            return n
        with sdk.new_scope()as scope:
            scope.set_new_propagation_context()
            scope.set_conversation_id('teaching-example')
            with sdk.start_span(name='Review',attributes={'sentry.op':'demo.review'}):
                run=await agent.run('Look at both fixes and pick one.')
                with sdk.start_span(name='Publish',attributes={'sentry.op':'pickup.decide'}):
                    c=sqlite3.connect(db)
                    try:
                        with c:c.execute('INSERT INTO decisions VALUES (?)',(run.output,))
                    finally:c.close()
                data=json.dumps({'parent':sdk.get_traceparent(),'db':db})+'\n'
                extra={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
                child=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'worker'],
                    text=True,input=data,capture_output=True,timeout=30,check=True,**extra)
        sdk.flush(timeout=5)
        frames=s.frames+json.loads(child.stdout)
        c=sqlite3.connect(db)
        try:taken=c.execute('SELECT patch FROM receipts').fetchall()
        finally:c.close()
        assert taken==[(2,)]
        assert len({z['trace_id']for z in frames})==1
        frames.sort(key=lambda a:(bool(a.get('parent_span_id')),a['start_timestamp']))
        ids={v['span_id']:i for i,v in enumerate(frames)}
        rows=[(value(z,'sentry.op'),ids.get(z.get('parent_span_id')),value(z,'gen_ai.usage.total_tokens')) for z in frames]
        assert [t for op,p,t in rows if op=='gen_ai.chat']==[12,22,32]
        assert sum(op=='gen_ai.execute_tool'for op,p,t in rows)==1
        assert sum(op=='output.body'for op,p,t in rows)==2
        assert [rows[p][0]for op,p,t in rows if op=='pickup.take']==['demo.review']
        print('Only approved patch 2 arrived. Token counts are synthetic.')
        for i,(op,p,tokens) in enumerate(rows):
            print(i,op,'parent',p,'tokens',tokens if tokens is not None else '-')
if __name__=='__main__':
    if 'worker'in sys.argv:worker()
    else:asyncio.run(example())