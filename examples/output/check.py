"""Check a frozen lab archive without executing model answers. Standard Python 3.11+."""
import hashlib,collections,json,re,sys
from pathlib import Path
home=Path(__file__).resolve().parent
sys.path.insert(0,str(home))
sys.dont_write_bytecode=True
from read_table import audit
from live_count import collect
from verify_tables import match
if not __debug__:raise RuntimeError('Enable normal Python assertions')
def read(path):return json.loads(path.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def check_manifest():
    final=home/'SHA256SUMS'
    if not final.is_file():return
    index=set()
    for line in final.read_text('utf8').splitlines():
        mark,k=line.split('  ',1)
        p=(home/k).resolve()
        assert k not in index and p.is_relative_to(home)and sha(p.read_bytes())==mark,k
        index.add(k)
    print('Verified',len(index),'digests')
def as_number(label):
    return {'':0,'A':1,'B':2,'AB':3}[label]
def canonical(value):
    return json.dumps(value,ensure_ascii=True,separators=(',',':'),sort_keys=True).encode()
def crosscheck():
    rec=home/'records'
    public=collect(rec)
    print('Live functions by kind',public['counts'])
    views=home/'tables'
    observed=[r for d in ('route','transfer')for f in (rec/d/'observed/live').glob('*-spans.json')for r in read(f)]
    sampled=[]
    for u in sorted((home/'spans').glob('*/*-spans.json')):
        block=read(u)
        assert block[0]['parent']is None
        assert all(s['fields']['gate.mode']in ('replay','fixture')for s in block)
        sampled+=block
        assert all('gen_ai.usage.total_tokens'not in n['fields'] for n in block)
        for n in block:
            if n['op']=='output.body':assert block[n['parent']]['op']=='output.process'
            if n['op']=='queue.add':
                assert block[n['parent']]['op']==('check.review' if n['fields']['gate.variant']=='after'else 'output.body')
    all_spans=observed+sampled
    summaries={}
    for p in sorted(views.glob('*.json')):
        if p.stem in ('after-early','one-key'):continue
        capture=read(p)
        summaries[p.stem]=match(capture,all_spans)
    late=read(views/'after-all.json');early=read(views/'after-early.json')
    assert late['query']==early['query'] and late['readAt']>early['readAt']
    assert set(map(tuple,early['rows']))<set(map(tuple,late['rows']))
    a,b,c=[read(views/(x+'.json'))for x in ('one-key','no-extrapolation','estimate-again')]
    assert a['query']==b['query']==c['query'] and a['readAt']<b['readAt']<c['readAt']
    assert a['rows']==[['queue.add','ok','8']]and 'Estimated from 1 match'in a['note'][0]
    assert ['queue.add','ok','1']in b['rows']and ['queue.add','ok','1']in c['rows']
    assert 'Estimated' in c['note'][0]
    print(len(summaries),'complete tables checked,',sum(r['cells']for r in summaries.values()),'cells including overlapping queries')
    print('Kept separately: the estimate of 8 and the incomplete 31-job view.')
    return public

def answer(name,alt,first):
    # Rewrite a display position to the stable patch origin before doing anything else.
    if name in ('BOTH','HOLD'):return {'BOTH':'AB','HOLD':''}[name]
    position='AB'.index(name)
    return 'AB'[position^int(alt)^first]
def read_cases():
    records=home/'records'
    source={}
    reports={row['key']:row for row in read(records/'archive/comparison.json')}
    for subset in ('contrast','transfer'):
        pack=records/subset
        sealed=read(pack/'sealed.json')['items']
        for case in read(pack/'result.json')['cases']:
            job=case['number']
            raw=(pack/'live'/f'{job}.json').read_bytes()
            assert sealed[str(job)]==sha(raw)
            stored=json.loads(raw)
            report=reports[case['key']]
            assert report['resolved']==report['listed'] and report['targets'][0]==[1,1]
            passing=''.join(x for x,good in zip('AB',report['resolved']) if good)
            variants={}
            for step in stored['steps']:
                k=step['id'];role=step['role']
                original=stored['responses'][k]
                [call]=original['calls'];args=json.loads(call['arguments'])
                assert call['name']=='decide' and step['decision']==args
                stable=answer(args['recommend'],role=='second',case['first'])
                variants[role]=(args['recommend'],stable,stored['payloads'][k],sum(original['usage'][:2]))
            assert variants['first'][2]==variants['again'][2]
            assert job not in source
            source[job]=dict(offers=variants,passing=passing,case=case,source=sha(raw))
    assert len(source)==33 and sorted(source)==read(home/'jobs.json')
    return source

def replay_expectation(item,order):
    offers=item['offers'];result='';first=None;called=[]
    for role in ('first',order):
        raw,stable,fingerprint,units=offers[role]
        called.append(offers[role])
        if stable and set(stable).issubset(set(item['passing'])):
            result=stable
            break
    return result,called

def queue_check():
    data=read_cases()
    saved=read(home/'policies.json')
    panels=collections.defaultdict(list)
    unique=set()
    for row in saved:
        job=row['id'];order=row['order'];mode=row['mode'];item=data[job]
        assert (job,order,mode)not in unique;unique.add((job,order,mode))
        approved,called=replay_expectation(item,order)
        raw=[x[0]for x in called];identities=[x[1]for x in called]
        assert (raw,identities,approved)==(row['raw'],row['mapped'],row['accepted'])
        assert row['eligible']==item['passing']and row['source']==item['source']
        assert row['payloads']==[x[2]for x in called]
        assert row['totals']['tokens']==sum(x[3]for x in called)
        assert row['totals']['native']==0 and row['totals']['bodies']==row['totals']['chats']==len(raw)
        should=[approved]if approved else []
        optimistic=[v for v in identities if v]
        written={'inside':optimistic,'key':optimistic[:1],'after':should}[mode]
        assert written==row['written']
        score=dict(accepted=int(bool(approved and approved in written)),lost=int(bool(approved and approved not in written)),
           exact=int(should==written),held=int(not approved),unwanted=sum(not set(proposal)<=set(row['eligible'])for proposal in written),
           row_count_wrong=int(len(written)!=len(should)))
        assert score==row['score']
        panels[order,mode].append(row)
        folder='again' if order=='again'else mode
        if order=='second'or mode=='key':
            s=read(home/'spans'/folder/f'{job}-{order}-{mode}-spans.json')
            commits=[v['fields']['out.lane']for v in s if v['op']=='queue.add']
            assert commits==[as_number(z)for z in written]
            assert s[0]['fields']['check.result']==as_number(approved)
            assert sum(v['op']=='gen_ai.chat'for v in s)==len(raw)
    assert len(saved)==198 and len(panels)==6
    print('\nOrder      Policy     Accurate queues   Unwanted tickets   Lost approvals')
    for (order,mode),list0 in sorted(panels.items()):
        assert len(list0)==33
        scores=sum((collections.Counter(r['score'])for r in list0),collections.Counter())
        print(f"{order:10} {mode:9} {scores['exact']:12} {scores['unwanted']:17} {scores['lost']:15}")
        if mode!='after':continue
        assert scores['exact']==33
    jobs=sorted(data)
    for tag,controls in [('key-all',('second','key')),('again-all',('again','key')),('after-all',('second','after'))]:
        checks=list(audit(read(home/'tables'/(tag+'.json')),jobs))
        flagged={x.job for x in checks if x.state=='investigate'}
        mismatch={r['id']for r in panels[controls]if not r['score']['exact']}
        assert flagged==mismatch and not any(x.state=='unknown'for x in checks)
    hidden={x.job for x in audit(read(home/'tables/key-all.json'),jobs)if x.reason=='different patch'}
    missing={x.job for x in audit(read(home/'tables/after-early.json'),jobs)if x.state=='unknown'}
    assert hidden==missing=={9525933,9716104}
    print('\nBoth count-only misses',sorted(hidden))
    print('Always-origin-2 comparator',sum('B' in row['passing']for row in data.values()),'eligible out of',len(data))
    return panels
def fixtures():
    runs=read(home/'matrix.json')
    assert len(runs)==6
    for result in runs:
        rows=result['rows']
        assert len(rows)==30
        assert [sum(row['facts']['exact']for row in rows if row['mode']==m)for m in ('inside','key','after')]==[5,8,10]
        assert all(z['counts']['native']==0 for z in rows)
    print('Six environment combinations agreed on the ten controlled fixtures.')
def main():
    check_manifest();crosscheck();queue_check();fixtures()
    print('OK. Recomputed from recorded inputs. This does not authenticate a cloud account.')
if __name__=='__main__':main()
