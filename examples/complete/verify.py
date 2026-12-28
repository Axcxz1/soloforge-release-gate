"""Inspect the already collected numeric spans first, then score with reopened worker records.
Run with Python 3.11+. This script does not send telemetry or contact a model.
"""
from pathlib import Path
from collections import Counter
import json, hashlib, statistics as stats, sys
here=Path(__file__).resolve().parent
def read(rel):return json.loads((here/rel).read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def select(sp,op):return [s for s in sp if s['op']==op]
def only(sp,op):
    a,=select(sp,op)
    return a
def diagnose(sp):
    """Use trace data, not SQL truth, candidate outcome or final approval tags."""
    events=[s for s in select(sp,'pickup.take') if s['fields']['check.count']]
    output=select(sp,'output.body')
    tool=select(sp,'gen_ai.execute_tool')
    chats=sorted(select(sp,'gen_ai.chat'),key=lambda c:c['start'])
    assert all(a['end']<=b['start']for a,b in zip(chats,chats[1:]))
    assert [t['fields']['gen_ai.tool.name']for t in tool]==['read_pair']
    # out.step counts turns starting at 1. The next chat has the same zero-based index.
    post={'end':[],'start':[],'50us':[],'1ms':[],'step':[]}
    for v in select(sp,'handoff.validate'):
        if v['status']!='error':continue
        parent=sp[v['parent']]
        assert parent['op']=='output.process'
        siblings=[x for x in chats if x['parent']==parent['parent']]
        assert sp[parent['parent']]['op']=='gen_ai.invoke_agent'
        i=parent['fields']['out.step']
        post['step']+=siblings[i:i+1]
        for k,t in [('end',v['end']),('start',v['start']),('50us',v['end']-.05),('1ms',v['end']-1.0)]:
            post[k]+=[c for c in siblings if c['start']>=t]
    def during(calls,lane):
        return any(p['fields']['check.'+lane] and c['start']<=p['start'] and p['end']<=c['end'] for c in calls for p in events)
    return dict(calls=len(chats),body=len(output),tokens=sum(c['fields']['gen_ai.usage.total_tokens']for c in chats),
        seconds=round((only(sp,'gen_ai.invoke_agent')['end']-only(sp,'gen_ai.invoke_agent')['start'])/1000,4),
        retry={k:int(bool(v))for k,v in post.items()},warning=bool(select(sp,'pickup.provisional')),
        during={k:during(v,'repair')for k,v in dict(**post,any_chat=chats).items()},late_during=during(chats,'late'))
def inspect(run,issue,labels):
    sp=run['spans'];d=diagnose(sp)
    seen={}
    for i,p in enumerate(run['polls'],1):
        for key,val in p['got'].items():
            assert key not in seen and p['start']<=run['receipt'][key]['elapsed']<=p['end']
            assert run['receipt'][key]['poll']==i and run['receipt'][key]['patch']==val
            seen[key]=val
    assert run['polls'][-1]['kind']=='drain'and len(run['polls'])==len(select(sp,'pickup.take'))
    assert seen=={k:v for k,v in run['inbox'].items()if v}
    for p in select(sp,'pickup.take'):
        actual=run['polls'][p['fields']['check.poll']-1]['got']
        assert p['fields']['check.count']==len(actual)
        assert all(p['fields'].get('check.'+k,0)==actual.get(k,0)for k in run['inbox'])
    assert d['body']==len(run['proposals']) and d['calls']==len(run['calls']) and d['tokens']==sum(r['total']for r in run['calls'])
    assert run['orientation']==issue['flip']
    allowed=[False]+[bool(i['ok'])for i in labels]
    assert all(allowed[c]==passed for c,passed in run['checks'])
    assert [i for i in run['proposals']if i]==[i for i,p in run['checks']]
    assert run['final']==next((k for k,passed in run['checks']if passed),0)
    assert run['final']==only(sp,'check.review')['fields']['check.result']==run['writes'][-1]['id']
    assert all(x['fields']['check.choice']==r['id']for x,r in zip(select(sp,'pickup.stage'),run['writes'][:-1],strict=True))
    first=run['proposals'][0]
    assert len(run['calls'])in [2,3]
    wrong=run['inbox']['repair']!=run['final']
    outcomes={'source1':1,'source2':2,'shorter':1 if issue['lines'][0]<=issue['lines'][1]else 2,
       'first':first,'fallback':first or 2}
    choices={k:int(allowed[c])for k,c in outcomes.items()}
    uplink=run['upload'].get('signal');valid=uplink and uplink['status']=='http_200'
    agent_end=only(sp,'gen_ai.invoke_agent')['end']
    approved=only(sp,'pickup.decide')['start']
    elapsed=round((approved-uplink['reply'])/1000,4) if valid else None
    return dict(seq=only(sp,'check.review')['fields']['check.sequence'],issue=issue['source'],set=issue['cohort'],
        model=run['mode'],wrong=wrong,after_wrong=run['inbox']['late']!=run['final'],
        draft_wrong=run['inbox']['draft']!=run['final'],sender_wrong=run['source']['repair']!=run['final'],
        original=int(bool(run['final'])),first_abstained=not first,retried=int(len(run['calls'])>2),
        choices=choices,success_signal=bool(valid),http_before_return=bool(valid and uplink['reply']<agent_end),
        before_publish_s=elapsed,**d)
def table(rows):
    add=lambda f:sum(int(f(x))for x in rows)
    def errors(test):
        return dict(hit=add(lambda r:test(r)and r['wrong']),false=add(lambda r:test(r)and not r['wrong']),
                    miss=add(lambda r:not test(r)and r['wrong']))
    return dict(n=len(rows),wrong=add(lambda x:x['wrong']),sender_wrong=add(lambda x:x['sender_wrong']),
        late_wrong=add(lambda x:x['after_wrong']),draft_wrong=add(lambda x:x['draft_wrong']),
        risks=add(lambda x:x['warning']),risk_score=errors(lambda r:r['warning']),
        signal_received_before_return=add(lambda r:r['http_before_return']),
        received=add(lambda r:r['success_signal']),tokens=sum(x['tokens']for x in rows),calls=sum(x['calls']for x in rows),
        seconds_median=round(stats.median(x['seconds']for x in rows),3),
        retried=add(lambda r:r['retried']),detected={k:add(lambda r:r['retry'][k])for k in rows[0]['retry']},
        overlap={k:errors(lambda r:r['during'][k])for k in rows[0]['during']},
        actual_approvals=add(lambda r:r['original']),initial_holds=add(lambda r:r['first_abstained']),
        first_pass={k:add(lambda r:r['choices'][k])for k in rows[0]['choices']},
        fallback_vs_default=[add(lambda r:r['choices']['fallback']>r['choices']['source2']),add(lambda r:r['choices']['fallback']<r['choices']['source2'])])
def cloud(obj,records):
    """Cross-check numeric Explore table cells retained from the browser."""
    def rows(file):return read('cloud/'+file+'.json')['cells'][1:]
    def number(s):return int(s.replace(',',''))
    signal=sorted((str(x[1]),number(x[2]),number(x[3]),number(x[4]))for x in rows('signals'))
    sent=sorted(('window-'+q['mode'],int(k),e['fields']['check.poll'],1)for k,q in records.items()for e in select(q['spans'],'pickup.provisional'))
    assert signal==sent
    for file,fields in [('usage',['calls','tokens']),('readback',['n','sender_wrong','wrong','late_wrong'])]:
        seen=set()
        for _,mode,*vals in rows(file):
            tag=mode.removeprefix('window-')+'-all'
            assert [obj[tag][k]for k in fields]==list(map(number,vals))
            seen.add(tag)
        assert seen=={'native-all','cli-all'}
    return dict(warnings=len(signal),delivery_checks=sum(number(r[2])for r in rows('readback')),
                total_tokens=sum(number(r[3])for r in rows('usage')),chats=sum(number(r[2])for r in rows('usage')))

def costs(records):
    deltas=[];same=0;did_not_send=0
    retry_time=retry_cost=0
    for r in records.values():
        v=r['receipt']
        if r['final'] and r['final']==r['inbox']['repair']==r['inbox']['late']:
            same+=v['repair']['poll']==v['late']['poll']
            deltas.append(v['late']['elapsed']-v['repair']['elapsed'])
        if not r['final'] and r['inbox']['repair']:
            did_not_send+=1
        if len(r['calls'])==3:
            chat=sorted(select(r['spans'],'gen_ai.chat'),key=lambda z:z['start'])[-1]
            retry_time+=(chat['end']-chat['start'])/1000
            retry_cost+=chat['fields']['gen_ai.usage.total_tokens']
    return dict(both_correct_nonempty=len(deltas),same_poll=same,delays_ms=sorted(deltas),published_after_failed_review=did_not_send,
                retry_tokens=retry_cost,retry_seconds_sum=round(retry_time,3))

def evaluate():
    plan=read('plan/lock.json')
    assert digest(here/'plan/PLAN.md')==plan['protocol']
    assert digest(here/'plan/roster.json')==plan['roster']
    for f,h in plan['program'].items():assert digest(here/'recording'/f)==h,f
    roster=read('plan/roster.json')['order']
    jobs=read('runs.json');truth=read('reports.json')
    expect={str(t['job']*2+(100000 if m=='native'else 0)):t for t in roster for m in t['models']}
    assert set(jobs)==set(expect)
    records={k:read('traces/'+k+'.json')for k,t in jobs.items()if t['complete']}
    results=[];inter=[]
    for k,v in records.items():
        assert v['job']==expect[k]['job']and v['mode']==jobs[k]['mode']
        r=inspect(v,expect[k],truth[str(v['job'])]);assert int(k)==r['seq']
        results.append(r)
        p=only(v['spans'],'pickup.consumer')
        if v['mode']=='native':inter.append((k,v['offset_ms']+p['start'],v['offset_ms']+p['end']))
    groups={}
    for m in ('cli','native'):
        for family in ('all','new','normal','prior-hold','prior-risk'):
            q=[r for r in results if r['model']==m and (family=='all'or r['set']==family)]
            if q:groups[m+'-'+family]=table(q)
    # Keep the in-memory records identical to the arrays in summary.json.
    crossing=[[a,b,round((min(y,v)-max(x,u))/1000,4)]for a,x,y in inter for b,u,v in inter if a<b and max(x,u)<min(y,v)]
    return dict(costs=costs(records),cloud=cloud(groups,records),scheduled=len(jobs),incomplete=[k for k in jobs if k not in records],overlapping_native_consumers=crossing,groups=groups,rows=results)
if __name__=='__main__':
    obj=evaluate()
    print(json.dumps(obj if '--json' in sys.argv else {k:v for k,v in obj.items() if k!='rows'},indent=2))
    if '--json' not in sys.argv and (here/'summary.json').is_file():
        assert obj==read('summary.json')
        print('Exact match to the distributed summary.')
