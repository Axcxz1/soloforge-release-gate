"""A trace-selected pair enters a fresh two-step agent. The code tool only accepts typed data."""
from pathlib import Path
import asyncio,sys,subprocess,json,hashlib,time,datetime,random,secrets
here=Path(__file__).resolve().parent;kit=here.parent
sys.path.insert(0,str(here))
from recorder import sdk,decode,setup
from pydantic_ai import Agent,Tool,ToolOutput,UsageLimits
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.usage import RequestUsage
from output_check import body,OutputSteps
import provider
def enc(v):return json.dumps(v,ensure_ascii=True,separators=(',',':'),sort_keys=True).encode()
def digest(v):return hashlib.sha256(enc(v)).hexdigest()
def read(f):return json.loads(f.read_bytes())
def keep(f,v):
    if f.exists():assert f.read_bytes()==enc(v)
    else:f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(enc(v))
def execute(key,side,examples):
    result=subprocess.run([sys.executable,'-I','-S','-B',str(here/'execute.py'),key,str(side)],input=enc(examples),
        timeout=14,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise ValueError(result.stderr.decode('utf8','replace')[-270:])
    return json.loads(result.stdout)
def instruction(item):
    return ('Two concrete inputs have been recovered from a review. Two anonymous implementations of the same API are available. '
        'You have no earlier answers. Before running anything, predict the correct return string for each input. Add one informative fresh control, and predict its return string. '
        'Use the same string-array interface. For exceptions use only the class name. The tool will evaluate all three examples on both implementations. '
        'Do not change the first two inputs. For now provide your three predictions and the control.\\nAPI: '+
        read(here/'interfaces.json')[item['adapter']]+'\nInputs in order: '+enc(item['inputs']).decode())
def verdict(item,attempt,observations):
    return ('Decide which version has an observable problem, if any. Code under review and prior expectations may each be wrong. Do not guess based on position. '
       'Return the strongest example number (1, 2, 3 or 0 if none), a one-sentence finding and the problematic version. '
       'Use only this evidence. API: '+read(here/'interfaces.json')[item['adapter']]+
       '\nInputs: '+enc(item['inputs']+[attempt['control']]).decode()+
       '\nYour predictions: '+enc([attempt[k]for k in ['first','second','expected_control']]).decode()+
       '\nObserved: '+enc(observations).decode())
class Steps(AbstractCapability):
    def __init__(self,calls):self.calls=calls
    async def prepare_tools(self,ctx,tools):return []if self.calls else tools
    async def prepare_output_tools(self,ctx,tools):return tools if self.calls else []
async def run(item,sink,folder,mode='live',record=None):
    n=item['sequence'];calls=[];obs=[];start=time.monotonic()
    async def model(messages,info):
        phase='judge' if obs else 'design'
        prompt=verdict(item,calls[0]['data'],obs[0])if obs else instruction(item)
        if mode=='live':r=await asyncio.to_thread(provider.ask,prompt,phase)
        elif mode=='replay':
            r=record[phase]
            assert r['digest']==digest(prompt)
        else:
            data=dict(first='sample',second='sample',control=item['inputs'][1],expected_control='sample',property='Test')if not obs else dict(problem='uncertain',strongest=0,property='Test')
            r=dict(data=data,usage=[17,12,0])
        r=dict(**r);r['digest']=digest(prompt)
        keep(folder/(phase+'.json'),r)
        v=r['data'].copy();v.pop('property')
        calls.append(r)
        cmd='name_outcome'if obs else'replay_pair'
        assert [x.name for x in [*info.function_tools,*info.output_tools]]==[cmd]
        inp,out,cache=r['usage']
        return ModelResponse(parts=[ToolCallPart(cmd,v,'answer-'+str(len(calls)))],
             usage=RequestUsage(input_tokens=inp,output_tokens=out,cache_read_tokens=cache))
    async def replay_pair(first:str,second:str,control:list[str],expected_control:str)->dict:
        """Execute a pair chosen by the trace plus a control on two anonymous builds."""
        points=item['inputs']+[control];expected=[first,second,expected_control];actual={}
        for slot,side in zip('AB',item['sides']):
            with sdk.start_span(name='Run recovered examples',attributes={'sentry.op':'repeat.execute','check.slot':1 if slot=='A'else 2}) as span:
                actual[slot]=execute(item['adapter'],side,points)
                rows=actual[slot]
                span.set_attributes({'check.valid':sum(v['valid'] for v in rows),
                    'check.different':sum(v['valid'] and v['value']!=a for a,v in zip(expected,rows)),
                    'check.first':int(rows[0]['value']!=first),'check.second':int(rows[1]['value']!=second)})
        obs.append(actual);keep(folder/'observed.json',actual)
        return actual
    async def name_outcome(problem:str,strongest:int)->dict:
        return dict(problem=problem,strongest=strongest)
    a=Agent(FunctionModel(model,model_name='codex-cli'),tools=[Tool(replay_pair,sequential=True)],retries=0,name='Trace reader',
        capabilities=[Steps(obs),OutputSteps()],output_type=ToolOutput(body(name_outcome),name='name_outcome',strict=True,sequential=True))
    sink.labels={'gate.mode':mode,'gate.scenario':'trace-reader','check.sequence':n,'check.job':item['job']}
    with sdk.new_scope() as context:
        context.set_new_propagation_context();context.set_conversation_id('retest-'+str(n))
        with sdk.start_span(name='Verify a Sentry selection',attributes={'sentry.op':'repeat.plan','check.chosen':item['selected'],
                 'check.received':item['received'],'check.versions':len(item['reviews'])})as tree:
            ans=await a.run('Recreate the selected test and check both builds.',usage_limits=UsageLimits(request_limit=2))
            value=ans.output
            tree.set_attributes({'check.choice':value['strongest'],'check.report':['uncertain','A','B','both','neither'].index(value['problem'])})
    sdk.flush(timeout=4);frames,sink.items=sink.items,[]
    assert [decode(s)['gen_ai.usage.total_tokens'] for s in frames if decode(s)['sentry.op']=='gen_ai.chat']==[sum(w['usage'][:2])for w in calls]
    assert sum(decode(s)['sentry.op']=='gen_ai.execute_tool'for s in frames)==1
    keep(folder/'spans.json',frames)
    keep(folder/'done.json',dict(mode=mode,item=item,answer=value,elapsed=round(time.monotonic()-start,3)))
    print(n,mode,len(calls),len(frames),flush=True)
async def series(plan,directory,mode):
    sink=setup()
    for item in plan:
        folder=directory/str(item['sequence'])
        if (folder/'done.json').exists():continue
        if (folder/'design.json').exists():raise RuntimeError('Preserve partial live record')
        await run(item,sink,folder,mode)
if __name__=='__main__':
    mode=sys.argv[1]
    if mode not in ('live','smoke'):raise RuntimeError('Choose mode')
    asyncio.run(series(read(Path(sys.argv[2])),Path(sys.argv[3]),mode))
