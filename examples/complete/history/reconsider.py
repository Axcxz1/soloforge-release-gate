"""Read only public numeric evidence. Usage: python reconsider.py live-review.zip
After seeing outcomes, we asked a different question. Do not count this as a prospective test.
No code is imported from the supplied ZIP.
"""
import json, hashlib, sys, zipfile
from pathlib import Path
from collections import Counter

p = Path(sys.argv[1])
z = zipfile.ZipFile(p)
def read(key):
    return json.loads(z.read('live-review/'+key+'.json'))

cloud = {int(row[0].replace(',','')):tuple(map(int,row[1:]))
         for row in read('contrast/tables/order-session-rows')['rows']}
assert len(cloud)==38
def load(group):
    loadings=[]
    native=group=='native'
    jobs={r['number']:r for g in ('panel','contrast') for r in read(g+'/selection')['jobs']}
    sources={j['seq']:j['set'] for j in read('native/design')['order']}
    labels={k:out for g in ('panel','contrast')for k,out in read(g+'/outcomes').items()}
    for i in read(group+'/episodes'):
        b=group+'/runs/'+str(i)
        a=read(b)
        ck=jobs[a['number']]
        evidence=read(group+'/spans/'+str(i))
        picked=a['nominees'][0]
        early=a['nominees'][0]==0
        outcome=labels[ck['key']]
        assert all(r['resolved']==r['listed']for r in outcome)
        eligibility=[False]+[bool(r['resolved'])for r in outcome]
        assert a['live'] and all(eligibility[c]==ok for c,ok in a['checks'])
        assert bool(a['result'])==any(ok for _,ok in a['checks'])
        if not native and group=='contrast' and i in cloud:
            count,final,intents=cloud[i]
            # The cloud projection is a post-run audit, not an online decision rule.
            assert count==1 and final==a['result'] and intents==len(a['nominees'])
            assert early==(intents==1 and final==0)
        check=[t['fields']for t in evidence if t['op']=='check.review']
        assert len(check)==1 and check[0]['check.sequence']==i
        calls=[t['fields']['gen_ai.usage.total_tokens'] for t in evidence if t['op']=='gen_ai.chat']
        assert sum(calls)==sum(sum(x['usage'][:2])for x in a['responses'])
        assert len([t for t in evidence if t['op']=='output.body'])==len(a['nominees'])
        loadings.append(dict(seq=i,first=picked,result=a['result'],y=eligibility,lines=ck['lines'],
          issue=ck['key'],short=1 if ck['lines'][0]<=ck['lines'][1]else 2,group=sources.get(i),
          order=a['order'],cost_ms=a['ms'],units=sum(calls),declined=early))
    return loadings

def score(rows):
    assert len(rows)==len({r['issue']for r in rows})
    def credit(r,j):return int(r['y'][j])
    policies={'source_1':lambda r:1,'source_2':lambda r:2,'shorter':lambda r:r['short'],
              'longer':lambda r:3-r['short'],'first_nomination':lambda r:r['first'],
              'default_1_on_initial_hold':lambda r:r['first']or 1,'default_2_on_initial_hold':lambda r:r['first']or 2}
    decisions={}
    for name,fn in policies.items():
        jobs=[(r,fn(r))for r in rows]
        gain=[r['seq']for r,n in jobs if credit(r,n)>credit(r,2)]
        loss=[r['seq']for r,n in jobs if credit(r,n)<credit(r,2)]
        choices=sum(bool(n)for r,n in jobs)
        hits=sum(credit(r,n)for r,n in jobs)
        decisions[name]=dict(checks=choices,hits=hits,versus_source2=[len(gain),len(loss)],
            gained=gain,lost=loss)
    base=decisions['source_2']['hits']
    alt=decisions['default_2_on_initial_hold']['hits']
    return dict(issues=len(rows),available=sum(any(r['y']) for r in rows),
       approvals_recorded=sum(bool(r['result'])for r in rows),initial_hold=sum(r['declined'] for r in rows),
       model_ms_including_retries=round(sum(r['cost_ms']for r in rows)),
       tokens_including_retries=sum(r['units']for r in rows),one_lookup=decisions,
       lookups_if_check_other_on_failure={'source2_first':len(rows)*2-base,'hybrid_first':len(rows)*2-alt},
       note='Only one report allowed for one_lookup. Looking up other candidates may be cheap. An initial hold permits one extra CHECK, never a direct approval.')
reports={}
for name in ('panel','contrast','native'):
    rows=load(name)
    if name=='native':
        for o in [0,1]:
            reports['qwen-selected16-'+str(o)]=score([r for r in rows if r['group']=='paired'and r['order']==o])
        reports['qwen-extension30']=score([r for r in rows if r['group']=='extension'])
    else:
        for o in [0,1]:
            reports[name+'-'+str(o)]=score([r for r in rows if r['order']==o])
        if name=='contrast':
            reports['contrast-cloud38']=score([r for r in rows if r['seq']in cloud])
            reports['contrast-cloud38-other-order']=score([r for r in rows if r['seq']not in cloud])
print(json.dumps(dict(archive_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),panels=reports),indent=2))

