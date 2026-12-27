"""Offline receipt and library verifier. Run from the extracted project with Python 3.12."""
from pathlib import Path
import collections,sys,hashlib,subprocess,json,os,importlib.util
base=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(base/'lab'),str(base)]
from contract import plan,sig,text,load,observe,admitted,first,memo,gold,direction,audit,compact
from watch import tests as audit_checks,monitor
def integrity():
    assert __debug__
    if (base/'SHA256SUMS').is_file():
        for row in text(base/'SHA256SUMS').splitlines():
            h,p=row.split('  ',1);f=base/p
            assert f.resolve().is_relative_to(base.resolve())and sig(f.read_bytes())==h,p
    design=plan()
    assert design==load(base/'lab/design.json')and sig(design)in text(base/'STUDY.txt')
    for tag,row in load(base/'lab/pins.json').items():
        for ix,a in row.items():
            assert all(sig((base/'pins'/tag/ix/k).read_bytes())==v for k,v in a['files'].items())
    return design
def graph(n):
    a=load(base/'spans'/f'{n}.json')
    assert sum(k['parent']is None for k in a)==1
    assert all(k['fields']['check.sequence']==n for k in a)
    for i in range(len(a)):
        path=set()
        while i is not None:
            assert 0<=i<len(a)and i not in path;path.add(i);i=a[i]['parent']
    return a
def grade_signal(n,item,planned):
    trace=graph(n)
    useful=[t['fields']for t in trace if t['status']=='ok']
    rulings=[s['check.choice']for s in useful if s['sentry.op']=='test.ruling']
    assert rulings==[planned]
    observed=[s for s in useful if s['sentry.op']=='broker.receive']
    assert len(observed)==len(item['history'])
    assert sorted((r['check.stream'],r['check.attempt'],r['check.lane'])for r in observed)==sorted((e['seq'],e['attempt'],1 if e['lane']=='eager'else 2)for e in item['history'])
    for k,s in enumerate(['eager','held'],1):
        journal=item['store'][s]; claimed=journal['inbox']
        assert journal['actions']==int(bool(claimed))and journal['commits']==1
        received=[r['check.effect']for r in useful if r['sentry.op']=='broker.receipt'and r['check.terminal']and r['check.lane']==k]
        only=[{'type':'decision','choice':v}for v in rulings]+[{'type':'closed','effect':v}for v in received]
        assert audit(only)==item['signal'][s]['signal']
        assert audit(only)==('match' if claimed==planned else 'mismatch')
        assert audit(only[1:])=='unknown'
def work(retest=True):
    register=integrity()
    stats={a:collections.Counter()for a in ('ordinary','paired')};ledger={}
    rows=load(base/'trials.json')
    assert len(rows)==16
    has_extra=(base/'modules/text_unidecode').is_dir()or bool(importlib.util.find_spec('text_unidecode'))
    for job,c in zip(register['jobs'],rows):
        assert all(job[k]==c[k] for k in job)
        n=c['seq'];branch=c['arm'];stats0=stats[branch];key=c['key'];out=[]
        assert sig(direction(key,branch))==job['brief']
        v=c['author']['data']
        assert [s['fields']['gen_ai.usage.total_tokens']for s in graph(n)if s['op']=='gen_ai.chat']==[sum(c['author']['usage'][:2])]
        for i,r in enumerate(c['reviews']):
            a=r['actual'];f=r['decision'];seq=2*n+i
            assert seq==r['seq']==f['seq'] and r['side']==job['sides'][i]
            if retest and (not key.startswith('slugify') or has_extra):
                live=observe(key,r['side'],v);assert live==a,(key,r['side'],live,a)
                stats0['executed']+=len(a)
            assert sig(memo(key,a))==f['model_input']
            q=r['model']['data']['pick']
            assert q==f['requested']and f['final']==admitted(a,q) and f['early']==first(a)
            assert [s['fields']['gen_ai.usage.total_tokens']for s in graph(seq)if s['op']=='gen_ai.chat']==[sum(r['model']['usage'][:2])]
            grade_signal(seq,f,f['final']);ledger[seq]=f;out.append(a)
        o,b=job['sides'].index(0),job['sides'].index(1)
        x,y=gold(out[o],out[b])
        assert x==c['exposed']and y==c['witness']
        stats0.update(dict(slots=1,trigger=bool(x),hit=bool(y),good_rows=len(y),invalid=sum(not q['valid'] for q in out[o]),
            filed=bool(c['reviews'][o]['decision']['final']),strict=c['reviews'][o]['decision']['final']in y,against_reference=bool(c['reviews'][b]['decision']['final'])))
    if retest and not has_extra:print('The slug adapter needs text-unidecode 1.3. Its recorded comparisons and all model decisions were still verified.')
    print('Primary comparisons', {k:dict(c)for k,c in stats.items()})
    faults=load(base/'faults.json')
    assert [r['case']for r in faults]==load(base/'lab/faults.json')
    for r in faults:
        n=r['case']['seq'];r['final']=r['case']['final'];grade_signal(n,r,r['final']);ledger[n]=r
    return ledger,stats
def dispute():
    manifest=load(base/'lab/follow.json')
    cases=load(base/'disputes.json')
    assert [c['done']['seq']for c in cases]==[q['seq']for q in manifest['phases']]
    for case in cases:
        vals=case['observed'];answer=case['done']['conclusion'];v=case['done']['variant'];seq=case['done']['seq']
        assert all(case['verify']['data'][k]==p['input'] for k,p in zip('abcd',vals))
        assert all(case['decide']['data'][k]==answer[k] for k in ['first','second','report'])
        assert [s['fields']['gen_ai.usage.total_tokens']for s in graph(seq)if s['op']=='gen_ai.chat']==[sum(case[x]['usage'][:2])for x in ['verify','decide']]
        assert sig((base/'research/table'/v/'tabulate/__init__.py').read_bytes())==manifest['sources'][v]
        raw=subprocess.check_output([sys.executable,'-I','-B','-S',str(base/'lab/resolve.py'),'render',v],input=compact([p['input']for p in vals]))
        assert json.loads(raw)==[p['output']for p in vals]
        print('Recheck',seq,v,answer)
    for variant in ['wheel','head','commit','local']:
        target=base/'research/table';meta=load(target/'retention.json')[variant]
        assert sig((target/variant/'tabulate/__init__.py').read_bytes())==meta['source']
        independent=json.loads(subprocess.check_output([sys.executable,'-I','-B','-S',str(target/'confirm.py'),'single',str(target/variant)]))
        changes=[row for row in independent['rows']if not row['passed']]
        assert meta['different']==len(changes)and len(independent['rows'])==meta['n']
        assert meta['examples']==independent['examples']
        print(variant,'text changes',len(changes),'of',meta['n'],'paired formatting checks')
def counts(rows):
    c=collections.Counter()
    for v in rows:c[v['signal'],v['mismatch']]+=1
    return {k: c[s,b] for k,s,b in [('tp','mismatch',True),('fp','mismatch',False),('tn','match',False),('fn','match',True),('unknown_bad','unknown',True),('unknown_ok','unknown',False)]}
def signals(ledger):
    audit_checks();tables={}
    for mode in ('live','challenge'):
        options={}
        def intersect(n,i):
            e=ledger[n];m=('eager','held')[i-1];return e['store'][m]['inbox']!=e['final']
        for dataset in ('early','tables'):
            observed=monitor(base/dataset,mode)
            for v in observed:v['mismatch']=intersect(v['sequence'],v['lane'])
            options[dataset]=counts(observed)
        cohort=load(base/'tables/roster.json')[mode]
        for policy in ('signal','prior','last'):
            result=[]
            for n in cohort:
                entry=ledger[n]
                for i,m in enumerate(('eager','held'),1):
                    if policy=='signal':state=entry['signal'][m]['signal']
                    elif policy=='prior':state='mismatch'if entry['signal'][m]['prior']else 'match'
                    else:state='mismatch'if entry['store'][m]['last']!=entry['final']else 'match'
                    result.append(dict(mismatch=intersect(n,i),signal=state))
            options[policy]=counts(result)
        tables[mode]=options
        print(mode,options)
    return tables
if __name__=='__main__':
    import cloud;cloud.run()
    ledger,stats=work('--receipts-only'not in sys.argv)
    dispute();prints=signals(ledger)
    assert prints['live']['signal']['tp']==8 and prints['challenge']['signal']['tp']==16
    print('Checked. Results describe these recorded inputs. No model or remote call was made.')
