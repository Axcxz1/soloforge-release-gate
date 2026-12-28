"""Stage one of the audit. Reads the exported numeric Explore tables plus the registered key lists.
No recorded state, approvals from disk, schedule tags, or SQL truth as input. Standard library only.
"""
from pathlib import Path
import sys,json,hashlib,re,argparse
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))
from delivery_guard import reconcile,self_test
def take(src,prefix):
    rows=[]
    for page in ['first','last']:
        file=src/(prefix+'-'+page+'.json')
        table=json.loads(file.read_bytes())['cells']
        labels=table[0]
        assert labels[1:3]==['check.key','check.value'] and labels[-1]=='count(spans)'
        for row in table[1:]:
            if len(row)!=len(labels):raise ValueError(file.name)
            rows.append({k:int(str(v).replace(',','')) for k,v in zip(labels,row)if k})
    return rows
def monitor(src):
    out={}
    for dataset,n in [('paired','1'),('extension','2')]:
        keys=json.loads((src/('keys'+n+'.json')).read_bytes())
        a=take(src,'decide'+n);b=take(src,'received'+n)
        decisions=[(r['check.key'],r['check.value']) for r in a]
        inbox=[(r['check.key'],r['check.value']) for r in b]
        late=[(r['check.key'],r['check.late']) for r in b]
        draft=[(r['check.key'],r['check.draft']) for r in b]
        assert all(x in keys for x,v in decisions+inbox)
        flags={}
        for policy,receipts in [('overwrite',inbox),('private',draft),('defer',late),('withhold',[])]:
            flags[policy]=reconcile(keys,decisions,receipts)
        flags['dup']=reconcile(keys,decisions,inbox+inbox)
        assert flags['dup']==flags['overwrite']
        flags.pop('dup')
        out[dataset]=flags
    return out
def summarize(h):
    return {k:sum(z['status']==k for z in h)for k in ('match','mismatch','unknown')}
def counts(result):return {g:{k:summarize(v) for k,v in tests.items()}for g,tests in result.items()}
def encoded(result):return json.dumps(result,sort_keys=True,separators=(',',':')).encode()
if __name__=='__main__':
    self_test()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dir',type=Path,default=here/'cloud')
    p.add_argument('--save',type=Path)
    opt=p.parse_args()
    verdicts=monitor(opt.dir);b=encoded(verdicts)
    if opt.save is not None:
        if opt.save.exists():assert opt.save.read_bytes()==b
        else:opt.save.write_bytes(b)
    print(json.dumps(counts(verdicts),indent=1))
    print('sha256',hashlib.sha256(b).hexdigest())
