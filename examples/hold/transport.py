from pathlib import Path
import sys,json,asyncio,datetime,time,os
dir0=Path(__file__).resolve().parent
sys.path.insert(0,str(dir0))
from direct import *
from helpers import normalize,scripted

def read(f):return json.loads(Path(f).read_bytes())
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
async def solve(card,flip,sink,grader,*,session=None,record=None,pulse=None,watch=True):
    live=session is not None
    assert live!=bool(record)
    requests=[];replies=[];t=time.monotonic()
    async def before(req):
        assert req.url.host==('127.0.0.1'if live else 'example.invalid')and req.url.path.endswith('/chat/completions')
        data=normalize(json.loads(req.content))
        assert data['model']==MODEL
        if not live and record.get('input'):assert digest(data)==record['input'][len(requests)],'request drift'
        requests.append(digest(data))
    async def after(res):
        await res.aread()
        if res.status_code!=200:raise RuntimeError('response '+str(res.status_code))
        value=res.json();choice=value['choices'][0];m=choice['message'];u=value['usage']
        assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
        units=[u['prompt_tokens'],u['completion_tokens'],(u.get('prompt_tokens_details')or{}).get('cached_tokens',0)]
        entry=dict(body=m.get('content'),calls=[c['function']for c in m.get('tool_calls')or []],usage=units,stop=choice['finish_reason'])
        replies.append(entry)
        if pulse:pulse(replies)
    def mock(req):
        i=len(requests)-1;ack=record['responses'][i]
        return httpx2.Response(200,json=scripted(i,ack.get('body'),ack['calls'],*ack['usage'],stop=ack['stop']))
    backend=httpx2.AsyncHTTPTransport(retries=0,trust_env=False)if live else httpx2.MockTransport(mock)
    async with httpx2.AsyncClient(transport=backend,trust_env=False,timeout=120,follow_redirects=False,event_hooks={'request':[before],'response':[after]})as http:
        cli=session(http)if live else AsyncOpenAI(api_key='unused',base_url='https://example.invalid/v1',http_client=http,max_retries=0)
        model=OpenAIChatModel(MODEL,provider=OpenAIProvider(openai_client=cli))
        facts,frames=await review(card,flip,sink,grader,model,replies,active=live,observe=watch)
    assert len(requests)==len(replies)
    facts['input']=requests
    return facts,frames

def pretend(name,x):
    return dict(body=None,calls=[dict(name=name,arguments=json.dumps(x))],usage=[400,22,39],stop='tool_calls')

def connect(profile):
    answer=read(profile)
    assert answer['model_name']==MODEL
    def create(http):
        return AsyncOpenAI(http_client=http,api_key=answer['api_key'],base_url='http://127.0.0.1:8090/v1',max_retries=0)
    return create
async def trial():
    d=dir0.parent
    sink=setup()
    c=read(d.parent/'live-study/source/pilot.json')
    def passed(n):return n==2
    choices=['A','B']
    simulated=dict(responses=[pretend('read_pair',dict(format='full'))]+[pretend('nominate',dict(candidate=k,reason='Independent control'))for k in choices])
    got,frames=await solve(c,0,sink,passed,record=simulated)
    assert got['db']==dict(inside=[1,2],key=[1],after=[2])
    print('Fixture',got['db'],len(frames),flush=True)
    if len(sys.argv)>1:
        f=connect(sys.argv[1])
        def capture(answers):put(d/'check/interim.json',answers)
        live,nodes=await solve(c,0,sink,passed,session=f,pulse=capture)
        put(d/'check/pilot.json',live);put(d/'check/pilot.frames.json',nodes)
        again,other=await solve(c,0,sink,passed,record=live)
        assert all(live[k]==again[k]for k in ('db','actions','nominees','result','input','responses'))
        print('Calibration',live['ms'],live['actions'],live['db'],[o['usage']for o in live['responses']],flush=True)
if __name__=='__main__':asyncio.run(trial())
