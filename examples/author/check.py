"""Reconstruct the regression author's results and the six captured Explore tables."""
from pathlib import Path
import sys,hashlib,json,collections
base=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(base))
from verify_tables import match
def load(p):return json.loads((base/p).read_bytes())
def sha(v):
    if not isinstance(v,bytes):v=json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    return hashlib.sha256(v).hexdigest()
def cases():return load('cases.json')
def judge(v):
    a=v['packet'];old=v['prior'];fixed=v['clean']
    return bool(a['change']!=a['steady']and fixed[0]=={'ok':True,'value':a['expect']}and old[0]!=fixed[0]and
          old[1]==fixed[1]=={'ok':True,'value':a['keep']})
def check():
    if not __debug__:raise RuntimeError('Enable assertions')
    for line in (base/'SHA256SUMS').read_text('utf8').splitlines():
        h,rel=line.split('  ',1);f=(base/rel).resolve()
        assert f.is_relative_to(base) and sha(f.read_bytes())==h,rel
    plan=load('defined.json')
    assert sha(plan)in (base/'write-test.txt').read_text('utf8')
    pair=load('crossover.json')
    assert sha(pair)in (base/'word-order.txt').read_text('utf8')
    for path,v in plan['app'].items():assert sha((base/'application'/path).read_bytes())==v
    original=(base/'application/provider.py').read_bytes()
    assert original.replace(b'Supply one new input',b'Supply one input')==(base/'alternatives/neutral.py').read_bytes()
    order={(v['id'],v['mode']):v for v in pair['cases']}
    data=cases();assert len(data)==12
    assert [d['id']for d in data]==[d['id']for d in plan['cases']]
    statuses={};tally=collections.Counter();base_pass=0;cost=collections.Counter();counts=collections.Counter()
    events=load('live.json');audited=load('audit.json')
    for q in data:
        n=q['id'];pilot=n==plan['initial']
        records=q['records'];r=records['initial']
        live=[x for x in events if x['fields']['check.sequence']==n]
        chats=[x for x in live if x['op']=='gen_ai.chat']
        assert len(chats)==2 and sum(x['op']=='gen_ai.execute_tool'for x in live)==1
        assert all(x['fields']['gate.mode']=='live'for x in live)
        for segment,reply in zip(chats,r['replies']):
            assert segment['fields']['gen_ai.usage.total_tokens']==sum(reply['usage'][:2])
        baseline=r['initial'];a=baseline['packet']
        assert bool(not baseline['fail'])==judge(baseline)
        if not pilot:base_pass+=int(judge(baseline))
        assert set(records)==({'initial'}if pilot else {'initial','drop_new','reuse','repeat_new','repeat_drop'})
        if not pilot:
            for flag,key in [('repeat_new','original'),('repeat_drop','neutral')]:
                assert order[n,key]['original']==sha(r)
                assert order[n,key]['sent']==records[flag]['replies'][1]['request']
            assert records['repeat_new']['replies'][1]['request']==r['replies'][1]['request']
            assert records['repeat_drop']['replies'][1]['request']==records['drop_new']['replies'][1]['request']
        for label,z in records.items():
            assert z['seq']==n and z['initial']==baseline and z['inputs'][:2]==r['inputs'][:2]
            assert len(z['replies'])==2 and len(z['submissions'])==1 and len(z['probes'])==1
            assert z['probes'][0]['pair']==a and z['probes'][0]['actual_on_old']==baseline['prior']
            final=z['submissions'][0]
            b=final['packet']
            for i,case in enumerate([a,b]):
                t=dict(z['replies'][i]['data']);t.pop('reason')
                assert t.pop('action')==('submit_test'if i else'check_parent')and t==case
            same=(a['change'],a['steady'])==(b['change'],b['steady'])
            valid=judge(final)
            assert valid==bool(z['approved']) and valid==(not final['fail'])
            assert z['rows']['late']==([1]if valid else[])
            [row]=[v['fields']for v in audited if v['fields']['check.sequence']==n and v['fields']['check.variant']==label]
            assert row['check.status']==('pass'if valid else'fail')
            assert row['check.arguments']==('same'if same else'changed')
            assert row['check.full']==int(a==b)and row['check.first_pass']==int(judge(baseline))
            start=z.get('reused_prefix',0)
            event='pilot' if pilot else label
            counts[event]+=len(z['replies'][start:])
            cost[event]+=sum(sum(x['usage'][:2])for x in z['replies'][start:])
            if not pilot:tally[label]+=int(same)
            statuses[n,label]=(same,valid)
    assert len(statuses)==56 and len(events)==120 and len(audited)==56
    assert sum(counts.values())==68 and all(v for s,v in statuses.values())
    assert base_pass==10 and dict(tally)==dict(initial=0,drop_new=11,reuse=11,repeat_new=0,repeat_drop=8)
    report=[]
    for file in (base/'tables').glob('*.json'):report.append(match(load(file),events+audited))
    print('One pilot. 11 previously studied fixes. First drafts valid',base_pass,'final pairs valid 11.')
    for lab in ['initial','drop_new','reuse','repeat_new','repeat_drop']:
        print(f'{lab:<15} same inputs {tally[lab]:>2}/11, new model calls {counts[lab]:>2}, reported tokens {cost[lab]:>6}')
    print('Pilot calls and usage excluded above',counts['pilot'],cost['pilot'])
    print('Explore tables checked',len(report),'| cells including overlap',sum(r['cells']for r in report))
    print('Results are exact argument identity and test behavior. A change of inputs can be valid.')
    return statuses
if __name__=='__main__':check()
