"""Offline verification. Extract, then python check.py --workers (Python 3.11+, stdlib only).
It reads the observed Sentry rows first, never replays model requests or uploads spans.
"""
import sys,json,hashlib,subprocess,collections
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base),str(base/'lab')]
sys.dont_write_bytecode=True
from contract import Trial,read,encode,digest,data
from score import check,agents
from intervene import run
from replay import allocation
def integrity():
    if not __debug__:raise RuntimeError('Do not disable Python assertions.')
    if (base/'SHA256SUMS').exists():
        for row in (base/'SHA256SUMS').read_text().splitlines():
            sha,relative=row.split('  ',1);path=(base/relative).resolve()
            assert path.is_relative_to(base) and digest(path.read_bytes())==sha
    for filename,h in read(base/'lock.json')['files'].items():
        assert digest((base/'lab'/filename).read_bytes())==h,filename
def verify_sources():
    # Prove the numeric input is the original Explore value, not the audited label.
    raw=data('taken')['cells'];rec=[]
    for _,job,poll,x,y,z,count in raw[1:]:
        assert count=='1'
        rec.append(dict(id=int(job.replace(',','')),tick=int(poll),pickup=int(x),other=int(y),wait=int(z)))
    assert rec==data('worker')
    for s,r in data('trace').items():
        assert r['stage']==[v['choice']for v in r['spans']if v['op']=='pickup.stage']
        assert [r['final']]==[v['choice']for v in r['spans']if v['op']=='pickup.decide']
        assert r['final']==data('truth')[s]['target']
    agentdata={int(t[1].replace(',','')):list(map(int,t[2:])) for t in read(base/'cloud'/'verdicts.json')['cells'][1:]}
    for i in range(4):
        t=Trial(i);p=base/'study'/str(i)
        for j in range(3):
            call=read(p/f'call-{j}.json')
            assert digest(t.question(j).encode())==call['request']
            if j!=2:t.action(j,call['data'])
        assert t.history==read(p/'actions.json')
        tail=read(p/'call-2.json')['data']
        assert agentdata[820100+i]==[int(t.access=='on'),sum(v=='unknown'for k,v in tail.items()if k.startswith('r1')),sum(v=='mismatch'for k,v in tail.items()if k.startswith('r1')),1]
        spans=read(p/'tree.json')
        assert [e['op']for e in spans if e['op'].startswith('gen_ai.')]==['gen_ai.invoke_agent','gen_ai.chat','gen_ai.execute_tool','gen_ai.chat','gen_ai.execute_tool','gen_ai.chat']
        assert sum(m['fields']['gen_ai.usage.total_tokens']for m in spans if m['op']=='gen_ai.chat')==read(p/'closed.json')['tokens']
def redo(whole):
    for dataset in ('paired','extension'):
        raw={r['seq']:r for r in data(dataset)}
        hist=read(base/'capture'/dataset/'ledger.json')
        ran=0
        for r in hist:
            if not whole and r['source']!=(66066 if dataset=='paired' else 66025):continue
            case=raw[r['source']]
            a=run(case['stages'],case['final'],r['mode'])
            assert (a['sender'],a['ledger'],a['worker'],a['poll'])==(r['sender'],r['db'],r['receipt'],r['watched_polls'])
            ran+=1
        assert ran==(len(hist)if whole else 2)
        print(dataset,'fresh SQLite replays',ran)
def screen():
    worker=read(base/'cloud'/'diagnostic.json')['cells']
    expected={}
    for i,label in enumerate(('paired','extension'),1):
        for key in ('overwrite','defer'):
            for state,k in read(base/'results.json')['counts'][label][key].items():
                if k:expected[str(i),key,state]=k
    assert {tuple(r[1:4]):int(r[4])for r in worker[1:]}==expected
if __name__=='__main__':
    integrity()
    report=check();report['agent']=agents()
    assert report==read(base/'results.json')
    print('Explore-only vs independent ledgers verified')
    if (base/'cloud'/'diagnostic.json').exists():screen()
    for group,row in report['ablations'].items():
        print(group)
        for name,k in row.items(): print(name, 'caught',k['hit'],'false alerts',k['false'],'unknown',k['unknown'],'missed',k['missed'])
    verify_sources()
    print('4 investigations verified,',report['agent']['cli_tokens'],'CLI tokens including context')
    redo('--workers'in sys.argv)
    print('Completed offline. No original models, timing or hosted monitor re-run.')

