"""Offline diagnostic after the blind ballot. Reuse the published scheduler.
Run python replay_policies.py next to the original direct-check.zip.
This replays recorded IDs with fresh files. No agent or cloud calls.
"""
from pathlib import Path
import hashlib,sys,zipfile,json,tempfile
base=Path(__file__).resolve().parent
archive=base/'direct-check.zip'
expected='499a0bb251a6793c4dba5bb4d55ef22d2c2202be2e2f7d44834b5c2b26b0eb9e'
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise ValueError('Use the original direct-check.zip for this reproduction')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(archive)as z:
        def get(f):return json.loads(z.read('direct-check/'+f+'.json'))
        for name in ['intervene.py','local_sql.py']:
            (Path(tmp)/name).write_bytes(z.read('direct-check/schedule/'+name))
        sys.path.insert(0,tmp)
        from intervene import run
        records=[]
        for r in get('summary')['rows']:
            old=get('original/'+str(r['case']*2+100000))
            new=get('traces/'+str(r['case']*2+200000))
            assert old['final']==new['final']
            choices=[i for i in old['proposals']if i]
            if not choices:continue
            assert choices[0]==new['proposals'][0]
            for arm,source in [('original',old),('direct',new)]:
                seq=[i for i in source['proposals']if i]
                for when in ['first','close']:
                    x=run(seq,source['final'],when)
                    assert x['worker']==x['ledger']
                    assert x['sender']['repair']==x['sender']['late']==source['final']
                    records.append(dict(job=r['case'],group='retry'if len(old['calls'])==3 else 'one',version=arm,schedule=when,staged=seq,final=source['final'],early=x['worker']['repair'],late=x['worker']['late']))
        tally={}
        for row in records:
            k='/'.join(row[x]for x in ['group','version','schedule'])
            b=tally.setdefault(k,dict(cases=0,wrong_early=0,wrong_late=0))
            b['cases']+=1
            for p in ['early','late']:b['wrong_'+p]+=int(row[p]!=row['final'])
        print(json.dumps(dict(tally=tally,replays=records),indent=2))
