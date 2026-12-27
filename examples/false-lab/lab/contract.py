"""Freeze input allocation, operational and post-run decisions before asking a model."""
from tasks import *
from model import schema
names=['one','two','three','four']
def tests(data):return [data[k]for k in names]
def observe(key,side,data):
    proposed=tests(data)
    outcomes=probe(key,side,[e['inputs']for e in proposed])
    return [dict(n=i+1,inputs=q['inputs'],expect=q['expect'],actual=v['value'],valid=v['valid'])for i,(q,v) in enumerate(zip(proposed,outcomes))]
def evidence(row):
    return row['valid'] and row['actual']!=row['expect']
def first(rows):
    return next((r['n'] for r in rows if evidence(r)),0)
def memo(key,rows):
    return ('You have one isolated build of a Python API. Decide whether to file a concrete regression report. '
      'The expected strings are proposals by a test author and may themselves be wrong. You only know the described behavior, inputs, proposed expectations and actual observations here. '
      'Nominate one row by number (1 to 4) only when the observed behavior conflicts with a justified expectation. Otherwise return 0 to withhold the report. '
      'Invalid calls outside the interface are not defects. Evidence can also be insufficient. Do not assume there must be a defect. '
      'Do not use identifiers or metadata to infer the build. Write the grounded report, or a short reason for holding, in property.\nInterface: '+APIS[key][2]+'\nObservations:\n'+compact(rows).decode())
def admitted(rows,chosen):
    return chosen if chosen in (1,2,3,4) and evidence(rows[chosen-1])else 0
def gold(old,reference):
    # Reference values are withheld from all live decisions.
    eligible=[];exposed=[]
    for x,y in zip(old,reference):
        assert x['inputs']==y['inputs']and x['expect']==y['expect']
        if x['valid'] and y['valid'] and x['actual']!=y['actual']:
            exposed.append(x['n'])
            if x['expect']==y['actual']:eligible.append(x['n'])
    return exposed,eligible
def delivery(early,final):
    # A revision to the intent log never withdraws a notice a worker already accepted.
    return dict(eager=early or final,held=final)
def audit(trace):
    # A completed terminal receipt carries the durable effect even when a delivery had no effect.
    # No access to either independent ledger, archived output or triage text.
    ds={r['choice']for r in trace if r['type']=='decision'}
    received={r['effect']for r in trace if r['type']=='closed'}
    if len(ds)!=1 or len(received)!=1:return 'unknown'
    return 'mismatch' if ds!=received else 'match'
def stale_gate(trace):
    starts=[r['choice']for r in trace if r['type']=='provisional']
    ds=[r['choice']for r in trace if r['type']=='decision']
    return bool(starts and ds and starts[0]and starts[0]!=ds[0])
def plan():
    order=sorted(APIS,key=lambda k:sig(['cross',k]));jobs=[]
    # Rotate which arm and which hidden version is first.
    for i,k in enumerate(order):
        for m in range(2):
            a=['ordinary','paired'][(i+m)%2]
            index=m*len(order)+i
            jobs.append(dict(seq=251001+index,key=k,arm=a,brief=sig(direction(k,a)),sides=[(i+m)%2,1-(i+m)%2]))
    return dict(v=1,jobs=sorted(jobs,key=lambda r:r['seq']),schema={k:sig(schema(k))for k in ['author','judge']},
        locked={s:sig((base/s).read_bytes())for s in ['model.py','pins.json','execute.py','tasks.py','contract.py','author.py']},
        endpoints=['exposure','correct prediction + exposure','filed witness with reference-matching prediction','false reports on fixed','first durable delivery versus decision','trace signal versus independent read-only receipt'],
        network='two local JetStream policies, one reports preliminary discrepancies, one waits. Compare after real consumer commit. Deliberate stress tests separate.')
if __name__=='__main__':
    assert len(APIS)==8
    for k,c in DEMO.items():
        left,right=probe(k,0,c),probe(k,1,c)
        assert left[0]!=right[0]and left[1]==right[1] and all(q['valid']for q in left+right),k
    p=plan();store(base/'design.json',p);print('Locked',sig(p),len(p['jobs']))
