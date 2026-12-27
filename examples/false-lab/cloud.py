"""Cross-check the redacted Explore exports against recorded numeric projections."""
from pathlib import Path
import json,collections
folder=Path(__file__).resolve().parent
def rows(key):return json.loads((folder/'tables'/(key+'.json')).read_bytes())['cells'][1:]
def num(n):return int(str(n).replace(',',''))
def run():
    raw=[q['fields']for p in (folder/'spans').glob('*.json')for q in json.loads(p.read_bytes())]
    counts=collections.Counter((x['gate.mode'],x['sentry.op'])for x in raw)
    screen=collections.Counter()
    for _,group,mode,op,n in rows('allpaths'):screen[mode,op]+=num(n)
    for _,op,n in rows('derived'):screen['audit',op]+=num(n)
    assert not screen-counts
    assert dict(counts-screen)=={('live','test.preview'):1,('challenge','test.ruling'):1}
    assert sum(counts.values())==1436 and sum(screen.values())==1434
    for _,name,mode,c,i,o in rows('agentcounts'):
        key='cross-author' if name=='[Filtered]'else name
        g=[x for x in raw if x['gate.scenario']==key and x['sentry.op']=='gen_ai.chat']
        assert len(g)==num(c)
        assert [sum(k['gen_ai.usage.'+field+'_tokens']for k in g)for field in ['input','output']]==[num(i),num(o)]
    for _,i,e,c,x,n in rows('fresh-dispute'):
        assert num(n)==1
        m,=[k for k in raw if k['check.sequence']==num(i) and k['sentry.op']=='dispute.run']
        assert [m['check.'+s]for s in ['report','cited','exposed']]==[num(e),num(c),num(x)]
    for key,group in [('alarm-all',0),('fault-grid',1)]:
        expected=collections.Counter((q['check.index'],q['check.signal'],q['check.actual']) for q in raw if q['sentry.op']=='signal.compare'and q['check.group']==group)
        assert expected=={(num(i),num(a),num(b)):num(n) for _,i,a,b,n in rows(key)}
    print('Cloud snapshot verified. All model usage visible. Two SDK spans absent at this cutoff.')
if __name__=='__main__':run()
