"""Verify the direct-check study. No network, model or SDK needed."""
import hashlib, json, sys, statistics
from pathlib import Path
here=Path(__file__).resolve().parent
def get(k):return json.loads((here/k).read_bytes())
def digest(k):return hashlib.sha256((here/k).read_bytes()).hexdigest()
def run(k,base=False):
    f=get(('original/' if base else 'traces/')+str(k)+'.json')
    ops=lambda n:[q for q in f['spans']if q['op']==n]
    case=f['job']
    assert f['complete']and f['mode']=='native'
    assert k==case*2+(100000 if base else 200000)
    assert len(ops('check.review'))==len(ops('gen_ai.invoke_agent'))==len(ops('pickup.consumer'))==1
    assert len(ops('gen_ai.chat'))==len(f['calls'])
    assert len(ops('output.body'))==len(f['proposals'])
    assert len(ops('pickup.take'))==len(f['polls'])
    assert all(t['fields']['check.sequence']==k for t in f['spans'])
    assert all(x['fields']['gate.scenario']==('window-native' if base else 'window-direct')for x in ops('gen_ai.chat'))
    assert [a['fields']['gen_ai.usage.total_tokens'] for a in ops('gen_ai.chat')]==[v['total'] for v in f['calls']]
    labels=[False]+[bool(q['ok'])for q in get('reports.json')[str(case)]]
    proposal=f['proposals'][0]
    if not base:
        assert len(f['proposals'])==1 and len(f['calls'])==2
        intended=[] if not proposal else ([proposal]if labels[proposal]else[proposal,3-proposal])
        assert [i for i,ok in f['checks']]==intended
    assert all(ok==labels[i] for i,ok in f['checks'])
    validators=ops('handoff.validate')
    checks=[(z['fields']['check.picked'],bool(z['fields']['check.passed']))for z in validators]
    actions=[tuple(x)for x in f['checks']]
    if base:
        assert checks==actions
    else:
        journal=f['validator_journal']
        assert [x['index'] for x in journal]==list(range(len(actions)))
        assert [(x['picked'],bool(x['passed']))for x in journal]==actions
        # Check exact membership incl. times. Equal starts cannot order siblings.
        assert sorted((x['picked'],x['passed'],x['start'],x['end'])for x in journal)==sorted(
            (x['fields']['check.picked'],x['fields']['check.passed'],x['start'],x['end'])for x in validators)
        assert all(x['start']<=y['start']for x,y in zip(journal,journal[1:]))
        if checks!=actions:
            assert len(checks)==2 and len({x['parent']for x in validators})==1
            assert len({x['start']for x in validators})==1 and checks==actions[::-1]
    assert f['final']==next((n for n,ok in f['checks']if ok),0)
    assert ops('pickup.decide')[0]['fields']['check.choice']==f['final']
    assert f['source']['repair']==f['source']['late']==f['final']
    for name,choice in f['inbox'].items():
        picks=[p['got'][name] for p in f['polls']if p['got'].get(name)]
        assert picks==([choice]if choice else[])
        assert f['receipt'].get(name,{}).get('patch',0)==choice
        assert [p['fields']['check.'+name] for p in ops('pickup.take')if p['fields'].get('check.'+name)]==picks
    agent=ops('gen_ai.invoke_agent')[0]
    return dict(tied_checks=len(validators)>1 and len({x['start']for x in validators})==1,
                reversed_projection=checks!=actions,case=case,first=proposal,final=f['final'],tokens=sum(v['total']for v in f['calls']),
        calls=len(f['calls']),checks=len(f['checks']),ms=round(agent['end']-agent['start'],4),
        retry_tokens=sum(x['total']for x in f['calls'][2:]),risk=len(ops('pickup.provisional')),
        early_wrong=int(f['inbox']['repair']!=f['final']),late_wrong=int(f['inbox']['late']!=f['final']),
        returned=int(bool(f['final'])),orientation=f['orientation'])
def totals(pairs):
    return {name:{**{key:sum(p[name][key]for p in pairs)for key in ('calls','tokens','checks','returned','retry_tokens','risk','early_wrong','late_wrong','tied_checks','reversed_projection')},
        'median_s':round(statistics.median(p[name]['ms']for p in pairs)/1000,4)}for name in ['original','direct']}
def verify():
    plan=get('plan/lock.json')
    assert digest('plan/roster.json')==plan['roster'] and digest('plan/PLAN.md')==plan['protocol']
    assert all(digest('recording/'+n)==h for n,h in plan['program'].items())
    assert digest('original-summary.json')==plan['base_summary']
    roster=get('plan/roster.json')['order']
    rows=[];pending=[]
    for issue in roster:
        seq=issue['job']*2+200000
        if not get('runs.json')[str(seq)]['complete']:
            pending.append(seq);continue
        old=run(seq-100000,True);new=run(seq)
        assert old['orientation']==new['orientation']==issue['flip']
        projection=get('traces/'+str(seq)+'.json')
        h=projection['request_digests']
        same=[x==y for x,y in zip(h['original_first_two'],h['repeat_first_two'],strict=True)]
        assert len(same)==2
        rows.append(dict(case=old['case'],cohort=issue['cohort'],source=issue['source'],same_requests=same,
            same_choice=old['first']==new['first'],same_approval=old['final']==new['final'],original=old,direct=new))
    out=dict(completed=len(rows),incomplete=pending,same_first_request=sum(r['same_requests'][0]for r in rows),
        same_two_requests=sum(all(r['same_requests'])for r in rows),same_choice=sum(r['same_choice']for r in rows),
        same_approval=sum(r['same_approval']for r in rows),whole=totals(rows),rows=rows)
    if (here/'forced.json').is_file():
        controls=get('forced.json')
        expected={r['case']for r in rows if r['original']['calls']==3}
        assert len(controls)==2*len(expected) and all(r['input_prefix_matches'] for r in controls)
        out['forced']={}
        for order in ('before','after'):
            q=[r for r in controls if r['order']==order]
            assert {r['job']for r in q}==expected
            for v in q:
                task=next(p for p in rows if p['case']==v['job'])
                assert v['first']==task['original']['first'] and v['calls']==2
                assert v['final']==next((n for n,ok in v['checks']if ok),0)
                assert v['late']==v['final']
                assert v['early']==(v['first']if order=='before'else v['final'])
            out['forced'][order]=dict(n=len(q),early_wrong=sum(v['early']!=v['final']for v in q),late_wrong=sum(v['late']!=v['final']for v in q))
    if (here/'cloud/cost.json').is_file():
        def num(s):return int(s.replace(',',''))
        for file,keys in [('cost',['calls','tokens']),('outcomes',['n','early_wrong','late_wrong'])]:
            data=get('cloud/'+file+'.json')['cells'][1:]
            assert len(data)==2
            for _,label,*counts in data:
                m={'window-native':'original','window-direct':'direct'}[label]
                assert list(map(num,counts))==[len(rows)if key=='n'else out['whole'][m][key]for key in keys]
    return out
if __name__=='__main__':
    report=verify()
    if '--json'in sys.argv:print(json.dumps(report,indent=2))
    else:
        print(json.dumps({k:v for k,v in report.items()if k!='rows'},indent=2))
        if(here/'summary.json').is_file():assert report==get('summary.json')

