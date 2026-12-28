"""A reader whose two tools have no historical database, labels, or source access."""
from pathlib import Path
import sys,asyncio,time,collections,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
from recorder import setup,sdk,decode
from pydantic_ai import Agent,Tool,ToolOutput,UsageLimits
from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.usage import RequestUsage
class Sequence(AbstractCapability):
    def __init__(self,history):self.history=history
    async def prepare_tools(self,ctx,tools):
        return [t for t in tools if t.name==('explore' if len(self.history)==0 else 'try_schedules')]if len(self.history)<2 else[]
    async def prepare_output_tools(self,ctx,tools):return tools if len(self.history)==2 else[]
def fixture(i):
    return [dict(left='collection',right='resolution'),dict(job='12',add='proposal',cut_a='first',cut_b='close'),dict(**{'r'+k:'unknown'for k in cases},at_risk='unknown',reproduce=False)][i]|dict(note='fixture')
def check_result(i,ret):
    assert set(ret)==set(schema(i)['required'])
    for k,v in ret.items():
        f=schema(i)['properties'][k]
        assert type(v)==({'string':str,'boolean':bool}[f['type']])
        if 'enum'in f:assert v in f['enum']
async def investigation(idx,out,mode,sink):
    t=Trial(idx);requests=[]
    async def model_call(messages,info):
        i=len(requests);msg=t.question(i)
        span=sdk.get_current_span()
        if span is not None:
            # The CLI adapter assembles the exact, synthetic request here. No local paths or user prompts.
            span.set_attributes({'gen_ai.input.messages':encode([dict(role='user',parts=[dict(type='text',content=msg)])])})
        if mode=='record':
            import model
            r=await asyncio.to_thread(model.ask,msg,i)
            write(out/f'call-{i}.json',r)
        elif mode=='fixture':
            r=dict(data=fixture(i),usage=[21,10,0])
        else:
            r=read(out/f'call-{i}.json')
            assert r['request']==hashlib.sha256(msg.encode()).hexdigest()
        args=r['data'].copy()
        check_result(i,args)
        requests.append(r)
        name=['explore','try_schedules','close_report'][i]
        assert name in [t.name for t in (info.function_tools if i<2 else info.output_tools)]
        if i<2:args.pop('note')
        it,ot,cache=r['usage']
        return ModelResponse(parts=[ToolCallPart(name,args,'action-'+str(i+1))],usage=RequestUsage(input_tokens=it,output_tokens=ot,cache_read_tokens=cache))
    async def explore(left:str,right:str)->dict:
        """Open the selected pair of views from stored numeric Sentry records."""
        return t.action(0,dict(left=left,right=right))
    async def try_schedules(add:str,job:str,cut_a:str,cut_b:str)->dict:
        """Read a third view if requested and run two real SQLite worker processes in isolation."""
        return t.action(1,dict(add=add,job=job,cut_a=cut_a,cut_b=cut_b))
    async def close_report(r11:str,r12:str,r13:str,r14:str,r15:str,r16:str,r17:str,r18:str,reproduce:bool,at_risk:str,note:str)->dict:
        return dict(r11=r11,r12=r12,r13=r13,r14=r14,r15=r15,r16=r16,r17=r17,r18=r18,reproduce=reproduce,at_risk=at_risk,note=note)
    agent=Agent(FunctionModel(model_call,model_name='codex-cli'),name='Pickup investigator',
        tools=[Tool(explore,sequential=True),Tool(try_schedules,sequential=True)],
        retries=0,capabilities=[Sequence(t.history)],output_type=ToolOutput(close_report,name='close_report',strict=True,sequential=True))
    sink.labels={'gate.scenario':'pickup-study','gate.mode':'live'if mode=='record'else mode,'check.sequence':820100+idx,'check.feed':int(t.access=='on'),'check.mask':t.flip}
    with sdk.new_scope()as sc:
        sc.set_new_propagation_context()
        sc.set_conversation_id('pickup-investigation-'+str(820100+idx))
        with sdk.start_span(name='Investigate an inbox',attributes={'sentry.op':'pickup.investigate'})as root:
            result=await agent.run(intro+'\n'+tasks[0],usage_limits=UsageLimits(request_limit=3))
            outdata=result.output
            assert outdata==requests[2]['data']
            root.set_attributes({'check.mismatches':sum(outdata['r'+c]=='mismatch'for c in cases),'check.unknown':sum(outdata['r'+c]=='unknown'for c in cases)})
    sdk.flush(timeout=3);frames,sink.items=sink.items,[]
    if mode=='replay':
        assert t.history==read(out/'actions.json')
        return
    write(out/'spans.json',frames);write(out/'actions.json',t.history)
    ops=collections.Counter(decode(x)['sentry.op']for x in frames)
    assert ops['gen_ai.chat']==3 and ops['gen_ai.execute_tool']==2 and ops['gen_ai.invoke_agent']==1 and len(requests)==3,ops
    assert len({x['trace_id']for x in frames})==1
    u=sorted(sum(r['usage'][:2])for r in requests)
    assert sorted(decode(v)['gen_ai.usage.total_tokens']for v in frames if decode(v)['sentry.op']=='gen_ai.chat')==u
    write(out/'closed.json',dict(at=time.time(),ops=dict(ops),tokens=sum(u),mode=mode,request_ids=[a.get('request')for a in requests]))
async def main(mode):
    sink=setup()
    for idx in range(4):
        out=home.parent/('fixture2'if mode=='fixture'else'study')/str(idx)
        if mode=='record':
            if (out/'closed.json').exists():continue
            assert not out.exists()
            write(out/'opened.json',dict(at=time.time(),trial=idx,lock=digest((home.parent/'lock.json').read_bytes())))
        await investigation(idx,out,mode,sink)
        print(idx,mode,'ok',flush=True)
        if mode=='fixture':break
if __name__=='__main__':asyncio.run(main(sys.argv[1]))

