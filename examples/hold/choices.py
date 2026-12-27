"""Same archived evaluations. A lookup reads a file and does not re-run a test suite."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from verify import verify,here,load
def assess(rows):
    methods=('agent','skip retry','other after reject','source 1','source 2','1 then 2','2 then 1','shorter','position A')
    cards={j['number']:j for t in ('panel','contrast')for j in load(here.parent/t/'selection.json')['jobs']}
    totals={key:Counter()for key in methods}
    states={}
    missing=[]
    for row in rows:
        first=row['first'];ok=row['ok'];job=row['key']
        steps={'agent':row['picks'],'skip retry':[first],'other after reject':[first,3-first]if first else[],
               'source 1':[1],'source 2':[2],'1 then 2':[1,2],'2 then 1':[2,1]}
        short,other=cards[row['seq']//2]['lines']
        steps.update({'shorter':[1 if short<=other else 2],'position A':[row['side']]})
        for method,path in steps.items():
            win=0;cost=0
            for p in path:
                if not p:break
                cost+=1
                if p in ok:win=p;break
            if method=='agent':
                assert win==row['approved'] and cost==row['lookup']
            val=totals[method]
            val['approvals']+=int(bool(win))
            val['reports']+=cost
            val['model_turns']+=len(row['tokens'])if method=='agent'else 2 if method in ('skip retry','other after reject')else 0
            val['held_with_option']+=int(not win and bool(ok))
            val['different_decision']+=int(win!=row['approved'])
        if row['rejected']:missing.append((row['seq'],int(bool(row['approved'])),row['tokens'][-1]))
        states.setdefault(job,[]).append(row)
    pairs=[a for a in states.values()if len(a)==2]
    assert all(a['side']!=b['side'] for a,b in pairs)
    return dict(episodes=len(rows),issues=len(states),paired=len(pairs),
      changed_first=sum(a['first']!=b['first']for a,b in pairs),
      changed_final=sum(a['approved']!=b['approved']for a,b in pairs),
      corrected_any=sum(any(r['approved']and r['rejected']for r in v)for v in states.values()),
      totals=totals,attempts=missing)
if __name__=='__main__':
    rows,summary=verify(False)
    import json
    tail=json.loads((here/'native-followup.txt').read_text(encoding='utf8').splitlines()[-1])
    assert tail==[s['seq']for s in load(here/'design.json')['order'][-18:]]
    for label in ('paired','extension','last 18 of extension'):
        sample=[r for r in rows if (r['seq']in tail if label.startswith('last')else r['cohort']==label)]
        stats=assess(sample)
        print(label,stats['episodes'],'reviews',stats['issues'],'issues')
        print('Rule                     approvals  report reads   model turns   held with option   changed vs agent')
        for name,row in stats['totals'].items():
            print(f"{name:23}{row['approvals']:11}{row['reports']:14}{row['model_turns']:14}{row['held_with_option']:19}{row['different_decision']:19}")
        if stats['paired']:print('Reversed positions. First choice changed',stats['changed_first'],'final choice changed',stats['changed_final'],'of',stats['paired'])
        print('Observed retry tokens',sum(c for n,b,c in stats['attempts']))

