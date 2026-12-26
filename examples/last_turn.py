"""Scripted, no-network counterexamples. All text in this file is synthetic."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from minimal import *
from pydantic_ai.exceptions import UnexpectedModelBehavior

async def exercise(sink,position,stop):
    calls=[]
    def reject(s):
        if stop=='fatal':raise ValueError('Local check aborted')
        if stop=='last' or s=='fallback':raise ModelRetry('Try another implementation.')
    async def reply(messages,info):
        i=len(calls)
        value=['fallback','replacement'][i]
        calls.append(value)
        return ModelResponse(parts=[TextPart(value)],usage=RequestUsage(input_tokens=23+i,output_tokens=4))
    class Check(AbstractCapability):
        async def after_model_request(self,ctx,*,request_context,response):
            if position=='inside':reject(response.text)
            return response
    agent=Agent(FunctionModel(reply),capabilities=[Check()],name='Fixture',retries=1)
    @agent.output_validator
    def accept(answer:str)->str:
        if position=='outside':reject(answer)
        return answer
    with sentry_sdk.new_scope() as scope:
        scope.set_new_propagation_context()
        try:
            r=await agent.run('Try a function.')
            outcome='accepted'
        except (ValueError,UnexpectedModelBehavior)as e:
            outcome=type(e).__name__
    sentry_sdk.flush(timeout=4)
    chats=[]
    for s in sink.items:
        a={k:v['value'] for k,v in s['attributes'].items()}
        if a.get('sentry.op')!='gen_ai.chat':continue
        chats.append(dict(status=s['status'],native=a.get('gen_ai.usage.total_tokens'),
                output='gen_ai.output.messages'in a,previous='fallback'in str(a.get('gen_ai.request.messages',''))))
    sink.items.clear()
    assert len(calls)==len(chats)
    return dict(location=position,fixture=stop,terminal=outcome,model=[27+i for i in range(len(calls))],chats=chats)

async def compare():
    sink=LocalOnly()
    sentry_sdk.init(dsn='https://abc@localhost/1',transport=sink,traces_sample_rate=1,
        send_client_reports=False,auto_session_tracking=False,data_collection={'gen_ai':{'inputs':True,'outputs':True}})
    socket.socket.connect=socket.socket.connect_ex=socket.create_connection=no_network
    return [await exercise(sink,p,test)for test in ('corrected','last','fatal')for p in ('inside','outside')]
if __name__=='__main__':
    print(json.dumps(asyncio.run(compare()),indent=2))
