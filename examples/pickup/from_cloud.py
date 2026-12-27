"""Verify the six numeric projections read back from Sentry Explore. No Sentry credentials."""
import json,collections
from pathlib import Path
base=Path(__file__).resolve().parent
def rows(key):
    return json.loads((base/'tables'/(key+'.json')).read_bytes())['cells'][1:]
def audit():
    trees=[json.loads(k.read_bytes())for k in sorted((base/'spans').glob('*.json'))]
    assert len(trees)==16
    F=[v['fields']for g in trees for v in g]
    counts=collections.Counter((x['gate.scenario'],x['sentry.op'])for x in F)
    assert counts=={(k,p):int(n) for _,k,p,n in rows('counts')}
    num=lambda s:int(s.replace(',',''))
    for dataset,op,cols,fn in [
        ('design','hunt.score','sequence first correct wrong',lambda f:True),
        ('readback','pickup.read','sequence visible_repair taken_repair taken_draft taken_late',lambda f:True),
        ('taken','pickup.take','sequence poll repair draft late',lambda f:f['check.count']>0),
        ('active','pickup.take','sequence poll repair draft late',lambda f:f['check.count']>0 and f['check.sequence']>=166066)]:
        tally=collections.Counter(tuple(f['check.'+k]for k in cols.split())for f in F if f['sentry.op']==op and fn(f))
        assert tally=={tuple(num(q)for q in r[1:-1]):num(r[-1])for r in rows(dataset)},dataset
        assert len(tally)==len(rows(dataset))
    for _,group,model,ct,i,o in rows('token'):
        chat=[x for x in F if x['gate.scenario']==group and x['sentry.op']=='gen_ai.chat' and x['gen_ai.request.model']==model]
        assert len(chat)==num(ct)
        assert [sum(y['gen_ai.usage.'+key+'_tokens'] for y in chat)for key in ('input','output')]==[num(i),num(o)]
    assert len(F)==334 and len(rows('token'))==2
    print('Six saved Explore tables agree with',len(F),'SDK spans over',len(trees),'live calls to the two workflows.')
if __name__=='__main__':audit()
