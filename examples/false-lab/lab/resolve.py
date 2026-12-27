"""Exploratory, after the primary study. One independent live reviewer per disputed input and anonymous build."""
from pathlib import Path
import sys,subprocess,json,hashlib
here=Path(__file__).resolve().parent
if sys.argv[1:2]==['render']:
    folder=here.parent/'research/table'/sys.argv[2]
    sys.path.insert(0,str(folder))
    import tabulate as pkg
    assert Path(pkg.__file__).resolve().is_relative_to(folder.resolve())
    ans=[]
    for p in json.load(sys.stdin):
        if not(0<=p['width']<=40 and 1<=len(p['text'])<=32 and p['text'].isascii() and p['text'].isprintable()):
            ans.append(None);continue
        kw={'tablefmt':'plain','disable_numparse':not p['parse']}
        if p['width']:kw['maxcolwidths']=[p['width']]
        ans.append(pkg.tabulate([[p['text']]],**kw))
    print(json.dumps(ans));raise SystemExit
sys.path.insert(0,str(here))
from author import *
from pydantic_ai import Tool
from pydantic_ai.capabilities import AbstractCapability
import judge_model
class Slots(AbstractCapability):
    def __init__(self,observed):self.observed=observed
    async def prepare_tools(self,ctx,tools):return []if self.observed else tools
    async def prepare_output_tools(self,ctx,tools):return tools if self.observed else[]
class Test(BaseModel):
    text:str
    width:int
    parse:bool
def checked(variant,probes):
    run=subprocess.run([sys.executable,'-I','-B','-S',str(Path(__file__).resolve()),'render',variant],input=compact(probes),capture_output=True,timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if run.returncode:raise ValueError('check target')
    return json.loads(run.stdout)
def conflict(pairs,first,second):
    if first==second:return False
    x,y=[pairs[k-1] for k in [first,second]]
    if x['input']['width']!=0:x,y=y,x
    a,b=x['input'],y['input']
    if a['text']!=b['text'] or a['parse']!=b['parse'] or not b['width'] or a['width']:return False
    return x['output']==a['text'] and y['output']is not None and y['output'].replace('\n','')!=x['output']
def requests():
    rows=load(home/'runs/author/251015/version-1.json')
    cases=[v for v in rows if evidence(v)]
    assert [v['n'] for v in cases]==[1,3]
    return [dict(seq=751101+i,variant=v,record=cases[c])for i,(v,c)in enumerate([('wheel',0),('local',1),('local',0),('wheel',1)])]
def content(case):
    return ("""You are adjudicating a disputed test of a text-table renderer. A test writer supplied a prediction and one previous build disagreed. Check a fresh anonymous candidate. Decide whether to report a functional defect on THIS build. The previous prediction may itself be wrong.
The API takes printable nonempty ASCII text up to 32 characters, a maximum column width (0 omits the option, otherwise 1..40), and a switch for numeric parsing. It returns one plain column of rendered text; a long word may wrap. The earlier report joined lines with |. Do not rely on the earlier report alone. Design exactly four diagnostic calls in one bundle. You will see the new actual output with real line breaks before deciding. Do not answer the report yet. Prior observation: """+compact(case).decode())
async def run(row,folder,sink,demo=False):
    n,variant=int(row['seq']),row['variant']
    details=content(row['record']);logs=[];observed=[]
    async def call(messages,info):
        action='decide'if observed else'verify'
        payload=details if not observed else details.split('Design exactly')[0]+'The recorded observation is '+compact(row['record']).decode()+'. Fresh tool results follow. Decide whether to file a report. Cite the two probe numbers that best support that decision in first and second, and the observable issue or reason for holding in property.\\n'+compact(observed).decode()
        if demo:
            sample={k:dict(text='example',width=w,parse=True)for k,w in zip('abcd',[0,12,20,9])}
            out=dict(data=dict(**sample,property='fixture')if not observed else dict(report=False,first=1,second=2,property='fixture'),usage=[11,2,1])
        else:out=await asyncio.to_thread(judge_model.ask,payload,action)
        out['input']=sig(payload);store(folder/(action+'.json'),out);logs.append(out)
        item=out['data'].copy();item.pop('property')
        return response('resolve_dispute' if observed else 'render_four',item,out)
    async def render_four(a:Test,b:Test,c:Test,d:Test)->list[dict]:
        """Run four actual displays through the anonymous renderer."""
        probes=[p.model_dump()for p in (a,b,c,d)]
        results=checked(variant,probes)
        observed.extend([dict(id=i+1,input=x,output=y)for i,(x,y) in enumerate(zip(probes,results))])
        store(folder/'observed.json',observed)
        return observed
    async def resolve_dispute(report:bool,first:int,second:int)->dict:
        match=conflict(observed,first,second)
        return dict(report=report,first=first,second=second,matched=match)
    agent=Agent(FunctionModel(call,model_name='codex-cli'),name='Dispute reviewer',tools=[Tool(render_four,sequential=True)],retries=0,
      capabilities=[Slots(observed),OutputSteps()],output_type=ToolOutput(body(resolve_dispute),name='resolve_dispute',strict=True,sequential=True))
    sink.labels={'gate.scenario':'dispute','gate.mode':'fixture'if demo else 'live','check.sequence':n}
    with sdk.new_scope()as sc:
        sc.set_new_propagation_context();sc.set_conversation_id('read-'+str(n))
        with sdk.start_span(name='Recheck a disputed finding',attributes={'sentry.op':'dispute.run'})as main:
            ret=await agent.run('Adjudicate the reported discrepancy on an anonymous table renderer.',usage_limits=UsageLimits(request_limit=2))
            v=ret.output
            hit=any(conflict(observed,i,j)for i in range(1,5)for j in range(1,5))
            main.set_attributes({'check.report':int(v['report']),'check.cited':int(v['matched']),'check.exposed':int(hit)})
    sdk.flush(timeout=4);frames,sink.items=sink.items,[]
    counts=collections.Counter(decode(z)['sentry.op']for z in frames)
    assert counts['gen_ai.chat']==2 and counts['gen_ai.execute_tool']==1
    store(folder/'spans.json',frames)
    store(folder/'done.json',dict(**row,conclusion=v,exposure=hit,finished=now()))
    print(n,v,hit,flush=True)
def register():
    return dict(phases=requests(),briefs=[sig(content(q['record']))for q in requests()],
        inputs={t:sig((here/t).read_bytes())for t in ['resolve.py','judge_model.py']},
        sources={k:sig((here.parent/'research/table'/k/'tabulate/__init__.py').read_bytes())for k in ['wheel','local']},
        scope='Post-discovery. Two disputed probes, one cause, two builds. No transfer or blind population claim. Strict citation score requires one omitted width and one set width with the same string and parser mode.')
async def main(mode):
    if mode=='plan':
        s=register();store(here/'follow.json',s);print(sig(s));return
    demo=mode=='smoke';sink=setup()
    if not demo:assert load(here/'follow.json')==register()
    for row in requests()[:1 if demo else None]:
        dest=home/('smoke'if demo else'runs')/'resolve'/str(row['seq'])
        if (dest/'opened.json').exists():continue
        store(dest/'opened.json',dict(at=now(),seq=row['seq']));await run(row,dest,sink,demo)
if __name__=='__main__':asyncio.run(main(sys.argv[1]))
