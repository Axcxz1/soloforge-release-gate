"""Orthogonal transport fault controls. All broker deliveries are real, decisions are assigned."""
import sys,asyncio,time,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from review import *
from bus import labels
def roster():
    pairs=[(0,0),(0,1),(1,1),(2,4),(3,0)]
    tests=[]
    for j,(early,final) in enumerate(pairs):
        for fault in ['none','rollback','lost-ack','duplicate','out-of-order','wrong-wire']:
            tests.append(dict(early=early,final=final,fault=fault))
    tests.extend([dict(early=2,final=1,fault='exit'),dict(early=0,final=0,fault='exit')])
    random.Random(51831).shuffle(tests)
    return [dict(**r,seq=640101+i,delays=[random.Random(790001+i*5+j).randint(0,92)for j in range(3)])for i,r in enumerate(tests)]
async def test(service,sink,trial):
    job=trial['seq'];pre=trial['early'];final=trial['final'];rule=trial['fault']
    group='challenge';sink.labels=labels(job,group)
    schedule=trial['delays'];seqs=[]
    async def publish(lane,tag,v,fault,delay):
        m=sendmsg(job,lane,tag,v,group,fault=fault,delay=delay)
        order=await service.publish(m);seqs.append(order)
        if rule=='duplicate':assert await service.publish(m)==order
    with sdk.new_scope()as sc:
        sc.set_new_propagation_context()
        with sdk.start_span(name='Check a transport fault',attributes={'sentry.op':'probe.order'}):
            with sdk.start_span(name='Check unverified predictions',attributes={'sentry.op':'test.preview','check.choice':pre}):
                if pre and rule!='out-of-order':await publish('eager','early',pre,'none',schedule[0])
            with sdk.start_span(name='Final review intent',attributes={'sentry.op':'test.ruling','check.choice':final}):pass
            await publish('eager','closing',final,'none',schedule[1])
            sent=final if rule!='wrong-wire'else 1+final%4
            await publish('held','closing',sent,rule if rule in ('lost-ack','rollback','exit')else'none',schedule[2])
            if pre and rule=='out-of-order':await publish('eager','early',pre,'none',schedule[0])
            histories,remote=await service.settled(job,seqs)
            sink.items.extend(remote)
    sdk.flush(timeout=4);frames,sink.items=sink.items,[]
    verify_graph(frames);signals=metrics(frames)
    actual=inspect(service.folder/'ledger.db',job)
    assert actual['held']['inbox']==sent
    assert actual['eager']['inbox']==(final if rule=='out-of-order'else pre or final)
    assert all(actual[k]['commits']==1 and actual[k]['actions']<=1 for k in POLICIES)
    if rule in ('lost-ack','exit','rollback'):assert any(v['attempt']>1 for v in histories)
    return dict(case=trial,acknowledged=seqs,history=histories,store=actual,signal=signals,fields=convert(frames)),frames
async def main():
    plan=roster();store(base/'faults.json',plan)
    if 'freeze'in sys.argv:print('Fault schedule',sig(plan));return
    sink=setup()
    async with Bus(home/'runs'/('faultbus-'+str(time.time_ns())))as service:
        for row in plan:
            folder=home/'runs/fault'/str(row['seq'])
            if (folder/'done.json').exists():continue
            res,events=await test(service,sink,row)
            store(folder/'spans.json',events);store(folder/'done.json',res)
            print(row['seq'],row['fault'],len(res['history']),flush=True)
if __name__=='__main__':asyncio.run(main())
