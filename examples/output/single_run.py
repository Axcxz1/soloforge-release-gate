"""One Pydantic AI run with a single retry. Scripted, no new model or network calls.
This answers a different question from the two independent reviews in pairs.py.
"""
from pathlib import Path
import sys,tempfile,sqlite3,asyncio,json
from typing import Literal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from recorder import *
from lane import Veto,copy_ack,lookup,summarize,normalized
from output_check import body,OutputSteps,measure
from pydantic_ai import Agent,Tool,ToolOutput,RunContext,ModelRetry
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.messages import ModelResponse,ToolCallPart
from pydantic_ai.usage import RequestUsage

async def single(path,sink,entry,order,mode,watch):
    db=Path(path)/'trial.sqlite'
    c=sqlite3.connect(db);c.execute('CREATE TABLE work(job TEXT UNIQUE, lane TEXT)');c.close()
    attempts=[];entered=[];accepted=[];requests=[]
    def save(v):
        if copy_ack(db,'one-request',v,True):
            with measure('queue.add','Queue committed',lane=ord(v)-64):pass
    async def nominate(lane:Literal['A','B'])->str:
        """Nominate a test lane."""
        entered.append(lane)
        if mode=='key':save(lane)
        return lane
    async def call_model(messages,info):
        requests.append(digest(normalized(messages)))
        n=len(attempts)
        lane=['A','B'][n];attempts.append(lane)
        return ModelResponse(parts=[ToolCallPart('choose',{'lane':lane},'attempt-'+str(n))],
                             usage=RequestUsage(input_tokens=19,output_tokens=7))
    async def choose(ctx:RunContext,lane:Literal['A','B'])->str:
        """Forward the lane through the same output processor."""
        await ctx.submit_output('nominate',{'lane':lane})
        return lane
    ordinary=entry=='ordinary'
    output=ToolOutput(body(nominate)if watch else nominate,name='nominate'if ordinary else'choose',sequential=True)
    app=Agent(FunctionModel(call_model,model_name='queue-fixture'),name='Single run',
              output_type=output,tools=[Tool(choose,sequential=True)]if ordinary else[],
              capabilities=([OutputSteps()]if watch else[])+[Veto('A'if order=='before'else'')],
              retries=1)
    @app.output_validator
    def accept(v:str):
        accepted.append(v)
        if order=='late'and v=='A':raise ModelRetry('A no longer exists. Submit another lane.')
        return v
    sink.labels={'gate.scenario':'output-single','gate.mode':'fixture','gate.variant':mode,'check.path':entry,'check.veto':order}
    with sdk.new_scope()as scope:
        scope.set_new_propagation_context()
        with sdk.start_span(name='One agent run',attributes={'sentry.op':'check.review'})as top:
            result=await app.run('Choose one test lane.')
            if mode=='after':save(result.output)
            top.set_attributes({'check.result':ord(result.output)-64,'check.intents':len(attempts)})
    sdk.flush(timeout=3)
    events,sink.items=sink.items,[]
    counts=summarize(events)
    receipt=dict(entry=entry,order=order,mode=mode,attempts=attempts,callbacks=entered,validation=accepted,returned=result.output,
                 db=lookup(db),requests=requests,counts=counts)
    return receipt,events

async def grid(dest=None):
    isolate();sink=setup();report=[]
    for entry in ('direct','ordinary'):
        for order in ('before','late'):
            for mode in ('key','after'):
                both=[]
                for watch in (False,True):
                    with tempfile.TemporaryDirectory() as t:
                        row,events=await single(t,sink,entry,order,mode,watch)
                    counts=row['counts']
                    both.append({**row,'counts':{k:counts[k]for k in ('chats','native','writes','tokens')}})
                assert both[0]==both[1]
                print(entry,order,mode,'database',row['db'],'agents',sum(decode(s)['sentry.op']=='gen_ai.invoke_agent' for s in events),counts)
                assert row['attempts']==['A','B'] and row['returned']=='B'
                assert row['db']==('A'if mode=='key'and order=='late'else'B')
                assert counts['native']==(2 if entry=='ordinary'else 0)
                assert counts['process']==2 and counts['bodies']==(1 if order=='before'else 2)
                assert sum(decode(s)['sentry.op']=='gen_ai.invoke_agent'for s in events)==1
                report.append(row)
                if dest:put(dest/('-'.join((entry,order,mode))+'.frames.json'),events)
    if dest:put(dest/'single.json',report)
    return report
if __name__=='__main__':asyncio.run(grid(Path(sys.argv[1])if len(sys.argv)>1 else None))

