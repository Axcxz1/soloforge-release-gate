"""Find delivery conflicts from numeric Sentry Explore rows. No knowledge of any task or library."""
from pathlib import Path
import json,collections,sys,argparse
def parse(table,columns):
    head,*values=table['cells'];indices=[head.index('check.'+x)for x in columns.split()]
    for row in values:
        # Treat duplicate events as repeat observations. Reject contradictory values later.
        yield tuple(int(row[i].replace(',',''))for i in indices)
def read(path):return json.loads(Path(path).read_bytes())
def ingest(folder):
    d=list(parse(read(folder/'decisions.json'),'sequence job slot choice'))
    sides={k:list(parse(read(folder/(k+'.json')),'sequence effect'))for k in ['early','after']}
    return d,sides
def one(s):
    return next(iter(s)) if len(s)==1 else None
def group(sample):
    d=collections.defaultdict(set)
    for key,*rest in sample:d[key].add(tuple(rest) if len(rest)>1 else rest[0])
    return d
def diagnose(rows,receipts,roster):
    # IDs are identity only. A 0 means an observed hold, never an absent event.
    votes=group(rows);evidence={k:group(receipts.get(k,[]))for k in ['early','after']}
    roles=collections.defaultdict(lambda:collections.defaultdict(set));claims=[];outcomes=[]
    for n in sorted(set(roster)):
        vote=one(votes[n])
        if vote is not None:
            job,slot,choice=vote
            roles[job][slot].add(n)
            if choice:claims.append((job,slot,choice,n))
        else:job=slot=choice=None
        for lane,record in evidence.items():
            effect=one(record[n])
            state='unknown' if choice is None or effect is None else ('alert'if effect!=choice else 'match')
            outcomes.append(dict(review=n,job=job,slot=slot,lane=lane,chosen=choice,received=effect,signal=state))
    by_action=collections.defaultdict(set)
    for job,slot,choice,n in claims:by_action[job,choice].add(slot)
    pools=[]
    for (job,choice),slots in sorted(by_action.items()):
        members={s:one(ids) for s,ids in roles[job].items()}
        if slots!={1,2} or None in members.values()or set(members)!={1,2}:continue
        cases=[r for r in outcomes if r['job']==job and r['chosen']==choice]
        # Equal votes can also come from two mistaken reviewers. They select a dispute, not a bug.
        alerts=[r for r in cases if r['signal']=='alert']
        adopted=sorted({choice,*[r['received']for r in alerts if r['received']!=0]})
        pools.append(dict(job=job,choice=choice,slots=sorted(slots),reviews=sorted(members.values()),
            decisions=cases,inputs=adopted,missing=sum(r['signal']=='unknown'for r in cases)))
    return dict(expected=len(set(roster)),claims=len(claims),groups=len(by_action),paired=pools,
      totals={v:sum(x['signal']==v for x in outcomes)for v in ('alert','match','unknown')},rows=outcomes)
def series(snapshots,roster):
    # Only use a stable identity map, never a final outcome from another snapshot.
    prior=set()
    history=[]
    for snap in snapshots:
        tables=snap['events'];sides={'early':tables['eager'],'after':tables['held']}
        votes=[(seq,*roster[seq],v)for seq,v in tables['decisions']]
        result=diagnose(votes,sides,roster)
        found={(x['job'],x['choice'])for x in result['paired']}
        ready={(x['job'],x['choice'])for x in result['paired'] if not x['missing']}
        history.append(dict(snapshot=snap['time'],counts=result['totals'],candidates=[list(n)for n in sorted(found)],
             new_reviews=[list(n)for n in sorted(ready-prior)]))
        prior|=ready
    return history
def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path,help='Folder with the three Explore tables and numeric register')
    p.add_argument('--ledger-only',action='store_true',help='Keep only signed decisions; omit both post-commit receipt feeds')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    votes,feeds=ingest(a.folder)
    roster=read(a.folder/'roster.json')
    result=diagnose(votes,{}if a.ledger_only else feeds,roster)
    if a.out:a.out.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items()if k!='rows'},indent=1))
if __name__=='__main__':main()
