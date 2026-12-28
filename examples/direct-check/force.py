"""Force first-pickup timing on each of the eight originally retried decisions.
No live model or network. This is separate from each timed run.
"""
from pathlib import Path
import sys, json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'schedule'))
from intervene import run

def load(rel):return json.loads((here/rel).read_bytes())
def simple(first,source):
    if not first:return 0
    return next((c for c in (first,3-first) if source[c-1]['ok']),0)
if __name__=='__main__':
    refs=load('reports.json')
    controls=load('forced.json')
    counts={}
    for order,cut in [('before','first'),('after','close')]:
        n=early=late=0
        for row in controls:
            if row['order']!=order:continue
            candidate=row['first'];task=str(row['job'])
            final=simple(candidate,refs[task])
            assert final==row['final']
            original=load('original/'+str(int(task)*2+100000)+'.json')
            assert original['proposals'][0]==candidate
            # One complete proposal. The validator may accept the other patch itself.
            evidence=run([candidate],final,cut)
            assert evidence['worker']==evidence['ledger']
            assert evidence['worker']['repair']==row['early']
            assert evidence['worker']['late']==row['late']
            early+=row['early']!=final;late+=row['late']!=final;n+=1
        counts[order]=dict(n=n,early_wrong=early,late_wrong=late)
    assert counts==load('summary.json')['forced']
    print(json.dumps(counts,indent=2))