"""Standard-library checks for the trace twins, recovery exercise and Explore readouts."""
from pathlib import Path
import collections,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from verify import here,sha,load
from verify_tables import match
from receipt import classify
from recovery import plan
lab=here/'restart'
def walk(events):
    for x in events:
        yield x
        yield from walk(x['children'])
def risk(graph):
    """A rejected output after a successful function return is a clue, not a write receipt."""
    return any(v['op']=='output.process' and v['status']=='error'and any(
        body['op']=='output.body'and body['status']=='ok'for body in v['children'])for v in walk(graph))
def ai_graph(nodes):
    return sorted((v['op'],v['name'],v['status'],tuple(sorted(
        (k,d)for k,d in v['fields'].items()if k.startswith('gen_ai.'))))for v in nodes if v['op'].startswith('gen_ai.'))
def replay_stats(group):
    rows=load(lab/(group+'-three.json'))
    units=load(here/'design.json')['order']
    expected=[t['seq'] for t in units if t['set']==('paired'if group=='paired'else'extension')]
    assert [q[0]['case']for q in rows]==expected
    meter=collections.Counter()
    for pre,early,late,pre_h,early_h,late_h in rows:
        n=pre['case'];live=load(here/'runs'/f'{n}.json')
        trace=load(here/'spans'/f'{n}.json')
        for seen in (pre,early,late,pre_h,early_h,late_h):
            assert seen['case']==n and seen['inputs']==live['input']and seen['same_live']
            assert seen['result']==live['result']
            assert seen['rows']==live['db']['key'if seen['side']=='after'else'after']
            assert ai_graph(walk(seen['events']))==ai_graph(trace)
            assert bool([v for v in walk(seen['events'])if v['op'].startswith('output.')])==seen['watch']
            meter['requests']+=len(seen['inputs'])
        assert pre['events']==early['events']==late['events']
        assert early_h['events']==late_h['events']
        assert not risk(pre_h['events'])
        assert pre['rows']==late['rows']
        alert=risk(early_h['events'])
        true_mismatch=early['rows']!=late['rows']
        assert alert==true_mismatch
        assert alert==risk(late_h['events'])
        if alert:
            meter['bad_if_early']+=1
            meter['false_if_late']+=int(late_h['rows']==live['db']['after'])
        meter['same_ai']+=1;meter['same_boundary']+=1
    print(group,'|',meter['same_ai'],'equal AI graphs |',meter['requests'],'matched request bodies |',
          meter['bad_if_early'],'early mismatches |',meter['false_if_late'],'false delivery alarms after fix')
    return meter
def recover():
    spec=load(lab/'set.json');rows=load(lab/'results.json')
    assert all(sha((here/k).read_bytes())==v for k,v in spec['code'].items())
    assert spec['ids']==[d['seq']for d in load(here/'design.json')['order'] if d['set']=='paired']
    assert [(x['sequence'],x['policy'])for x in rows]==[(s,k)for s in spec['ids']for k in ('key','after')]
    attempts=collections.Counter();decisions=collections.Counter()
    observer=load(lab/'projection.json')
    metadata={(v['fields']['check.sequence'],v['fields']['check.policy']):v['fields']for v in observer}
    assert len(rows)==len(observer)==len(metadata)==64
    hits=[]
    for item in rows:
        n=item['sequence'];s=item['policy']
        live=load(here/'runs'/f'{n}.json')
        desired=live['result'];expected=[desired]if desired else[]
        read=live['db'][s]
        assert desired==item['accepted'] and read==item['stored']==item['log']
        assert item['prior']==(78 if read else 0)
        assert item['retry']==('ignored'if desired else'held')
        assert item['state']==classify(desired,read,read)
        assert item['final']['tickets']==item['final']['receipt']==expected
        assert not item['final']['claims']and item['outcome']==classify(desired,expected,expected)
        assert item['final']['history']==(read if read!=expected else [])
        deny=[v for v,ok in live['checks']if not ok]
        assert item['denied']==deny
        first=plan(desired,read,read,deny,pending=True)
        again=plan(desired,expected,expected,deny,pending=True)
        assert item['verdicts']==sorted([first]+[again]*(spec['parallel_per_job']-1))
        obs=metadata[n,'early_key' if s=='key'else'after_approval']
        assert obs['gate.mode']=='replay' and obs['gate.scenario']=='restart'
        assert [obs['check.'+k]for k in ['attempt','delivery','outcome']]==[item[t]for t in ('retry','state','outcome')]
        attempts[item['retry'],item['state']]+=1;decisions[first]+=1
        if item['retry']=='ignored' and read!=expected:hits.append(n)
    assert attempts=={('held','empty_hold'):6,('held','ticket_on_hold'):4,
        ('ignored','correct_patch'):45,('ignored','wrong_patch'):9}
    print('Crash control | 64 files |',sum(row['prior']==78 for row in rows),'post-commit exits |',
          sum(len(r['verdicts']) for r in rows),'concurrent attempts')
    print('First effective check for each file',dict(decisions))
    print('54 ignored retries. A read finds 45 exact matches and 9 wrong patches.')
    print('Simple local check. Actual ticket identities distinguish the outcomes without trace IDs.')
    receipts=load(lab/'transport.json')
    assert len(receipts)==64 and len({(x['seq'],x['policy'])for x in receipts})==64
    confirmed={(v['seq'],v['policy'])for v in receipts if v['state']=='http_200'}
    unavailable={(v['seq'],v['policy'])for v in receipts if v['state']!='http_200'}
    assert confirmed|unavailable==set(metadata)
    cloud=[v for v in observer if (v['fields']['check.sequence'],v['fields']['check.policy']) in confirmed]
    observed=[]
    for f in sorted((lab/'tables').glob('*.json')):
        view=load(f)
        result=match(view,cloud);observed.append(result)
        if f.stem=='nine':assert result['spans']==18 and result['rows']==2
    assert len(set(hits))==9 and len(cloud)==63 and unavailable=={(62017,'after_approval')}
    assert len(observed)>=4
    print('Visible comparison cohort',len(cloud),'of',len(rows),'| unmatched delivery',sorted(unavailable))
    print('Complete captured views checked',len(observed),'| successful comparison operations',len(confirmed))
def main():
    paired=replay_stats('paired');extra=replay_stats('extra')
    assert paired['same_ai']==32 and paired['bad_if_early']==13
    assert extra['same_ai']==30 and extra['bad_if_early']==10
    recover()
if __name__=='__main__':main()

