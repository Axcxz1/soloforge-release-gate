"""Reconcile two Sentry Explore projections without access to the receiver database.
Python 3.11+, no service credentials. Input tables store only user-visible integer columns and counts."""
from pathlib import Path
import csv,json,collections,sys
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
from contract import audit
def take(rows):
    header,*values=rows
    keys=[k[6:] if k.startswith('check.') else k for k in header]
    assert len(set(keys))==len(keys) and 'sequence'in keys
    for row in values:
        assert len(row)==len(keys)
        yield {k:int(str(x).replace(',',''))for k,x in zip(keys,row) if k and k!='count(spans)'}
def extract(folder,tag):
    def read(name):return json.loads((folder/(tag+'-'+name+'.json')).read_bytes())['cells']
    sequences=collections.defaultdict(list)
    for hit in take(read('decisions')):
        only=hit['sequence']
        for lane in [1,2]:
            sequences[(only,lane)].append(dict(type='decision',choice=hit['choice']))
    for lid,source in [(1,'eager'),(2,'held')]:
        for hit in take(read(source)):
            assert hit.get('lane',lid)==lid
            sequences[(hit['sequence'],lid)].append(dict(type='closed',effect=hit['effect']))
    return sequences
def monitor(folder,tag):
    # The register provides IDs and two expected lanes. No eligibility or database labels.
    roster=json.loads((folder/'roster.json').read_bytes())[tag]
    data=extract(folder,tag)
    assert all(n in roster for n,l in data)
    return [dict(sequence=n,lane=lane,signal=audit(data[n,lane]),events=data[n,lane])for n in roster for lane in (1,2)]
def tests():
    good=dict(type='decision',choice=2);bad=dict(type='closed',effect=1);ok=dict(type='closed',effect=2)
    assert audit([good,bad])=='mismatch'
    assert audit([bad,good,bad])=='mismatch'
    assert audit([good,ok,ok])=='match'
    for partial in [[],[good],[bad],[good,bad,ok],[good,ok,dict(type='decision',choice=0)]]:assert audit(partial)=='unknown'
    assert audit([dict(type='decision',choice=0),dict(type='closed',effect=0)])=='match'
if __name__=='__main__':
    tests()
    folder=base.parent/'tables'
    label=sys.argv[1]if len(sys.argv)>1 else'live'
    result=monitor(folder,label)
    if '--json'in sys.argv:print(json.dumps(result))
    else:
        for item in result:
            if item['signal']!='match':print(item['sequence'],('eager','held')[item['lane']-1],item['signal'])
        print(label,dict(collections.Counter(r['signal'] for r in result)))
