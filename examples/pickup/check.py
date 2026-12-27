"""Recompute the comparisons without credentials. Python 3.11+, standard library only."""
import sys, tempfile, json, hashlib, statistics, collections, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
def read(path):return json.loads((HERE/path).read_bytes())
def sha(data):return hashlib.sha256(data).hexdigest()
def schema_check():
    if not __debug__: raise RuntimeError('Enable assertions.')
    if not (HERE/'SHA256SUMS').is_file():return
    for line in (HERE/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        h,p=line.split('  ',1);f=(HERE/p).resolve()
        assert f.is_relative_to(HERE)and sha(f.read_bytes())==h,p
def graphs(n):
    g=read(f'spans/{n}.json')
    assert len([x for x in g if x['parent']is None])==1
    assert all(x['fields']['check.sequence']==n and x['fields']['gate.mode']=='live' for x in g)
    for i,v in enumerate(g):
        seen=set()
        while i is not None:
            assert i not in seen;seen.add(i);i=g[i]['parent']
    return g
def hunt():
    import cases as c
    plan=read('plan.json');r=read('models.json');stamp=read('stamp.json')
    assert c.sig(plan)==stamp['hash']and stamp['hash'] in (HERE/'plan.txt').read_text(encoding='utf8')
    for k,h in plan['files'].items():
        path=HERE/k if k in ('cases.py','filesize_lab.py')else HERE/'study'/k
        assert sha(path.read_bytes())==h,k
    c.check()
    programs=list(c.programs())
    assert c.sig(programs)==plan['baseline'] and len(programs)==258
    assert [t['pair']for t in r]==c.FIXTURES
    methods=collections.defaultdict(list)
    assert len(r)==8
    for i,y in enumerate(r):
        n=y['seq'];pair=y['pair']
        assert plan['roster'][i]['seq']==n and plan['roster'][i]['pair']==pair
        props=y['proposals']
        assert set(props)=={'initial','masked','feedback','batch'}
        for z in props.values():
            assert not z['fake'] and set(z['items'])<={'agent_message','reasoning'}
            assert z['requested']=='gpt-6.3-astra'
        first=props['initial']['data']['trial']
        assert y['spans'];g=graphs(n)
        chats=[t for t in g if t['op']=='gen_ai.chat']
        assert len(chats)==2
        for t,key in zip(chats,('initial','feedback')):
            assert t['fields']['gen_ai.usage.total_tokens']==sum(props[key]['usage'][:2])
        for arm in ['feedback','masked','batch']:
            z=props[arm]['data']
            tests=[first if arm!='batch' else z['one'],z['two'],z['three'],z['four']]
            rec=c.score(pair,tests)
            # Verify through the upstream function, independent of the journal's pass labels.
            for q,v in zip(tests,rec['rows']):
                if not v['valid']:continue
                a,b=c.args(q);assert v['reference']==c.lab.functions['published'](*a,**b)
                assert v['expected']==(q['expect']==v['reference'])
            v=dict(pair=pair,seq=n,examples=tests,**rec)
            methods[arm].append(v)
            if arm=='feedback':
                frame,=[q['fields'] for q in g if q['op']=='hunt.score']
                assert (frame['check.first'],frame['check.correct'],frame['check.wrong'])==(rec['first']or 0,rec['correct'],rec['misleading'])
        for k,tests in programs:
            v=c.score(pair,tests)
            methods[k if not k.startswith('sweep')else 'sweep'].append(dict(pair=pair,first=v['exposed']))
    return methods
def db():
    data=read('queue.json')
    seq=collections.defaultdict(list)
    assert len(data)==72 and len({(r['id'],r['schedule']) for r in data})==72
    for r in data:
        mode=r['schedule'];seq[mode].append(r)
        allowed=r['labels'];checks=r['checks']
        expected=next((v for v,ok in checks if ok),'–')
        assert r['target']==expected
        assert all(q in allowed for q,ok in checks)
        assert [x['value']for x in r['events'][:-1]]==[x[0]for x in checks]
        assert r['events'][-1]['value']==expected
        p=r['poll'];assert p[-1]['reason']=='drain'
        assert len(r['entries'])==sum(len(x['values'])for x in p)
        assert set(r['taken'])==set(r['visible'])==set(['key','repair','draft','late'])
        for k,v in r['taken'].items():
            if v!='–':
                m=r['entries'][k];e=p[m['tick']-1]
                assert e['values'][k]==m['value']==v and e['start']<=m['at']<=e['end']
            else:assert k not in r['entries']
        if mode=='clock':
            assert r['spans']==100000+r['id']
            g=graphs(r['spans'])
            events=[t for t in g if t['op']=='pickup.take']
            assert len(events)==len(p)
            chats=[t for t in g if t['op']=='gen_ai.chat']
            assert [x['fields']['gen_ai.usage.total_tokens'] for x in chats]==[sum(u)for u in r['tokens']]
            for tick in events:
                assert g[tick['parent']]['op']=='pickup.consumer'
                t=tick['fields'];m=p[t['check.poll']-1]
                assert t['check.count']==len(m['values'])
                for k,v in m['values'].items():assert allowed[t['check.'+k]-1]==v
            node,=[t['fields']for t in g if t['op']=='pickup.read']
            for v in ('taken','visible'):
                for k in r[v]:
                    assert node['check.'+v+'_'+k]==int(r[v][k]!=expected)
    assert len(seq['before'])==len(seq['after'])==32 and len(seq['clock'])==8
    a={r['id']:r for r in seq['before']};b={r['id']:r for r in seq['after']}
    assert set(a)==set(b)
    for n,row in a.items():
        for k in ['visible','choices','checks','requests','target']:assert row[k]==b[n][k]
    assert {r['id']for r in seq['clock']}=={k*2+s for k in (33033,33020,31012,31005) for s in [0,1]}
    return seq
def run_db(item,when):
    """Execute original SQL with a fresh, separate consumer process and local files."""
    from local_sql import init,change,inspect
    with tempfile.TemporaryDirectory()as d:
        root=Path(d);init(root)
        def read_now():
            subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'take',str(root)],check=True)
        number=lambda t:item['labels'].index(t)+1 if t!='–'else 0
        for ev in item['events'][:-1]:
            change(root,number(ev['value']),False)
            if when=='before':read_now()
        change(root,number(item['target']),True);read_now()
        result=inspect(root)
        for k in ['visible','taken']:
            assert result[k]=={s:number(v)for s,v in item[k].items()}
def timing():
    rows=read('intervals.json')['rows'];phase=read('phase.json')
    assert len(rows)==13
    for step in [2,30]:
        hits=[sum(any(r['key_marker']<=t<r['invocation_end']for t in range(offset*1000,int(r['invocation_end'])+1,step*1000))for r in rows)for offset in range(step)]
        assert phase[str(step)]['counts']==hits
    return statistics.median((r['invocation_end']-r['key_marker'])/1e3 for r in rows)
def main():
    schema_check()
    if sys.argv[1:2]==['take']:
        from local_sql import claim
        claim(Path(sys.argv[2]),1);return
    import from_cloud;from_cloud.audit()
    h=hunt();q=db()
    for k,vals in h.items():
        pos=[v for v in vals if v['pair']not in ['YR','RY']]
        print(k,sum(bool(m['first'])for m in pos),'/',len(pos),'defect-present presentations or draws with a witness',
             'exact forecasts '+str(sum(t['correct']for t in vals))+'/32'if k in ['feedback','masked','batch']else '(exposure only)')
    for mode,s in q.items():
        print(mode,len(s),'mismatches (row, worker)',{k:[sum(r[t][k]!=r['target']for r in s) for t in ('visible','taken')]for k in ['key','repair','draft','late']})
        if mode!='clock':
            for item in s:
                if item['id']==66066 or '--all' in sys.argv:run_db(item,mode)
    print('Median marker gap %.4f s. Both polling schedules verified.'%timing())
    print('Verified stored claims and model predictions. Fresh SQL replay complete.')
if __name__=='__main__':main()
