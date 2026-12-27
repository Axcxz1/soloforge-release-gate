"""Post hoc readback timeline. Reconcile only already-exported fields, then score separately."""
from pathlib import Path
import sys,json,collections
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/'lab'))
from contract import audit
def statuses():
    observations=json.loads((base/'observations.json').read_bytes())
    cohort=json.loads((base/'tables/roster.json').read_bytes())['live']
    for g in observations:
        m={k:dict(v)for k,v in g['events'].items()}
        result={}
        for n in cohort:
            for side in ('eager','held'):
                events=[]
                if n in m['decisions']:events.append(dict(type='decision',choice=m['decisions'][n]))
                if n in m[side]:events.append(dict(type='closed',effect=m[side][n]))
                result[n,side]=audit(events)
        yield g['time'],result
def run():
    snapshots=list(statuses())
    rows=json.loads((base/'trials.json').read_bytes());truth={}
    for job in rows:
        for item in job['reviews']:
            d=item['decision']
            for k in ('eager','held'):
                truth[item['seq'],k]=d['store'][k]['inbox']!=d['final']
    seen=set()
    for t,results in snapshots:
        c=collections.Counter(results.values())
        remaining=sum(truth[k]and v=='unknown' for k,v in results.items())
        wrong=sum(truth[k] and v=='match' for k,v in results.items())
        false=sum(not truth[k] and v=='mismatch' for k,v in results.items())
        alerts={k for k,v in results.items()if v=='mismatch'}
        print(t,'covered',64-c['unknown'],'alerts',len(alerts),'still hidden',remaining,'new alerts',len(alerts-seen),'502030',results[502030,'eager'])
        seen|=alerts
        assert wrong==false==0
    assert len(seen)==8 and len(snapshots)==7
if __name__=='__main__':run()
