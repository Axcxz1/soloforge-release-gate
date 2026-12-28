from pathlib import Path
import sys,zipfile,collections,hashlib,json,re,copy,random
base=Path(__file__).resolve().parent
if len(sys.argv)!=2:raise SystemExit('python verify_archives.py FOLDER_CONTAINING_THE_THREE_ZIPS')
site=Path(sys.argv[1]).resolve()
sha=lambda b:hashlib.sha256(b).hexdigest()
def put(path,obj):
    assert json.loads(path.read_bytes())==obj,path.name

work=base/'lab'
src=work/'sources'
def get(package,member):
    with zipfile.ZipFile(site/(package+'.zip'))as z:
        return json.loads(z.read(package+'/'+member))
def rows(s):return get('pickup','tables/'+s+'.json')['cells'][1:]
def num(k):return int(k.replace(',',''))
def extract():
    # Preserve exact numeric click-through exports and labels apart from answers.
    design=get('live-review','native/design.json')
    for item in json.loads((base/'native_status.json').read_bytes()):
        spans=get('live-review',f"native/spans/{item['seq']}.json")
        assert [s['status']for s in spans if s['op']=='gen_ai.invoke_agent']==[item['agent']]
        assert [s['status']for s in spans if s['op']=='output.process']==item['output']

    raw={n:get('pickup','tables/'+n+'.json')for n in ('taken','counts','readback','token')}
    for name,value in raw.items():put(src/(name+'.json'),value)
    q=get('pickup','queue.json')
    marks={r['seq']:r for r in design['order']}
    rosters={};ground={};original={};workload={}
    for a in q:
        seq=a['spans']
        if seq is None:continue
        s=get('pickup',f'spans/{seq}.json')
        def discover(op,field):
            return [v['fields']['check.'+field]for v in s if v['op']==op]
        chosen,=discover('pickup.decide','choice');case=str(seq)
        timeline=[v for v in s if v['op'] in ('gen_ai.invoke_agent','gen_ai.execute_tool','gen_ai.chat','output.body','output.process','handoff.validate','pickup.stage','pickup.decide')]
        public=[dict(op=v['op'],status=v['status'],ms=round(v['end']-v['start'],2),**{k[6:]:n for k,n in v['fields'].items() if k in ('check.choice','check.passed','check.picked')}) for v in timeline]
        control=discover('pickup.stage','choice')
        labels=a['labels']
        def norm(v):return labels.index(v)+1 if v in labels else 0
        assert chosen==norm(a['target'])
        assert control==[norm(t[0]) for t in a['checks']]
        rosters[case]=dict(stage=control,final=chosen,spans=public)
        ground[case]=dict(inbox=norm(a['taken']['repair']),sender=norm(a['visible']['repair']),wait=norm(a['taken']['late']),target=chosen)
        original[case]=a['id']
    # This evidence view is the only source for historical polls.
    observed=[]
    for _,seq,poll,left,other,right,count in rows('taken'):
        assert int(count)==1 and str(num(seq)) in rosters
        observed.append(dict(id=num(seq),tick=int(poll),pickup=int(left),other=int(other),wait=int(right)))
    put(src/'trace.json',rosters)
    put(src/'worker.json',observed)
    put(src/'truth.json',ground)
    for k in ('paired','extension'):
        subset=[]
        group=get('restart-lab','native/restart/'+('paired' if k=='paired' else 'extra')+'-three.json')
        triple={g[0]['case']:g for g in group}
        for n,d in marks.items():
            if d['set']!=k:continue
            run=get('live-review',f'native/runs/{n}.json')
            before,after,late,body0,body1,body2=triple[n]
            assert all(a['result']==run['result']for a in triple[n])
            assert [a['side']for a in triple[n]]==['before','after','late']*2
            assert before['events']==after['events']==late['events']
            assert body1['events']==body2['events']
            assert after['rows']==run['db']['key']and late['rows']==run['db']['after']
            def fingerprint(v):return sha(json.dumps(v['events'],sort_keys=True,separators=(',',':')).encode())
            entry=dict(seq=n,job=n//2,stages=[v for v in run['nominees']if v],final=run['result'],records=run['db'],
                answers=[x['calls'][0]['name'] for x in run['responses']],core=[fingerprint(a)for a in (after,late)],enhanced=[fingerprint(a)for a in (body1,body2)],
                rejected=bool(run['checks'] and not run['checks'][0][1]),input_hashes=run['input'],tokens=[sum(x['usage'][:2])for x in run['responses']])
            subset.append(entry)
        put(src/(k+'.json'),subset)
    assert len(rosters)==8 and len(observed)==10 and len(set(m['number']for m in marks.values()))==46
    # Random opaque labels. Order two reverses the mapping and the two candidate IDs.
    prng=random.Random(8020828)
    ids=sorted(rosters)
    prng.shuffle(ids)
    mappings=[]
    for index,order in enumerate([ids,ids[::-1]]):
        mapping={str(n+11):key for n,key in enumerate(order)}
        mappings.append(dict(mapping=mapping,reverse=index))
    put(src/'mask.json',mappings)
    put(src/'provenance.json',dict(bases={name:sha((site/(name+'.zip')).read_bytes()) for name in ('live-review','pickup','restart-lab')},source='https://axcxz1.github.io/soloforge-release-gate/',activity='pickup/spans/<id>.json, producer operations only',worker='pickup/tables/taken.json, grouped Sentry Explore capture, all 10 rows',labels='reserved pickup/queue.json (clock); not provided to the model',clock_to_original=original))
if __name__=='__main__':
    extract()
    print('All input projections match the original releases.')

