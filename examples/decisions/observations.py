"""Four contexts on one already diagnosed case. No answer becomes a prompt."""
from pathlib import Path
import sys, argparse, datetime as dt
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wire import *
import assay
folder=h.parent;book=folder/'study';case=folder.parent/'case'
variant_names=('short','precise','omit','source')
line='cls._increment_string increments a final number and otherwise returns its input.'
correct='cls._increment_string increments the last run of digits, even before trailing text, and otherwise returns its input.'
def request(arm):
    d=read(case/'saved.json');s=d['messages'][1]['content']
    assert s.count(line+'\n')==1
    hook=dict(short=line,precise=correct,omit='',source=(case/'source.txt').read_text('utf8').rstrip())[arm]
    d['messages'][1]['content']=s.replace(line+'\n',hook+'\n' if hook else '')
    return d

class Menu(AbstractCapability):
    def __init__(self,events):super().__init__();self.events=events
    def get_model_settings(self):
        def options(ctx):
            opts={'chat_template_kwargs':{'enable_thinking':False}}
            if not self.events:opts['tool_choice']='required'
            return {'extra_body':opts}
        return options
    async def prepare_tools(self,ctx,tool_defs):
        return [] if self.events else tool_defs

ACTUAL=['precise','short','source']
def test_edit(source):
    runner=os.environ['CHECK_PY']
    env={k:v for k,v in os.environ.items()if k.upper()in('SYSTEMROOT','SYSTEMDRIVE','WINDIR','TEMP','TMP','COMSPEC','PATHEXT','CHECK_PY')}
    task=subprocess.run([runner,'-I','-B','-X','utf8',str(h/'assay.py')],input=source.encode(),
                 cwd=folder,env=env,capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if task.returncode:raise RuntimeError(task.stderr.decode('utf8','replace')[-169:])
    return json.loads(task.stdout)
def metrics(val):
    out={'repair.reason':val['category'],'repair.staged':int(val['category']not in ('unavailable','rejected'))}
    if out['repair.staged']:
        out.update({'repair.suite':int(val['suite']['code']==0),'repair.small':val['small']['failures'],
                  'repair.extra':val['new']['failures'],'repair.keep':val['small']['keep'],
                  'repair.advance':val['small']['advance'],'repair.clear':int(val['category']=='complete')})
    return out
async def collect(job,sink,*,connect=None,saved=None,script=None):
    live=bool(connect)
    assert int(live)+int(saved is not None)+int(script is not None)==1
    arm=job['arm'];replay=job.get('replay',False);req=request(arm if replay else 'omit');events=[]
    sink.labels={'gate.scenario':'helper-permit' if replay else 'dependency-tool','gate.mode':'live'if live else'replay','gate.variant':arm,
                 'repair.trial':job['index'],'repair.block':job['block']}
    sink.role=arm
    sent=[];replies=[];checks=[]
    async def before(r):
        assert r.url.host==('127.0.0.1'if live else'example.invalid')and r.url.path.endswith('/chat/completions')
        body=normalize(json.loads(r.content))
        if replay:assert req==body
        elif saved:assert body==saved['requests'][len(sent)]
        sent.append(body)
    async def after(r):
        await r.aread()
        if r.status_code!=200:raise RuntimeError('Model delivery')
        value=r.json();msg=value['choices'][0];m=msg['message'];u=value['usage']
        usage=[u['prompt_tokens'],u['completion_tokens'],(u.get('prompt_tokens_details')or{}).get('cached_tokens',0)]
        assert sum(usage[:2])==u['total_tokens']
        replies.append(dict(body=m.get('content'),calls=[z['function']for z in m.get('tool_calls')or []],usage=usage,stop=msg['finish_reason']))
        if live:put(book/'arrivals'/(arm+'-'+str(len(replies))+'.json'),replies[-1])
    def from_buffer(req0):
        x=script[len(sent)-1] if script is not None else saved['responses'][len(sent)-1]
        return httpx2.Response(200,json=scripted(len(sent)-1,x['body'],x['calls'],*x['usage'],stop=x['stop']))
    tr=httpx2.AsyncHTTPTransport(retries=0,trust_env=False)if live else httpx2.MockTransport(from_buffer)
    async with httpx2.AsyncClient(transport=tr,trust_env=False,follow_redirects=False,timeout=140,event_hooks={'request':[before],'response':[after]})as http:
        client=connect(http)if live else AsyncOpenAI(api_key='unused',http_client=http,base_url='https://example.invalid/v1',max_retries=0)
        model=OpenAIChatModel(MODEL,provider=OpenAIProvider(openai_client=client))
        def read_helper()->str:
            """Inspect the version library's number-increment helper."""
            events.append(arm)
            return {'precise':correct,'short':line,'source':(case/'source.txt').read_text('utf8').rstrip(),'omit':''}[arm]
        instruction=req['messages'][0]['content']+(''if replay else ' First call read_helper once. After reading its result, supply the requested replacement.')
        options={}if replay else {'tools':[Tool(read_helper,sequential=True)]}
        caps=[RejectedAnswers()]if replay else [Menu(events),RejectedAnswers()]
        app=Agent(model,name='Verify context',instructions=instruction,retries=0,capabilities=caps,**options)
        def assess(source):
            with sdk.start_span(name='Check behavior and tests',attributes={'sentry.op':'repair.assess'})as span:
                v=test_edit(source)
                span.set_attributes(metrics(v));checks.append(v)
        @app.output_validator
        def validate(result:str)->str:
            assess(result)
            return result
        opts={'temperature':0.0,'max_tokens':680,'parallel_tool_calls':False,'extra_body':{'chat_template_kwargs':{'enable_thinking':False}}}
        with sdk.new_scope()as sc:
            sc.set_new_propagation_context();sc.set_conversation_id('helper-'+str(job['index']))
            t0=time.perf_counter()
            try:await app.run(req['messages'][1]['content'],model_settings=opts,usage_limits=UsageLimits(request_limit=1 if replay else 2))
            except (UnexpectedModelBehavior,UsageLimitExceeded):
                if not checks and replies:assess(replies[-1]['body']or'')
            ms=round(1000*(time.perf_counter()-t0),3)
    assert len(checks)==1 and len(replies)==len(sent)==(1 if replay else 2)and (replay or len(events)==1)
    sdk.flush(timeout=4)
    nodes,sink.items=sink.items,[]
    result=dict(job=job,live=live,requests=sent,responses=replies,outcome=checks[0],ms=ms)
    if saved:assert all(result[k]==saved[k]for k in ('job','requests','responses','outcome'))
    return result,nodes

def signature():
    return {p.name:digest(p.read_bytes())for p in sorted(h.glob("*.py"))}
async def main(opts):
    sink=setup()
    if opts.mode=='run':
        assert read(folder/'checks/method.json')==signature()
        config=read(opts.profile)
        assert config['model_name']==MODEL
        def connect(http):
            return AsyncOpenAI(api_key=config['api_key'],http_client=http,base_url='http://127.0.0.1:8090/v1',max_retries=0)
    if opts.mode=='replay':
        groups=read(folder.parent/'study/method.json')['order']
        for job in groups:
            n=str(job['index']);file=folder.parent/'study/live'/(n+'.json')
            assert read(folder.parent/'study/sealed.json')[n]==digest(file.read_bytes())
            original=read(file)
            dest=book/'control'/(n+'.json')
            if dest.is_file():continue
            result,nodes=await collect({**job,'replay':True},sink,script=[original['response']])
            assert result['responses'][0]==original['response'] and digest(encode(result['requests'][0]))==original['request']
            if job['arm']!='source':
                assert result['outcome']==original['outcome']
            else:assert result['outcome']['category']=='complete'and original['outcome']['category']=='rejected'
            put(dest,result);put(dest.with_suffix('.spans.json'),nodes)
            print(n,job['arm'],result['outcome']['category'],len(nodes),flush=True)
        return
    for i,arm in enumerate(ACTUAL,1):
        j=dict(index=i,block=0,arm=arm)
        record=book/'live'/(arm+'.json')
        if opts.mode=='check':
            first=dict(body=None,calls=[dict(name='read_helper',arguments='{}')],usage=[12,5,0],stop='tool_calls')
            script=[first,read(folder.parent/'study/live/1.json')['response']]
            result,nodes=await collect(j,sink,script=script)
            assert result['outcome']['category']=='complete'
            assert len(nodes)==7 and sum(attrs(s)['sentry.op']=='gen_ai.execute_tool' for s in nodes)==1
            assert len(result['requests'][0]['messages'])==2
            assert [m['content']for m in result['requests'][1]['messages']if m['role']=='tool']==[{'precise':correct,'short':line,'source':(case/'source.txt').read_text('utf8').rstrip()}[arm]]
            print('check',arm,len(nodes))
        elif opts.mode=='run':
            if record.exists():continue
            print('start',arm,flush=True)
            result,nodes=await collect(j,sink,connect=connect)
            put(record,result);put(record.with_suffix('.spans.json'),nodes)
            print(arm,len(nodes),[z['usage']for z in result['responses']],result['ms'],flush=True)
        elif opts.mode=='verify':
            result,nodes=await collect(j,sink,saved=read(record))
            print(arm,len(nodes),result['outcome']['category'])
    if opts.mode=='check':put(folder/'checks/method.json',signature())
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode');parser.add_argument('--profile',type=Path)
    asyncio.run(main(parser.parse_args()))
