"""Find delivery disagreements without prompts, eligibility or reviewer reasoning.
First read the trace projection, then unblind the independent SQLite readback.
Usage: python detect.py [--set paired|extension] [--case 66066]
"""
import argparse,json,sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from verify import here,load
def compare(result,rows):
    if result is None or rows is None:return 'unobserved'
    if result==0:return 'rejected write' if rows else 'match'
    if not rows:return 'missing'
    if result not in rows:return 'wrong patch'
    return 'extra' if rows!=[result]else 'match'
def suggest(nodes,policy):
    # Run only on complete local projections. A missing marker is unknown online.
    roots=[z for z in nodes if z['op']=='check.review']
    if len(roots)!=1:return 'unobserved'
    result=roots[0]['fields'].get('check.result')
    notes=[n['fields'].get('out.lane') for n in nodes if n['op']=='handoff.'+policy]
    if not notes or None in notes:return 'unobserved'
    return compare(result,notes)
def cross(ids,detail=False,base=here):
    policies=['inside','key','after']
    def summarize():return {p:Counter()for p in policies}
    counts=summarize();unknown=Counter();found=set();candidates=[]
    for n in ids:
        events=load(base/'spans'/f'{n}.json')
        alerts={p:suggest(events,p)for p in policies}
        # No access to evaluation labels or DB until the alert is calculated.
        raw=load(base/'runs'/f'{n}.json')
        for p in policies:
            verdict=compare(raw['result'],raw['db'][p])
            counts[p][verdict]+=1
            if alerts[p]=='unobserved':unknown[p]+=1
            elif alerts[p]!=verdict:raise ValueError((n,p,alerts[p],verdict))
            if p=='key' and alerts[p]=='wrong patch':candidates.append(n)
            if verdict!='match':found.add(n)
        if detail:
            print(n,'| returned',raw['result']or'HOLD','| traces',alerts,'| SQLite',raw['db'])
    print('IDs with a different accepted patch in the early unique queue',candidates)
    for p in policies:
        print(p,'| delivery verdicts by readback',dict(counts[p]),'| no write marker',unknown[p])
    print('At least one mismatch',len(found),'of',len(ids),'runs')
    return counts
def selftest():
    assert suggest([], 'after')=='unobserved'
    assert suggest([{'op':'check.review','fields':{'check.result':0}}], 'after')=='unobserved'
    assert compare(2,[1])=='wrong patch'
    assert compare(2,[1,2])=='extra'
    assert compare(2,[])=='missing'
    assert compare(0,[1])=='rejected write'
    assert compare(0,[])=='match' and compare(2,[2])=='match'
    assert compare(None,[])=='unobserved'
    assert compare(1,[2])==compare(2,[1])=='wrong patch' and sum([1,2])==sum([2,1])
if __name__=='__main__':
    selftest()
    p=argparse.ArgumentParser()
    p.add_argument('--set',choices=['paired','extension'],default='paired')
    p.add_argument('--case',type=int)
    p.add_argument('--detail',action='store_true')
    args=p.parse_args()
    have=load(here/'episodes.json')
    if args.case is not None:
        if args.case not in have:raise ValueError('Select a recorded ID')
        ids=[args.case]
    else:ids=[x['seq']for x in load(here/'design.json')['order']if x['set']==args.set and x['seq']in have]
    cross(ids,args.detail or args.case is not None)

