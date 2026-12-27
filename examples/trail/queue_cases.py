"""Turn disagreements into an audit queue before opening the detached argument registry."""
from pathlib import Path
import hashlib, json, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from locate import read,diagnose,ingest,group,one
def route(decision):
    cases={}
    for r in decision['rows']:
        if r['signal']!='alert':continue
        # Holds are delivery violations. A replacement also yields two examples to execute.
        if not (r['chosen'] and r['received']):continue
        topic=r['job'],r['chosen'],r['received']
        if topic not in cases:cases[topic]=dict(job=r['job'],selected=r['chosen'],received=r['received'],sources=[])
        cases[topic]['sources'].append([r['review'],r['slot']])
    for t in cases.values():
        t['repeat']=len({v[1]for v in t['sources']})==2
    return sorted(cases.values(),key=lambda x:(not x['repeat'],x['job']))
def select(folder):
    decision=diagnose(*ingest(folder),read(folder/'roster.json'))
    return route(decision)
def unpack(picks,registry):
    examples=[]
    for q in picks:
        suite=registry[str(q['job'])]
        pair=[suite['inputs'][q[k]-1] for k in ['received','selected']]
        examples.append({**q,'adapter':suite['api'],'examples':pair})
    return examples
if __name__=='__main__':
    f=Path(sys.argv[1])
    if not (f/'inputs.json').exists():
        # Routing only mode has no access to argument values.
        print(json.dumps(select(f/'explore'),sort_keys=True))
    else:
        print(json.dumps(unpack(select(f/'explore'),read(f/'inputs.json')),indent=2))
