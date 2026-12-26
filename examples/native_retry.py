"""Two response-handling capabilities built into Pydantic AI, no custom validation."""
import sys
from pathlib import Path
folder=Path(__file__).resolve().parent
if (folder.parent/'repair/attempt_meter.py').is_file():sys.path.insert(0,str(folder.parent/'repair'))
sys.path.insert(0,str(folder))
from minimal import *
from attempt_meter import MeasuredModel,annotate
from pydantic_ai.capabilities.model_fallback import ModelFallback
from pydantic_ai.capabilities.retry_on_model_errors import RetryOnModelErrors

def try_another(r:ModelResponse)->bool:
    return r.text=='Needs a more specific answer.'

async def compare(sink,mode,observe):
    seen=[]
    async def answer(messages,info):
        n=len(seen)
        t=['Needs a more specific answer.','The unit is metres.'][n]
        seen.append(len(messages))
        return ModelResponse(parts=[TextPart(t)],usage=RequestUsage(input_tokens=11+n*6,output_tokens=3+n*2))
    def client(name):
        obj=FunctionModel(answer,model_name=name)
        return MeasuredModel(obj) if observe else obj
    if mode=='fallback':feature=ModelFallback(client('second'),fallback_on=try_another)
    else:feature=RetryOnModelErrors(retry_on=try_another,initial_delay=0,max_attempts=2)
    agent=Agent(client('first'),name='Example',capabilities=[feature])
    with sentry_sdk.new_scope()as scope:
        scope.set_new_propagation_context()
        result=await agent.run('Give the unit.')
    sentry_sdk.flush(timeout=3)
    observations=[]
    for s in sink.items:
        d={k:v['value']for k,v in s['attributes'].items()}
        if d['sentry.op']!='gen_ai.chat':continue
        observations.append({k:d.get(k) for k in ['gen_ai.usage.total_tokens','meter.count','meter.total','meter.delta','meter.result']}|{'status':s['status']})
    sink.items.clear()
    assert result.output=='The unit is metres.' and len(seen)==2
    return dict(policy=mode,observed=observe,history_sizes=seen,model=[14,22],
        framework=result.usage.input_tokens+result.usage.output_tokens,chats=observations)

async def exercise():
    sink=LocalOnly()
    sentry_sdk.init(dsn='https://abc@localhost/1',transport=sink,traces_sample_rate=1,before_send_span=annotate,
        send_client_reports=False,auto_session_tracking=False,data_collection={'gen_ai':{'inputs':False,'outputs':False}})
    socket.socket.connect=socket.socket.connect_ex=socket.create_connection=no_network
    return [await compare(sink,m,v) for m in ['retry','fallback']for v in [False,True]]
if __name__=='__main__':print(json.dumps(asyncio.run(exercise()),indent=2))
