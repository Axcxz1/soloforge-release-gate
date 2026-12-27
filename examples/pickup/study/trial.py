"""Pydantic AI handles a probe and a final tool, stored locally until validated."""
import sys, datetime as dt, time, asyncio, shutil, collections
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cases import *
from recorder import sdk,setup,decode
from output_check import body,OutputSteps,measure
from pydantic_ai import Agent,Tool,ToolOutput,UsageLimits
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.usage import RequestUsage
from pydantic import BaseModel
import provider
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
class Case(BaseModel):
    n:int
    mode:str
    fmt:str
    expect:str
class Menu(AbstractCapability):
    def __init__(self,log):self.log=log
    async def prepare_tools(self,ctx,tools):return []if self.log else tools
    async def prepare_output_tools(self,ctx,tools):return tools if self.log else []
def prompt(pair,key,probe=None,feedback=None):
    prefix=task(pair)
    if key=='initial':return prefix+'\nYou have four pair evaluations. Propose the very first diagnostic input and predicted value now. This input will be run on both implementations.'
    if key=='batch':return prefix+'\nSupply exactly four tests in priority order. There is no more interaction.'
    return prefix+'\nYour first proposal was '+encoded(probe).decode()+'\nRunner observations: '+encoded(feedback).decode()+'\nSupply the remaining three tests in priority order. There is no more interaction.'
FIELDS={'initial':['trial'],'batch':['one','two','three','four'],'feedback':['two','three','four'],'masked':['two','three','four']}
def ask(folder,pair,key,probe=None,feedback=None,fake=False):
    filename=folder/(key+'.json')
    content=prompt(pair,key,probe,feedback)
    if filename.exists():
        record=read(filename)
        assert record['input']==sig(content) and record['fake']==fake
        return record
    if fake:
        result=dict(usage=[123,15,0],data={**{n:dict(n=4217,mode='decimal',fmt='%.1f',expect='4.2 kB')for n in FIELDS[key]},'property':'control'},ms=1)
    else:
        result=provider.ask(content,FIELDS[key])
    result.update(input=sig(content),fake=fake)
    save(filename,result)
    print(folder.name,key,result['usage'][:2],result['ms'],flush=True)
    return result
def points(record,key):return [record['data'][k] for k in FIELDS[key]]
async def live(pair,seq,sink,folder,fake):
    calls=[]; observations=[]
    async def model(messages,info):
        allowed=[k.name for k in (*info.function_tools,*info.output_tools)]
        if observations:
            assert allowed==['send_tests']
            key='feedback'
            rec=ask(folder,pair,key,calls[0]['data'],observations[0],fake)
        else:
            assert allowed==['try_pair']
            key='initial'
            rec=ask(folder,pair,key,fake=fake)
        calls.append(rec)
        data={k:rec['data'][k]for k in FIELDS[key]}
        it,ot,cache=rec['usage']
        return ModelResponse(parts=[ToolCallPart(allowed[0],data,'step'+str(len(calls)))],
          usage=RequestUsage(input_tokens=it,output_tokens=ot,cache_read_tokens=cache))
    async def try_pair(trial:Case)->dict:
        x=observe(pair,trial.model_dump())
        observations.append(x)
        return x
    async def send_tests(two:Case,three:Case,four:Case)->list:
        return [p.model_dump()for p in [two,three,four]]
    agent=Agent(FunctionModel(model,model_name='codex-cli'),name='Test designer',tools=[Tool(try_pair,sequential=True)],
        output_type=ToolOutput(body(send_tests),name='send_tests',strict=True,sequential=True),
        capabilities=[Menu(observations),OutputSteps()],retries=0)
    sink.labels={'gate.scenario':'design-test','gate.mode':'fixture' if fake else 'live','check.sequence':seq}
    with sdk.new_scope()as scope:
        scope.set_new_propagation_context();scope.set_conversation_id('case-'+str(seq))
        with sdk.start_span(name='Check proposed tests',attributes={'sentry.op':'hunt.run'}) as outer:
            answer=await agent.run('Find concrete regressions with at most four evaluations on both implementations.',usage_limits=UsageLimits(request_limit=2))
            assert len(calls)==2 and answer.output==points(calls[-1],'feedback')
            checks=points(calls[0],'initial')+answer.output
            with sdk.start_span(name='Score predictions',attributes={'sentry.op':'hunt.score'})as node:
                evaluation=score(pair,checks)
                node.set_attributes({'check.first':evaluation['first']or 0,'check.exposed':evaluation['exposed']or 0,
                 'check.correct':evaluation['correct'],'check.wrong':evaluation['misleading']})
            outer.set_attributes({'check.found':int(bool(evaluation['first']))})
    sdk.flush(timeout=5);frames,sink.items=sink.items,[]
    counts=collections.Counter(decode(q)['sentry.op']for q in frames)
    assert counts['gen_ai.chat']==2 and counts['gen_ai.execute_tool']==1 and counts['hunt.score']==1,counts
    save(folder/'spans.json',frames)
    return checks
def define():
    files={q.name:sig(q.read_bytes()) for q in sorted(HERE.glob('*.py')) if q.name in ['trial.py','cases.py','provider.py','filesize_lab.py','output_check.py','recorder.py']}
    roster=[dict(pair=key,seq=127101+i,first='batch'if i%2 else 'agent')for i,key in enumerate(FIXTURES)]
    return dict(files=files,roster=roster,endpoint='exact forecast on a real mismatch against a hidden upstream result',scope='one previously studied case; two written controls. No population estimates.',budget='four examples scored per path. Same first probe for feedback and masked. Batch gets four in one call. Also compare enumeration and 256 fixed streams.',baseline=sig(list(programs())))
async def main():
    mode=sys.argv[1]
    if mode=='freeze':
        check();d=define();save(HERE/'plan.json',d);save(HERE/'stamp.json',dict(time=now(),hash=sig(d)));print(sig(d));return
    fake=mode=='smoke'
    if not fake:assert read(HERE/'plan.json')==define()
    sink=setup()
    for idx,item in enumerate(define()['roster']):
        if idx not in range(int(sys.argv[2]),int(sys.argv[3])):continue
        seq,pair=item['seq'],item['pair']
        folder=HERE/('smoke'if fake else'runs')/str(seq)
        if (folder/'closed.json').exists():continue
        folder.mkdir(parents=True,exist_ok=True)
        if item['first']=='batch':ask(folder,pair,'batch',fake=fake)
        fresh=not (folder/'initial.json').exists() and not (folder/'feedback.json').exists()
        if not (folder/'spans.json').exists():
            checks=await live(pair,seq,sink,folder,fake)
            save(folder/'origin.json',dict(all_live=fresh and not fake))
        seed=read(folder/'initial.json');masked=ask(folder,pair,'masked',seed['data'],None,fake)
        b=ask(folder,pair,'batch',fake=fake)
        result={k:score(pair,points(seed,'initial')+points(read(folder/(k+'.json')),k))for k in ['masked','feedback']}
        result['batch']=score(pair,points(b,'batch'))
        save(folder/'closed.json',dict(end=now(),summary=result))
        print(seq,{k:v['first']for k,v in result.items()},flush=True)
if __name__=='__main__':asyncio.run(main())
