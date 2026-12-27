"""Recompute public statements, including timing and the secondary test within the extension."""
import sys,json,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from verify import verify,here,load,sha
from choices import assess
def examine(rows):
    stats=assess(rows)
    methods=stats['totals']
    second_ms=0
    for r in rows:
        if not r['rejected']:continue
        trace=load(here/'spans'/f"{r['seq']}.json")
        calls=[z for z in trace if z['op']=='gen_ai.chat']
        assert len(calls)==3
        second_ms+=calls[-1]['end']-calls[-1]['start']
    return dict(n=len(rows),stats=stats,retries=len(stats['attempts']),tokens=sum(z[2]for z in stats['attempts']),
                retry_ms=round(second_ms,3),agrees=methods['other after reject']['different_decision']==0)
def claims():
    rows,counts=verify(False)
    fixed=[r for r in rows if r['cohort']=='paired']
    extras=[r for r in rows if r['cohort']=='extension']
    note=(here/'native-followup.txt').read_text('utf8')
    assert sha(load(here/'design.json')) in note
    ids=json.loads(note.splitlines()[-1])
    assert ids==[r['seq']for r in extras[-18:]]
    selection=load(here/'case-selection.json')
    assert selection['ids']==[r['seq']for r in fixed[:7]]
    case=next(r for r in fixed if r['approved'] and r['rejected'])
    assert case['seq']==66066 and case['order']==['A','B'] and case['side']==2
    assert case['queues']=={'inside':[2,1],'key':[2],'after':[1]}
    assert case['tokens']==[453,1784,1873]
    chain=load(here/'spans/66066.json')
    early=next(x for x in chain if x['op']=='handoff.key')
    rejection=next(x for x in chain if x['op']=='handoff.validate')
    assert early['start']==rejection['start']and early['status']=='ok'and rejection['status']=='error'
    body=chain[early['parent']]
    assert body['op']=='output.body' and body['status']=='ok' and body['parent']==rejection['parent']
    assert chain[body['parent']]['status']=='error'
    assert round(early['start']/1000,2)==29.56 and round(chain[0]['end']/1000,2)==47.69
    for side,passing,failing in [(1,10,0),(2,9,1)]:
        metrics=case['ref'][side-1]['groups']
        assert sum(t['success']for t in metrics.values())==passing and sum(t['failure']for t in metrics.values())==failing
    a,b,t=map(examine,(fixed,extras,extras[-18:]))
    assert [a['n'],b['n'],t['n']]==[32,30,18]
    assert [a['tokens'],b['tokens'],t['tokens']]==[23535,15381,3476]
    assert [a['retries'],b['retries'],t['retries']]==[13,10,3]
    assert a['agrees'] and b['agrees'] and t['agrees']
    assert round(a['retry_ms']/1000)==220
    assert counts['paired']['key']['displaced']==9 and counts['paired']['after']['mismatches']==0
    assert counts['paired']['tokens']==81318 and counts['paired']['calls']==77
    def check_method(sample,name,approvals,lookups):
        row=sample['stats']['totals'][name]
        assert [row['approvals'],row['reports']]==[approvals,lookups],(name,row)
    for sample,goal in zip((a,b,t),[(27,44),(28,38),(17,20)]):check_method(sample,'agent',*goal)
    for tag in ('1 then 2','2 then 1'):check_method(a,tag,28,44)
    for label,expected in [('skip retry',(18,14)),('source 1',(7,7)),('source 2',(23,11)),('shorter',(17,12)),('position A',(15,10))]:
        check_method(b,label,expected[0],28 if label=='skip retry'else 30)
        check_method(t,label,expected[1],17 if label=='skip retry'else 18)
    check_method(b,'2 then 1',30,37)
    print('Review 66066. Commit and rejection markers share a start. The function body finished, then validation failed.')
    print('The navigation labels A and B map to stable IDs 2 and 1 in this order.')
    for group,z in zip(('Paired','Extension','Last 18 of extension'),(a,b,t)):
        print(group,'|',z['n'],'reviews |',z['retries'],'retry calls |',z['tokens'],'tokens |',round(z['retry_ms']/1000,2),'s | exact decisions match direct fallback',z['agrees'])
    return a,b,t
if __name__=='__main__':claims()
