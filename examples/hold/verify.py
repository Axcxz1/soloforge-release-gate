"""Reconstruct each queue from function calls and external reports, then check Cloud counts."""
from pathlib import Path
import hashlib,collections,json,sys,statistics,re
if not __debug__:raise RuntimeError('Use a normal interpreter with assertions enabled.')
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
sys.dont_write_bytecode=True
def load(p):return json.loads(p.read_bytes())
def sha(x):
    if type(x)is not bytes:x=json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(x).hexdigest()
def checksums():
    end=here/'SHA256SUMS'
    if not end.exists():return
    seen=set()
    for ln in end.read_text('utf8').splitlines():
        h,name=ln.split('  ',1)
        f=(here/name).resolve()
        assert f.is_relative_to(here)and name not in seen and sha(f.read_bytes())==h,name
        seen.add(name)
    print(len(seen),'checksums verified')
def design():
    plan=load(here/'design.json')
    assert sha(plan) in (here/'native-review-plan.txt').read_text(encoding='utf8')
    for k,v in plan['program'].items():assert sha((here/'app'/k).read_bytes())==v
    main=[];more=[];jobs={};registry={}
    for src,sibling in [('panel','panel'),('split','contrast')]:
        folder=here.parent/sibling
        sel=load(folder/'selection.json')
        assert sha(sel)==plan['source'][src]
        registry.update(load(folder/'outcomes.json'))
        seen=set()
        for job in sel['jobs']:
            n=job['number'];group=job['key'].rsplit('-',1)[0]
            jobs[n]=job
            if group not in seen:seen.add(group);main.append([src,n])
            elif src=='split':more.append([src,n])
        assert len(seen)==8
    actual=[]
    for label,cases,turn in [('paired',main,0),('paired',main,1),('extension',more,0)]:
        for key,n in sorted(cases,key=sha):
            flip=turn^(int(sha(str(n).encode())[0],16)%2)
            actual.append(dict(source=key,number=n,flip=flip,seq=n*2+flip,set=label))
    assert actual==plan['order']
    return actual,jobs,registry
def compare(spec,jobs,registry,seals):
    n=spec['seq'];j=jobs[n//2];issue=j['key'];ev=registry[issue]
    assert len(ev)==2 and all(z['task']==issue for z in ev)
    ok=[i for i,v in enumerate(ev,1) if v['resolved']]
    x=load(here/'runs'/f'{n}.json');stamp=seals[str(n)]
    assert sha(x)==stamp['record'] and x['live'] and x['sequence']==n and x['number']==n//2
    assert x['start']==j['flip']^(n%2) and x['order']==n%2
    allowed={'A':1+x['start'],'B':2-x['start'],'HOLD':0}
    calls=x['responses'];assert len(calls)==len(x['input'])in (2,3)
    acts=[];ns=[];places=[]
    for idx,msg in enumerate(calls):
        [fn]=msg['calls'];args=json.loads(fn['arguments'])
        if not idx:
            assert fn['name']=='read_pair' and args['format']in ('full','delta')
            acts.append([fn['name'],args['format']])
        else:
            assert fn['name']=='nominate'and type(args['reason'])is str
            label=args['candidate'];ns.append(allowed[label]);places.append(label)
            acts.append(['nominate',label])
    assert acts==x['actions'] and acts[0][1]==x['format'] and ns==x['nominees'] and places==x['positions']
    rejected=bool(ns[0]) and ns[0]not in ok
    assert (len(ns)==2)==rejected and len(set(ns))==len(ns)
    approved=next((i for i in ns if i in ok),0)
    checks=[[i,i in ok]for i in ns if i]
    assert checks==x['checks'] and approved==x['result']
    submitted=[i for i in ns if i]
    target=[approved]if approved else []
    assert x['db']==dict(inside=submitted,key=submitted[:1],after=target)
    events=load(here/'spans'/f'{n}.json')
    assert sha(events)==stamp['projection'] and len(events)==stamp['count']
    assert all(v['fields']['check.sequence']==n and v['fields']['gate.scenario']=='native-review' and v['fields']['gate.mode']=='live'for v in events)
    def op(name):return [r for r in events if r['op']==name]
    [root]=op('check.review');[agent]=op('gen_ai.invoke_agent');[tool]=op('gen_ai.execute_tool')
    assert root is events[0]and root['fields']['check.result']==approved
    assert root['parent']is None and len([e for e in events if e['parent']is None])==1
    assert len(op('gen_ai.chat'))==len(op('http.client'))==len(calls)
    assert len(op('output.body'))==len(op('output.process'))==len(ns)
    assert [[v['fields']['check.picked'],bool(v['fields']['check.passed'])]for v in op('handoff.validate')]==checks
    assert [r['status']for r in op('handoff.validate')]==['ok'if q[1]else 'error'for q in checks]
    assert len([r for r in op('output.process')if r['status']=='error'])==sum(1 for i,b in checks if not b)
    for mode,rows in x['db'].items():
        markers=op('handoff.'+mode)
        assert [v['fields']['out.lane']for v in markers]==rows
        assert all(events[v['parent']]['op']==('check.review'if mode=='after'else'output.body')for v in markers)
    for msg,node in zip(calls,op('gen_ai.chat')):
        f=node['fields']
        assert msg['usage']==[f['gen_ai.usage.'+k]for k in ('input_tokens','output_tokens','cache_read.input_tokens')]
        assert sum(msg['usage'][:2])==f['gen_ai.usage.total_tokens']
    tok=[sum(msg['usage'][:2])for msg in calls];assert stamp['units']==sum(tok)
    other=here.parent/('contrast'if spec['source']=='split'else'panel')
    prior=load(other/'runs'/f'{n}.json')
    assert prior['sequence']==n and prior['start']==x['start'] and prior['order']==x['order']
    return dict(seq=n,key=issue,cohort=spec['set'],source=spec['source'],ok=ok,first=ns[0],approved=approved,rejected=rejected,
                picks=ns,order=places,side=allowed['A'],queues=x['db'],tokens=tok,
                ms=root['end'],lookup=len(checks),cli=prior['result'],cli_picks=prior['nominees'],
                status=[agent['status'],tool['status']],wrong=sum(k not in ok for k in submitted),ref=ev),events
def summarize(rows):
    rejected=[x for x in rows if x['rejected']]
    disp=[x for x in rejected if x['approved']]
    def unique(g):return len({z['key']for z in g})
    score={'episodes':len(rows),'issues':unique(rows),'failed_first':len(rejected),'failed_first_issues':unique(rejected),
      'corrected':len(disp),'corrected_issues':unique(disp),'retry_then_hold':sum(x['picks'][-1]==0 for x in rejected),
      'both_failed':sum(x['wrong']==2 for x in rows),'eligible':sum(bool(x['ok'])for x in rows),
      'approved':sum(bool(x['approved'])for x in rows),'immediate_hold':sum(not x['first']for x in rows),
      'calls':sum(len(x['tokens'])for x in rows),'tokens':sum(sum(x['tokens'])for x in rows),
      'retry_tokens':sum(x['tokens'][-1]for x in rejected),'checks':sum(x['lookup']for x in rows),
      'all_agent_tool_ok':sum(x['status']==['ok','ok']for x in rows),
      'equal_approval':sum(x['cli']==x['approved'] for x in rows),
      'cli_approved':sum(bool(x['cli'])for x in rows),
      'cli_recovered':sum(len(x['cli_picks'])==2 and bool(x['cli'])for x in rows)}
    for strategy in ('inside','key','after'):
        score[strategy]=dict(rows=sum(len(x['queues'][strategy])for x in rows),
                     wrong=sum(q not in x['ok']for x in rows for q in x['queues'][strategy]),
                     mismatches=sum(x['queues'][strategy]!=x['queues']['after']for x in rows),
                     displaced=sum(x['approved']and x['approved']not in x['queues'][strategy]for x in rows))
    return score
def verify(verbose=True):
    from verify_tables import match
    checksums()
    sequence,jobs,registry=design();roster=load(here/'episodes.json')
    assert roster==[s['seq']for s in sequence if s['seq'] in roster]
    assert [s['seq']for s in sequence if s['seq']not in roster]==load(here/'incomplete.json')
    rows=[];events=[];ledger=load(here/'checks.json')
    for spec in sequence:
        if spec['seq']not in roster:continue
        row,sp=compare(spec,jobs,registry,ledger)
        rows.append(row);events.extend(sp)
    groups={}
    for cohort in ('paired','extension'):
        group=[x for x in rows if x['cohort']==cohort]
        summary=summarize(group)
        if verbose:print(cohort,json.dumps(summary,indent=2))
        groups[cohort]=summary
    tables=[match(load(p),events)for p in sorted((here/'tables').glob('*.json'))]
    from receipt import classify
    replay=load(here/'readback/projection.json')
    expected={(r['seq'],p):classify(r['approved'],r['queues'][m],r['queues'][m]) for r in rows if r['cohort']=='paired' for p,m in [('early_key','key'),('after_approval','after')]}
    got={(z['fields']['check.sequence'],z['fields']['check.policy']):z['fields']['check.delivery']for z in replay}
    assert expected==got and len(replay)==len(got)==64
    assert all(z['fields']['gate.mode']=='replay'and z['op']=='handoff.readback'for z in replay)
    tables.extend(match(load(p),replay)for p in sorted((here/'readback').glob('replay-*.json')))
    sequence_files=['early-receipt','early-receipt-2','early-receipt-3','replay-summary']
    seq=[load(here/('incomplete-views'if x.startswith('early')else'readback')/(x+'.json'))for x in sequence_files]
    assert len({x['query']for x in seq})==1
    if verbose:print('Rows visible in successive Explore reads', [sum(int(t[-1])for t in obj['rows'])for obj in seq])
    if verbose:print('Matching Sentry tables',len(tables),'cells including overlap',sum(t['cells']for t in tables))
    return rows,groups
if __name__=='__main__':verify()
