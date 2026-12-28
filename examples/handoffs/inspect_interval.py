"""Secondary analysis of the already published numeric SDK records and worker logs.

Run python inspect_interval.py direct-check.zip on Python 3.11+. No SDK or network.
Identify subjects by chat count only. Score their decisions after selecting.
This reads JSON and hashes. It never executes code in the archive.
"""
from pathlib import Path
import hashlib,sys,json,statistics as stats,zipfile
def examine(path):
    with zipfile.ZipFile(path) as z:
        read=lambda name:z.read('direct-check/'+name)
        for row in read('SHA256SUMS').decode().splitlines():
            assert hashlib.sha256(read(row[66:])).hexdigest()==row[:64]
        data=lambda name:json.loads(read(name))
        def times(row,job,arm):
            seq=job*2+(100000 if arm=='original' else 200000)
            assert row['complete']and row['job']==job
            assert row['upload']['bulk']['status']=='http_200'
            allsp=row['spans']
            def op(key):return sorted([p for p in allsp if p['op']==key],key=lambda k:k['start'])
            assert all(s['fields']['check.sequence']==seq for s in allsp)
            chats=op('gen_ai.chat')
            writes=op('pickup.stage')
            done,=op('pickup.decide')
            ticks=op('pickup.take')
            polls=row['polls']
            assert len(ticks)==len(polls)
            assert [z['fields']['check.poll'] for z in ticks]==list(range(1,len(ticks)+1))
            assert len(chats)==len(row['calls'])
            assert len(writes)==len(row['writes'])-1
            assert done['fields']['check.choice']==row['final']
            assert row['writes'][-1]['kind']=='closed'
            info=dict(seq=seq,calls=len(chats),staged=bool(writes),first=row['proposals'][0],approval=row['final'])
            if not writes:
                assert not info['first'] and not row['inbox']['late'] and not row['inbox']['repair']
                return info
            # pickup.stage wraps the transaction. The early queue keeps the
            # first nonzero proposal until pickup.decide. Use the first stage.
            assert writes[0]['fields']['check.choice']==info['first']
            start=writes[0]['end'];end=done['start']
            assert start<end
            def inside(b,e):
                return [p['fields']['check.poll'] for p in ticks if b<p['start'] and p['end']<e]
            chosen=inside(start,end)
            overlap=[p['fields']['check.poll']for p in ticks if p['end']>=writes[0]['start']and p['start']<=done['end']]
            # Independent clock. Only compare the poll IDs across clocks.
            a=row['writes'][0]['elapsed'];b=row['writes'][-1]['elapsed']
            strictly=[i+1 for i,p in enumerate(polls)if p['kind']=='poll'and a<p['start']and p['end']<b]
            touching=[i+1 for i,p in enumerate(polls)if p['kind']=='poll'and a<=p['end'] and p['start']<=b]
            got=row['inbox']
            for nm in ['repair','late']:
                actual=[(i+1,p['got'][nm]) for i,p in enumerate(polls)if p['got'].get(nm)]
                from_trace=[(s['fields']['check.poll'],s['fields']['check.'+nm]) for s in ticks if s['fields'].get('check.'+nm)]
                assert actual==from_trace
                assert actual==([(row['receipt'][nm]['poll'],got[nm])] if got[nm]else[])
            extra=chats[2:]
            assert len(extra)<=1
            assert all(start<x['start']<x['end']<end for x in extra)
            return dict(**info,sdk_gap_ms=round(end-start,5),start_ms=start,end_ms=end,
                sdk_polls=chosen,sdk_overlap=overlap,worker_gap_ms=round(b-a,4),worker_polls=strictly,worker_touch=touching,
                extra_ms=round(sum(x['end']-x['start']for x in extra),5),
                first_receipt_in_gap=bool(got['repair'] and row['receipt']['repair']['poll']in chosen),
                wrong_early=int(got['repair']!=row['final']),wrong_late=int(got['late']!=row['final']))
        plan=data('plan/roster.json')['order']
        results=[]
        for case in plan:
            job=case['job']
            r={'job':job,'issue':case['source']}
            for arm,offset in [('original',100000),('traces',200000)]:
                r[arm]=times(data(f'{arm}/{offset+job*2}.json'),job,arm)
            assert r['original']['first']==r['traces']['first']
            assert r['original']['approval']==r['traces']['approval']
            r['set']='third_call'if r['original']['calls']==3 else ('no_retry'if r['original']['staged']else'abstain')
            results.append(r)
        retried=[r for r in results if r['set']=='third_call']
        def summarize(rows,arm):
            runs=[r[arm]for r in rows]
            values=lambda k:[r[k]for r in runs]
            if not runs[0]['staged']:return dict(n=len(runs),staged=0)
            gaps=values('sdk_gap_ms')
            return dict(n=len(rows),median_ms=round(stats.median(gaps),4),range_ms=[min(gaps),max(gaps)],
             total_gap_ms=round(sum(gaps),4),chat_ms=round(sum(values('extra_ms')),4),
             chat_share_pct=round(100*sum(values('extra_ms'))/sum(gaps),3),
             median_worker_gap_ms=stats.median(values('worker_gap_ms')),
             sdk_polls=sum(map(len,values('sdk_polls'))),worker_polls=sum(map(len,values('worker_polls'))),
             identity_matches=sum(r['sdk_polls']==r['worker_polls']for r in runs),
             stable_to_wider_count=sum(r['sdk_polls']==r['sdk_overlap']==r['worker_touch']==r['worker_polls']for r in runs),
             first_claims_in_gap=sum(values('first_receipt_in_gap')),wrong_early=sum(values('wrong_early')),wrong_late=sum(values('wrong_late')))
        tables={group:{arm:summarize([r for r in results if r['set']==group],arm)for arm in ['original','traces']}for group in ['third_call','no_retry','abstain']}
        forced={}
        for label in ['before','after']:
            rows=[p for p in data('forced.json')if p['order']==label]
            assert sorted(x['job']for x in rows)==sorted(x['job']for x in retried)
            for y in rows:
                first=next(r['traces']for r in retried if r['job']==y['job'])
                assert (y['first'],y['final'])==(first['first'],first['approval'])
            forced[label]=dict(n=len(rows),wrong_early=sum(x['early']!=x['final'] for x in rows),wrong_late=sum(x['late']!=x['final'] for x in rows))
        return dict(archive=hashlib.sha256(path.read_bytes()).hexdigest(),groups=tables,forced=forced,pairs=results)
if __name__=='__main__':
    obj=examine(Path(sys.argv[1])if len(sys.argv)>1 else Path(__file__).resolve().parent/'direct-check.zip')
    print(json.dumps(obj if '--full'in sys.argv else {k:v for k,v in obj.items()if k!='pairs'},indent=2))
