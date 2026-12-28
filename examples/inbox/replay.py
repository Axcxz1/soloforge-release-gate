"""Only the publication run imports the SDK. Every model choice is an existing recorded number.
The observation fields are emitted separately, with no correctness label in either one.
"""
import sys,os,datetime,json,random,collections,hashlib,time
from pathlib import Path
from contextlib import nullcontext,contextmanager
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base),str(base/'lab')]
from contract import read,write,data,digest
from intervene import run
from delivery_guard import reconcile,self_test
def allocation(study):
    group=1 if study=='paired' else 2
    schedule=[dict(row=r['seq'],phase=p) for r in data(study)for p in ['first','close']]
    # Deterministic for reproduction. Only unrelated numeric keys are inputs to the monitor.
    random.Random(185903+group).shuffle(schedule)
    return {str(group*1000+850000+i+1):r for i,r in enumerate(schedule)}
def measurement(op,item,value,extra=None):
    if not online:return
    props={'sentry.op':op,'check.key':int(item),'check.value':value}
    if extra:props.update(extra)
    with sdk.start_span(name={'pickup.order':'Record approval','pickup.received':'Record worker readback'}[op],attributes=props):pass
def trial(part,unit,handoff):
    a=int(unit)
    measurement('pickup.order',a,part['final'])
    obs=run(part['stages'],part['final'],handoff)
    # The worker signalled its own read after the data connection closed.
    # The parent independently reopens both SQLite files for scoring.
    r=obs['worker']
    measurement('pickup.received',a,r['repair'],{'check.late':r['late'],'check.draft':r['draft']})
    return dict(id=a,source=part['seq'],mode=handoff,goal=part['final'],db=obs['ledger'],sender=obs['sender'],receipt=r,watched_polls=obs['poll'])
def collect(study,path):
    group=1 if study=='paired' else 2
    layout=allocation(study)
    jobs={v['seq']:v for v in data(study)}
    results=[]
    if online:sink.labels={'gate.scenario':'inbox-pair','gate.mode':'replay','check.set':group}
    with sdk.new_scope()if online else nullcontext() as scope:
        if online:scope.set_new_propagation_context()
        with sdk.start_span(name='Replay pickup order',attributes={'sentry.op':'pickup.series'}) if online else nullcontext():
            for k,params in layout.items():
                results.append(trial(jobs[params['row']],k,params['phase']))
    if online:
        sdk.flush(timeout=4);frames,sink.items=sink.items,[]
        write(path/'spans.json',frames)
        assert len(set(z['trace_id']for z in frames))==1
        assert len(frames)==1+len(results)*2
    write(path/'schedule.json',layout)
    write(path/'ledger.json',results)
    write(path/'roster.json',[v['id']for v in results])
    if study=='paired':
        assert len(jobs)==32 and len(set(a['job']for a in jobs.values()))==16
    else:
        assert len(jobs)==30 and not {a['job']for a in data('paired')} & {a['job']for a in jobs.values()}
    for record in results:
        assert record['sender']['repair']==record['goal']
        assert record['db']==record['receipt']
        assert record['db']['late']==record['db']['draft']==record['goal']
        if study=='paired' and (base/'previous.json').is_file():
            val=read(base/'previous.json')[str(record['source'])]['before'if record['mode']=='first'else'after']
            assert val==record['db']['repair']
    print(study,len(results),'decision and receiver pairs recorded.',flush=True)
def main():
    global online,sdk,sink
    online='--capture'in sys.argv
    if online:
        from recorder import sdk,setup
        sink=setup()
    self_test()
    for s in ('paired','extension'):
        dest=base/('capture'if online else 'recreated')/s
        if online and dest.exists():raise ValueError('Capture exists')
        collect(s,dest)
if __name__=='__main__':main()

