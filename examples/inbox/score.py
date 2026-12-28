"""Score decisions against independent worker ledgers only after the numeric-only join."""
from pathlib import Path
import sys,hashlib,collections,json,itertools
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base),str(base/'lab')]
from contract import Trial,config,read,data,write,digest,encode,cases,schema
from judge_receipts import monitor,encoded,counts
from delivery_guard import reconcile,self_test
from replay import allocation
def assess(values,truth):
    a=collections.Counter()
    for i,flag in values.items():
        assert flag in ('match','mismatch','unknown')
        if flag=='unknown':
            a['unknown']+=1;a['hidden']+=int(truth[i] is True)
        elif truth[i]:a['hit'if flag=='mismatch'else'missed']+=1
        else:a['false'if flag=='mismatch'else'clear']+=1
    keys=['hit','false','clear','missed','unknown','hidden']
    return dict(zip(keys,[a[x]for x in keys]))
def signal(test):return 'mismatch'if test else'match'
def yes(n):return {r['id']:r['status']for r in n}
def check():
    self_test()
    lock=read(base/'decision-lock.json')
    for name,h in lock['inputs'].items():assert digest((base/name).read_bytes())==h,name
    flags=monitor(base/'cloud')
    assert encoded(flags)==(base/'sealed.json').read_bytes()
    assert digest(encoded(flags))==lock['decision']
    native={r['seq']:r for r in read(base/'native_status.json')}
    findings={'counts':counts(flags),'cohorts':{},'ablations':{}}
    for group,cohort in flags.items():
        plan=allocation(group)
        orig={r['seq']:r for r in data(group)}
        folder=base/'capture'/group
        ledger=read(folder/'ledger.json')
        assert all(t['core'][0]==t['core'][1] and t['enhanced'][0]==t['enhanced'][1] for t in orig.values())
        for row in ledger:
            k=str(row['id']);s=orig[row['source']]
            assert row['source']==plan[k]['row'] and row['mode']==plan[k]['phase']
            assert row['goal']==s['final'] and row['db']==row['receipt']
            assert row['sender']['repair']==row['goal']
        stored={r['id']:r for r in ledger}
        assert len(stored)==len(orig)*2 and set(stored)==set(t['id']for t in cohort['overwrite'])
        for policy,col in [('overwrite','repair'),('private','draft'),('defer','late')]:
            for e in cohort[policy]:
                item=stored[e['id']]
                assert e['approved']==item['goal'] and e['received']==item['db'][col]
                assert e['status']==signal(item['goal']!=item['db'][col])
        # The comparison rows use *identical target jobs* for every rule.
        truth={k:x['goal']!=x['db']['repair']for k,x in stored.items()}
        variants={
            'final sender':{k:signal(r['goal']!=r['sender']['repair']) for k,r in stored.items()},
            'agent error':{k:signal(native[r['source']]['agent']=='error')for k,r in stored.items()},
            'failed output':{k:signal('error'in native[r['source']]['output'])for k,r in stored.items()},
            'intent only':yes(cohort['withhold']),
            'receipt without empty confirmation':{x['id']:x['status']if x['received']else'unknown'for x in cohort['overwrite']},
            'complete':yes(cohort['overwrite']),
            'independent SQL':{k:signal(r['goal']!=r['db']['repair']) for k,r in stored.items()}}
        findings['ablations'][group]={k:assess(v,truth)for k,v in variants.items()}
        ids=list(stored)
        # Simulate exactly one missing or conflicting terminal record at every possible position.
        decisions=[(x['id'],x['approved'])for x in cohort['overwrite']]
        receipts=[(x['id'],x['received'])for x in cohort['overwrite']]
        for i,(k,v)in enumerate(receipts):
            for mod in [receipts[:i]+receipts[i+1:],receipts+[(k,(v+1)%3)]]:
                result=reconcile(ids,decisions,mod)
                assert sum(x['status']=='unknown'for x in result)==1
                assert all(x['status']==('unknown'if x['id']==k else signal(truth[x['id']])) for x in result)
        bySource={}
        for r in ledger:
            bySource.setdefault(r['source'],{})[r['mode']]=r
        diverged=[]
        for seq,cut in bySource.items():
            a,b=cut['first'],cut['close']
            assert a['goal']==b['goal'] and a['sender']==b['sender']
            if a['db']['repair']!=b['db']['repair']:diverged.append(seq)
        findings['cohorts'][group]=dict(cases=len(orig),issues=len({v['job']for v in orig.values()}),pairs_changed=len(diverged),issues_changed=len({orig[k]['job']for k in diverged}),max_same_record=len(ledger)-len(diverged),events=len(ledger),removed_tests=len(ledger),conflict_tests=len(ledger),changed=sorted(diverged))
    return findings
def agents():
    ground=data('truth')
    stats={};rows=[];events=data('worker')
    targets={i:v['inbox']!=v['target']for i,v in ground.items()}
    for i in range(4):
        t=Trial(i);folder=base/'study'/str(i)
        output=[read(folder/f'call-{p}.json')for p in range(3)]
        h=read(folder/'actions.json')
        for j,w in enumerate(output):
            assert digest(t.question(j).encode())==w['request']
            assert set(w['data'])==set(schema(j)['required'])
            if j<2:t.history.append(h[j])
        item=output[2]['data']
        flags={seq:item['r'+job]for job,seq in t.mapping.items()}
        judged=assess(flags,targets)
        q=output[1]['data'];exp=h[1]['returned']['simulation']
        main=t.mapping[q['job']]
        observed=[x['seen']for x in exp['runs']]
        unequal=[k for k in ('X','Y')if observed[0][k]!=observed[1][k]]
        at=unequal[0]if len(unequal)==1 else 'both' if unequal else 'neither'
        assert item['at_risk']==at and item['reproduce']==bool(unequal)
        assert {r['cut']for r in exp['runs']}=={'first','close'}
        for each in exp['runs']:
            b=t.basis[main]
            earlier=b['stage'][0]if b['stage']and each['cut']=='first'else b['final']
            assert each['seen']==t.keyed(earlier,b['final'])
        summary=read(folder/'closed.json')
        assert summary['ops']['gen_ai.chat']==3 and summary['ops']['gen_ai.execute_tool']==2
        assert summary['tokens']==sum(sum(z['usage'][:2])for z in output)
        assert summary['mode']=='record'
        rows.append(dict(id=820100+i,mask=t.flip,access=t.access,calls=3,tokens=summary['tokens'],job=main,alias=q['job'],forecast=item['at_risk'],flags=flags,results=judged,probe=exp,exposed=bool(unequal),first=[output[0]['data'][k]for k in ('left','right')],third=q['add'],note=item['note']))
    assert all(len(set(tuple(row['flags'].items())for row in rows[k:k+2]))==2 for k in (0,2))
    def byfield(job,field,keep='value'):
        return {v[field] if keep=='value'else v['tick']for v in events if str(v['id'])==job and v[field]}
    fixed={}
    for job in targets:
        a=byfield(job,'pickup');b=byfield(job,'wait')
        fixed[job]=signal(a!=b) if len(a)==len(b)==1 else 'unknown'
    proposals=data('trace')
    for label,outcome in [
        ('sender',{k:signal(x['target']!=x['sender'])for k,x in ground.items()}),
        ('poll offset',{k:signal(byfield(k,'pickup','tick')!=byfield(k,'wait','tick')) if byfield(k,'pickup')and byfield(k,'wait') else 'unknown'for k in ground}),
        ('revision heuristic',{k:signal(bool(r['stage'])and r['stage'][0]!=r['final'])for k,r in proposals.items()}),
        ('fixed join',fixed),
        ('fixed join without feed',{k:'unknown'for k in targets})]:
        stats[label]=assess(outcome,targets)
    return dict(investigations=rows,baselines=stats,original_flags=targets,cli_tokens=sum(r['tokens']for r in rows))
if __name__=='__main__':
    result=check();result['agent']=agents()
    for k,v in result['ablations'].items():
        print(k,result['cohorts'][k])
        for name,a in v.items():print(name,list(a.values()))
    print(result['agent']['baselines'])
    print(result['agent']['cli_tokens'])
    write(base/'results.json',result)

