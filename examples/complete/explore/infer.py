"""Reconstruct observed outcomes from Sentry Explore tables only.
No armed model, no online service, no scored labels, no local queue files.
Run from the extracted directory: python infer.py
"""
from pathlib import Path
from collections import Counter,defaultdict
import json
here=Path(__file__).resolve().parent
def load(path):return json.loads((here/path).read_bytes())
def number(s):return int(s.replace(',',''))
def evidence(group,lane):
    a=load(group+'-'+lane+'.json')['cells']
    field='choice' if lane=='order' else lane
    assert a[0]==['','check.sequence','count(spans)','sum(check.'+field+')']+([]if lane=='order'else['sum(check.poll)'])
    listing=defaultdict(list)
    for _,run,count,n,*rest in a[1:]:
        valid=(number(count)==1 and number(n) in ([0,1,2]if lane=='order'else[1,2]))
        listing[number(run)].append(number(n) if valid else None)
    return {k:v[0] if len(v)==1 else None for k,v in listing.items()}
def verdict(expected,observed):
    if expected is None or observed is None:return 'unknown'
    return 'same' if expected==observed else 'wrong'
def reconstruct(group):
    before=evidence(group,'repair')
    after=evidence(group,'late')
    decisions=evidence(group,'order')
    out={}
    for k in sorted(set(before)|set(after)|set(decisions)):
        x,y,z=decisions.get(k),before.get(k),after.get(k)
        out[str(k)]=dict(approved=x,first_early=y,first_delayed=z,early=verdict(x,y),delayed=verdict(x,z))
    return out
if __name__=='__main__':
    items={}
    for g in ('native','cli'):
        values=reconstruct(g)
        assert not set(values).intersection(items)
        items.update(values)
    print(json.dumps(dict(counts={lane:dict(Counter(r[lane] for r in items.values())) for lane in ('early','delayed')},items=items),indent=2))
