"""Two blind single-version decisions for each frozen proposal, working with a separate push receiver."""
from pathlib import Path
import sys,os,collections,asyncio,random,copy,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
from bus import Bus,number,POLICIES,clock,inspect,sendmsg
def convert(frames):
    # The signal can only see the approval and committed receipt spans.
    d={p:[]for p in POLICIES}
    for item in frames:
        if item['status']!='ok':continue
        f=decode(item);op=f['sentry.op']
        if op=='test.ruling':
            for v in d.values():v.append({'type':'decision','choice':f['check.choice']})
        if op=='test.preview':
            for v in d.values():v.append({'type':'provisional','choice':f['check.choice']})
        if op=='broker.receipt'and f['check.terminal']:
            d[POLICIES[f['check.lane']-1]].append({'type':'closed','effect':f['check.effect']})
    return d
def metrics(events):
    ops=convert(events)
    return {k:dict(signal=audit(v),prior=stale_gate(v))for k,v in ops.items()}
def verify_graph(frames):
    assert len(set(e['trace_id']for e in frames))==1
    ids={e['span_id']for e in frames}
    assert len(ids)==len(frames)
    assert sum(not e.get('parent_span_id')for e in frames)==1
    assert all(not e.get('parent_span_id')or e['parent_span_id'] in ids for e in frames)
def offsets(seq):
    prng=random.Random(20261227+seq)
    return [prng.randrange(0,160) for _ in range(3)]
async def run_one(bus,folder,sink,job,index,demo=False):
    seq=job['seq'];n=seq*2+index;group='fixture'if demo else'live';key=job['key']
    file=home/'runs/author'/str(seq)/('version-'+str(index+1)+'.json')
    rows=load(file) if not demo else [dict(n=i+1,valid=True,expect='x',actual='y',inputs=['a']) for i in range(4)]
    if not demo:
        assert sig(rows)==load(file.parent/'done.json')['receipts'][index]
    request=memo(key,rows);actual=[];pending=[];late=[];mark=clock()
    sink.labels={'gate.scenario':'cross-worker','gate.mode':group,'check.sequence':n,'check.job':seq,'check.slot':index+1}
    async def ask(messages,info):
        assert not actual and len(info.output_tools)==1
        rec=await asyncio.to_thread(model.ask,request,'judge')if not demo else dict(data=dict(pick=3,property='Demo'),usage=[12,3,0])
        store(folder/'review.json',rec);actual.append(rec)
        return response('file_finding',rec['data'],rec)
    async def file_finding(pick:int,property:str)->dict:
        chosen=admitted(rows,pick)
        with sdk.start_span(name='Final review intent',attributes={'sentry.op':'test.ruling','check.choice':chosen,'check.requested':pick}):pass
        return dict(final=chosen,pick=pick)
    agent=Agent(FunctionModel(ask,model_name='codex-cli'),name='Evidence reviewer',retries=0,capabilities=[OutputSteps()],
       output_type=ToolOutput(body(file_finding),name='file_finding',strict=True,sequential=True))
    waits=offsets(n)
    with sdk.new_scope()as sc:
        sc.set_new_propagation_context();sc.set_conversation_id('review-'+str(n))
        with sdk.start_span(name='Deliver a review',attributes={'sentry.op':'review.delivery'}):
            with sdk.start_span(name='Check unverified predictions',attributes={'sentry.op':'test.preview'}) as initial:
                early=first(rows);initial.set_attributes({'check.choice':early})
                if early:pending.append(await bus.publish(sendmsg(n,'eager','early',early,group,delay=waits[0])))
            result=await agent.run('Report a demonstrable discrepancy or hold.',usage_limits=UsageLimits(request_limit=1))
            v=result.output;selection=v['final'];when=clock()
            lanes=list(POLICIES)
            if n%2:lanes.reverse()
            for j,p in enumerate(lanes):pending.append(await bus.publish(sendmsg(n,p,'closing',selection,group,delay=waits[j+1])))
            events,remote=await bus.settled(n,pending)
            sink.items.extend(remote)
    sdk.flush(timeout=4);frames,sink.items=sink.items,[]
    store(folder/'spans.json',frames);verify_graph(frames);verify(frames,actual[0],n)
    verdict=metrics(frames)
    store(folder/'signal.json',verdict)
    # Independent database read is intentionally later and cannot affect the trace-only call.
    seen=inspect(bus.folder/'ledger.db',n)
    assert all(r['actions']<=1 and r['commits']==1 for r in seen.values())
    record=dict(seq=n,job=seq,slot=index+1,early=early,final=selection,requested=v['pick'],mode=group,
         times=[mark,when,clock()],delay=waits,history=events,store=seen,signal=verdict,model_input=sig(request),
         acked=pending,done=now(),latency=round(clock()-mark,2))
    store(folder/'done.json',record)
    print('Complete',n,len(frames),'spans',len(pending),'messages',flush=True)
async def main(demo):
    plan0=load(base/'design.json');assert plan0==plan()
    sink=setup()
    tree=home/('smoke'if demo else 'runs')
    if not demo:assert all((tree/'author'/str(v['seq'])/'done.json').is_file()for v in plan0['jobs'])
    async with Bus(tree/('bus-'+str(time.time_ns())))as service:
        for v in plan0['jobs'][:1 if demo else None]:
            for ix in range(2):
                seq=v['seq']*2+ix
                fold=tree/('check-demo-'+str(time.time_ns())if demo else'review')/str(seq)
                if (fold/'begin.json').exists():continue
                store(fold/'begin.json',dict(at=now(),job=v['seq'],slot=ix+1,service=service.folder.name))
                try:await run_one(service,fold,sink,v,ix,demo)
                except Exception as e:
                    store(fold/'error.json',dict(at=now(),kind=type(e).__name__))
                    raise
if __name__=='__main__':asyncio.run(main(sys.argv[1]=='smoke'))
