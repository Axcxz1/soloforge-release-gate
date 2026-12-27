"""A fresh, isolated test writer and its two evaluations. No score labels reach either reviewer."""
from pathlib import Path
import asyncio,sys,time,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
from recorder import setup,sdk,decode
from output_check import body,OutputSteps
from pydantic_ai import Agent,ToolOutput,UsageLimits
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.usage import RequestUsage
from pydantic import BaseModel
import model
class Example(BaseModel):
    inputs:list[str]
    expect:str
def response(kind,choice,raw):
    it,ot,ca=raw['usage']
    return ModelResponse(parts=[ToolCallPart(kind,choice,'step-1')],usage=RequestUsage(input_tokens=it,output_tokens=ot,cache_read_tokens=ca))
def verify(frames,seed,n):
    assert all(decode(k)['check.sequence']==n for k in frames)
    c,=[decode(k)for k in frames if decode(k)['sentry.op']=='gen_ai.chat']
    assert c['gen_ai.usage.total_tokens']==sum(seed['usage'][:2])
    assert len({k['trace_id'] for k in frames})==1
async def write(job,folder,sink,demo=False):
    key,n=job['key'],job['seq'];message=direction(key,job['arm']);assert job['brief']==sig(message)
    answers=[];evaluations=[]
    async def request(messages,info):
        assert len(info.output_tools)==1 and not answers
        if demo:
            args=DEMO[key]*2
            data={k:dict(inputs=a,expect='demo only')for k,a in zip(names,args)}
            data['property']='local fixture'
            ret=dict(data=data,usage=[48,12,0])
        else:ret=await asyncio.to_thread(model.ask,message,'author')
        answers.append(ret);store(folder/'call.json',ret)
        return response('submit_cases',ret['data'],ret)
    async def submit_cases(one:Example,two:Example,three:Example,four:Example,property:str)->dict:
        data={k:v.model_dump()for k,v in zip(names,(one,two,three,four))};data['property']=property
        assert data==answers[0]['data']
        # Each version uses its own interpreter. Do not return the hidden pair to the model.
        for i,side in enumerate(job['sides']):
            with sdk.start_span(name='Run proposed inputs',attributes={'sentry.op':'test.execute','check.slot':i+1})as sp:
                rows=observe(key,side,data)
                sp.set_attributes({'check.valid':sum(z['valid']for z in rows),'check.different':sum(evidence(z)for z in rows)})
                evaluations.append(rows);store(folder/f'version-{i+1}.json',rows)
        return data
    agent=Agent(FunctionModel(request,model_name='codex-cli'),name='Case author',retries=0,capabilities=[OutputSteps()],
                output_type=ToolOutput(body(submit_cases),name='submit_cases',sequential=True,strict=True))
    sink.labels={'check.sequence':n,'gate.mode':'fixture'if demo else 'live','gate.scenario':'cross-author','gate.variant':job['arm']}
    with sdk.new_scope()as scope:
        scope.set_new_propagation_context();scope.set_conversation_id('design-'+str(n))
        with sdk.start_span(name='Author four examples',attributes={'sentry.op':'test.author'}):
            result=await agent.run('Write four predicted examples for this API.',usage_limits=UsageLimits(request_limit=1))
            assert result.output==answers[0]['data']
    sdk.flush(timeout=4);frames,sink.items=sink.items,[]
    store(folder/'spans.json',frames);verify(frames,answers[0],n)
    store(folder/'done.json',dict(end=now(),id=n,proposal=sig(result.output),receipts=list(map(sig,evaluations))))
    print('Complete',n,answers[0]['usage'][:2],flush=True)
async def main(demo):
    jobs=plan();sink=setup()
    if not demo:assert jobs==load(base/'design.json')
    for j in jobs['jobs'][:1 if demo else None]:
        folder=home/('smoke' if demo else 'runs')/'author'/str(j['seq'])
        if (folder/'begin.json').exists():continue
        store(folder/'begin.json',dict(start=now(),digest=sig(j)))
        try:await write(j,folder,sink,demo)
        except Exception as e:
            store(folder/'stopped.json',dict(end=now(),error=type(e).__name__));raise
if __name__=='__main__':asyncio.run(main(sys.argv[1]=='smoke'))
